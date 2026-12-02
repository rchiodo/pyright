import hashlib
import json
from pathlib import Path
import runpy
import sys


here = Path(__file__).resolve().parent
project = Path(r"Q:\src\primer-cmp\base\projects\spark")
source = project / r"python\pyspark\sql\streaming\state.py"
probe = here / "spark_timestamp_intdate_probe.py"
sys.path[:0] = [str(project / "python"), str(project / r"python\lib\py4j-0.10.9.9-src.zip")]
from pyspark.sql.streaming.state import GroupState, GroupStateTimeout
from pyspark.sql.types import Row, StructType
import datetime

sample = runpy.run_path(str(probe))


def group():
    return GroupState(
        Row(), 0, -1, GroupStateTimeout.EventTimeTimeout,
        False, False, False, False, False, -1, b"", StructType(),
    )


ordinary = group()
assert sample["ordinary"](ordinary) == (1000).bit_length()
value = sample["IntDate"](123)
assert type(value) is sample["IntDate"] and isinstance(value, int) and isinstance(value, datetime.datetime)
artificial = group()
try:
    sample["consume"](artificial)
except AttributeError as error:
    failure = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Expected the int-only consumer to fail")
assert failure == "AttributeError: 'float' object has no attribute 'bit_length'"
assert artificial._timeout_timestamp == 1735689600123.456
encoded = json.loads(artificial.json())["timeoutTimestamp"]
assert encoded == artificial._timeout_timestamp
payload = {
    "python": sys.version,
    "executable": sys.executable,
    "source": str(source),
    "source_sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
    "probe": str(probe),
    "probe_sha256": hashlib.sha256(probe.read_bytes()).hexdigest(),
    "ordinary": {"stored": ordinary._timeout_timestamp, "type": type(ordinary._timeout_timestamp).__name__},
    "artificial": {
        "actual_class": type(value).__name__,
        "is_int": isinstance(value, int),
        "is_datetime": isinstance(value, datetime.datetime),
        "stored": artificial._timeout_timestamp,
        "type": type(artificial._timeout_timestamp).__name__,
        "serialized": encoded,
        "consumer_error": failure,
    },
    "limitations": [
        "The accepted int subclass deliberately spoofs __class__ using an Any-typed __getattribute__ override.",
        "The test invokes the original Python GroupState implementation without a Spark JVM.",
    ],
}
output = here / "spark-timestamp-intdate-runtime.json"
output.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
print("Verified ordinary and artificial accepted int inputs:", output)
