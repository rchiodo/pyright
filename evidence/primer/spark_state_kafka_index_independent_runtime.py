import ast
import hashlib
import json
import sys
from pathlib import Path


here = Path(__file__).resolve().parent
if Path(sys.path[0]).resolve() == here:
    sys.path.pop(0)
root = Path(r"Q:\src\primer-cmp\base\projects\spark")
sys.path.insert(0, str(root / "python"))
sys.path.insert(1, str(root / "python" / "lib" / "py4j-0.10.9.9-src.zip"))

import datetime
import io
import struct
import types
from unittest.mock import patch
import kafka
import numpy as np
import pandas as pd
import pyarrow as pa
import pyspark
import pyspark.pandas as ps
from kafka.admin import KafkaAdminClient
from kafka.errors import KafkaConfigurationError
from pyspark.pandas.indexes.base import Index
from pyspark.pandas.indexes.multi import MultiIndex
from pyspark.serializers import SpecialLengths, UTF8Deserializer
from pyspark.sql.streaming.state import GroupState, GroupStateTimeout
from pyspark.sql.streaming.stateful_processor_api_client import StatefulProcessorApiClient
from pyspark.sql.types import Row, StructType


state = root / "python" / "pyspark" / "sql" / "streaming" / "state.py"
client = root / "python" / "pyspark" / "sql" / "streaming" / "stateful_processor_api_client.py"
kafka_source = root / "python" / "pyspark" / "sql" / "tests" / "streaming" / "kafka_utils.py"
index = root / "python" / "pyspark" / "pandas" / "indexes" / "base.py"
multi = root / "python" / "pyspark" / "pandas" / "indexes" / "multi.py"
index_test = root / "python" / "pyspark" / "pandas" / "tests" / "indexes" / "test_diff.py"


class IntDate(int):
    @property
    def __class__(self):
        return datetime.datetime

    @property
    def tzinfo(self):
        return datetime.timezone.utc

    def utctimetuple(self):
        return datetime.datetime(2025, 1, 1, tzinfo=datetime.timezone.utc).utctimetuple()

    @property
    def microsecond(self):
        return 123456


timestamps = []
for name, value in (("integer", 1000),
                    ("datetime", datetime.datetime(2025, 1, 1, microsecond=123456,
                                                   tzinfo=datetime.timezone.utc)),
                    ("artificial_int_date", IntDate(123))):
    group = GroupState(Row(), 0, -1, GroupStateTimeout.EventTimeTimeout,
                       False, False, False, False, False, -1, b"", StructType())
    group.setTimeoutTimestamp(value)
    stored = group._timeout_timestamp
    item = {"input": name, "is_int": isinstance(value, int), "is_datetime": isinstance(value, datetime.datetime),
            "stored": stored, "stored_type": type(stored).__name__,
            "serialized": json.loads(group.json())["timeoutTimestamp"]}
    if not isinstance(stored, int):
        try:
            stored.bit_length()
        except AttributeError as exc:
            item["int_consumer_error"] = str(exc)
        else:
            raise AssertionError("A float unexpectedly supported the integer-only consumer")
    timestamps.append(item)
assert timestamps[0]["stored"] == 1000 and timestamps[0]["stored_type"] == "int"
assert all(item["stored_type"] == "float" and item["stored"] == item["serialized"]
           for item in timestamps[1:])
assert timestamps[2]["is_int"] and timestamps[2]["is_datetime"]

receives = []
for flag, payload in ((True, struct.pack("!i", 3) + b"abc"),
                      (True, struct.pack("!i", SpecialLengths.NULL)),
                      (False, struct.pack("!i", 3) + b"abc")):
    obj = object.__new__(StatefulProcessorApiClient)
    obj.utf8_deserializer = UTF8Deserializer(use_unicode=flag)
    obj.sockfile = io.BytesIO(payload)
    value = obj._receive_str()
    receives.append({"unicode": flag, "result": value.decode("ascii") if isinstance(value, bytes) else value,
                     "type": type(value).__name__})
assert [item["type"] for item in receives] == ["str", "NoneType", "bytes"]

tree = ast.parse(kafka_source.read_bytes(), filename=str(kafka_source))
call = next(n for n in ast.walk(tree) if isinstance(n, ast.Call) and n.lineno == 125
            and isinstance(n.func, ast.Name) and n.func.id == "KafkaAdminClient")
kafka_events = []


class FakeKafkaClient:
    def __init__(self, **kwargs):
        self.config = {"api_version": (2, 2, 3)}
        kafka_events.append({k: kwargs[k] for k in (
            "bootstrap_servers", "request_timeout_ms", "api_version_auto_timeout_ms")})

    def check_version(self, timeout):
        kafka_events.append({"check_version_seconds": timeout})

    def close(self):
        pass


namespace = {"KafkaAdminClient": KafkaAdminClient, "self": types.SimpleNamespace(broker="test-broker:9092")}
with (patch.dict(KafkaAdminClient.DEFAULT_CONFIG, {"kafka_client": FakeKafkaClient}),
      patch.object(KafkaAdminClient, "_refresh_controller_id", return_value=None)):
    admin = eval(compile(ast.Expression(call), str(kafka_source), "eval"), namespace)
    assert admin.config["api_version_auto_timeout_ms"] == 10000
    admin.close()
    try:
        KafkaAdminClient(nonexistent_timeout_ms=10000)
    except KafkaConfigurationError as exc:
        invalid_config = str(exc)
    else:
        raise AssertionError("Unrecognized Kafka option unexpectedly accepted")
assert kafka_events == [{"bootstrap_servers": "test-broker:9092", "request_timeout_ms": 10000,
                         "api_version_auto_timeout_ms": 10000}, {"check_version_seconds": 10.0}]
assert "nonexistent_timeout_ms" in invalid_config

tree = ast.parse(index_test.read_bytes(), filename=str(index_test))
test = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "test_difference")
fixture = next(n for n in ast.walk(test) if isinstance(n, ast.Assign)
               and isinstance(n.targets[0], ast.Name) and n.targets[0].id == "pmidx1")
pmidx = eval(compile(ast.Expression(fixture.value), str(index_test), "eval"), {"pd": pd})
calls = [n for n in ast.walk(test) if isinstance(n, ast.Call) and n.lineno in (95, 99, 105)
         and isinstance(n.func, ast.Attribute) and n.func.attr == "difference"
         and isinstance(n.func.value, ast.Name) and n.func.value.id == "psmidx1"]
assert {n.lineno for n in calls} == {95, 99, 105}


class Boundary(Exception):
    pass


class FakeMultiIndex(MultiIndex):
    def __new__(cls):
        return object.__new__(cls)

    def __init__(self):
        pass


index_results = {}
for call in calls:
    other = ast.literal_eval(call.args[0])
    conversions = []

    def capture(pandas_index):
        conversions.append(pandas_index.tolist())
        raise Boundary()

    with patch.object(ps, "from_pandas", side_effect=capture):
        try:
            Index.difference(FakeMultiIndex(), other)
        except Boundary:
            status = "boundary"
        except TypeError as exc:
            status = str(exc)
        else:
            raise AssertionError("Expected pre-Spark boundary or invalid input failure")
    index_results[call.lineno] = {"input": type(other).__name__, "status": status, "converted": conversions}
    if call.lineno in (95, 99):
        assert conversions == [[("a", "x", 1)]]
        result = pmidx.difference(other).tolist()
        assert result == [("b", "y", 2), ("c", "z", 3)]
        index_results[call.lineno]["pandas_result"] = result
    else:
        assert status == "other must be a MultiIndex or a list of tuples" and not conversions

payload = {
    "python": sys.version, "interpreter": sys.executable, "pyspark": pyspark.__version__,
    "pandas": pd.__version__, "numpy": np.__version__, "pyarrow": pa.__version__, "kafka_python_ng": kafka.__version__,
    "source_sha256": {str(path): hashlib.sha256(path.read_bytes()).hexdigest()
                      for path in (state, client, kafka_source, index, multi, index_test)},
    "timestamps": timestamps, "receives": receives, "kafka_events": kafka_events,
    "invalid_kafka_config": invalid_config, "index_results": index_results,
    "limitations": [
        "Datetime input violates the int annotation, and the artificial int subclass overrides __class__, "
        "which all tested Pyright versions flag.",
        "The bytes case changes the deserializer's default; the NULL sentinel returns None by default.",
        "Kafka 2.2.3 was installed in coordinator session files; fake transport/controller, no Kafka broker.",
        "Index cases use original operands, an uninitialized MultiIndex and a patched pandas-to-Spark boundary.",
        "No Spark JVM or original distributed tests ran; static primer target was Python 3.11.",
    ],
}
(here / "spark-state-kafka-index-independent-runtime.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")
print("Executed state, deserializer, Kafka constructor and Index pre-JVM cases.")
