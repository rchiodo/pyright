import sys

sys.path.pop(0)

import contextlib
import io
import json
import queue
from pathlib import Path
import subprocess
import threading
from types import ModuleType
from unittest import mock


here = Path(__file__).resolve().parent
project = Path(subprocess.check_output(
    ["wslpath", "-a", r"Q:\src\primer-cmp\base\projects\cki-lib"], text=True
).strip())
sys.path.insert(0, str(project))
sys.modules["cki_lib.gitlab"] = ModuleType("cki_lib.gitlab")

import pika
from pika import frame, spec
from pika.adapters.blocking_connection import BlockingChannel, _ConsumerDeliveryEvt, _QueueConsumerGeneratorInfo
import pytest
from cki_lib import messagequeue, misc


assert Path(messagequeue.__file__).resolve() == (project / "cki_lib" / "messagequeue.py").resolve()
assert Path(misc.__file__).resolve() == (project / "cki_lib" / "misc.py").resolve()
test_messages = project / "tests" / "test_messagequeue.py"
test_misc = project / "tests" / "test_misc.py"
tests = [
    str(test_messages) + "::TestMessageQueue::test_get_routing_key",
    str(test_messages) + "::TestMessageQueue::test_consume_one_error_on_timeout_callback_manual_ack",
    str(test_messages) + "::TestMessageQueue::test_consume_one_error_on_timeout_callback",
    str(test_misc) + "::TestMisc::test_read_stream",
]
observations = {"tuple": [], "stream": []}


def trace(frame_object, event, arg):
    if event != "line":
        return trace
    source = Path(frame_object.f_code.co_filename)
    if source == project / "cki_lib" / "messagequeue.py" and frame_object.f_lineno == 475:
        item = frame_object.f_locals["item"]
        observations["tuple"].append({
            "type": type(item).__name__, "is_item": isinstance(item, messagequeue.Item),
            "manual_ack": frame_object.f_locals["manual_ack"],
        })
    if source == project / "cki_lib" / "misc.py" and frame_object.f_lineno == 309:
        stream = frame_object.f_locals["stream"]
        observations["stream"].append({
            "type": type(stream).__name__, "is_raw": isinstance(stream, io.RawIOBase),
            "is_buffered": isinstance(stream, io.BufferedIOBase),
        })
    return trace


stdout = io.StringIO()
sys.settrace(trace)
try:
    with contextlib.redirect_stdout(stdout):
        test_exit = pytest.main([*tests, "-q", "-p", "no:cacheprovider", "-o", "addopts="])
finally:
    sys.settrace(None)
assert test_exit == 0, stdout.getvalue()
assert len(observations["tuple"]) == 2 and {x["manual_ack"] for x in observations["tuple"]} == {True, False}
assert all(x["type"] == "tuple" and not x["is_item"] for x in observations["tuple"])
assert observations["stream"] and all(not x["is_raw"] and x["is_buffered"] for x in observations["stream"])


def decoded(key):
    method = frame.Method(1, spec.Basic.Deliver(
        consumer_tag="test", delivery_tag=1, exchange="test", routing_key=key,
    ))
    wire = method.marshal()
    length, result = frame.decode_frame(wire)
    assert length == len(wire)
    return result.method


def consume(delivery, headers=None):
    channel = object.__new__(BlockingChannel)
    channel._impl = mock.Mock()
    channel._queue_consumer_generator = _QueueConsumerGeneratorInfo(("queue", False, False), "test")
    event = _ConsumerDeliveryEvt(delivery, spec.BasicProperties(headers=headers), b"{}")
    channel._queue_consumer_generator.pending_events.extend([event, event])
    quit_event, dead_event = threading.Event(), threading.Event()

    class StopQueue(queue.Queue):
        def put(self, value, *args, **kwargs):
            super().put(value, *args, **kwargs)
            if value is not None:
                quit_event.set()

    class Harness(messagequeue.MessageQueue):
        def _connect_no_keepalive(self):
            return contextlib.nullcontext(channel)

        def _queue_declare(self, *args):
            return "queue"

        def _queue_bind(self, *args):
            pass

    output = StopQueue()
    with mock.patch.object(misc, "is_production_or_staging", return_value=False):
        Harness()._consume_messages_thread(output, quit_event, dead_event, "exchange", ["route"], "queue",
                                           prefetch_count=0)
    result = output.get_nowait()
    assert output.get_nowait() is None and output.empty() and not dead_event.is_set()
    return result[2]


cases = {}
for name, raw, expected in (("normal", "test.route", "test.route"), ("empty", "", ""),
                            ("invalid_utf8", b"\xff", b"\xff")):
    value = consume(decoded(raw))
    assert value == expected
    cases[name] = {"type": type(value).__name__, "value": value.hex() if isinstance(value, bytes) else value}
dead = consume(decoded("retry"), {"x-death": [{"routing-keys": ["old"]}, {"routing-keys": ["original"]}]})
assert dead == "original"
cases["dead_letter"] = {"type": type(dead).__name__, "value": dead}
try:
    decoded(None)
except AssertionError as error:
    none_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Pika encoded a None routing key")
bad = consume(decoded(b"\xff"))
try:
    bad.casefold()
except AttributeError as error:
    bad_error = f"{type(error).__name__}: {error}"
else:
    raise AssertionError("Invalid UTF-8 bytes unexpectedly support str.casefold")

result = {
    "python": sys.version, "pika": pika.__version__, "tests": tests, "pytest_exit": int(test_exit),
    "pytest_stdout": stdout.getvalue(), "trace": observations, "consumer_cases": cases,
    "none_encode_error": none_error, "invalid_bytes_consumer_error": bad_error,
    "limitations": [
        "Linux Python 3.14; static analysis targeted Python 3.11.",
        "The unrelated cki_lib.gitlab import was replaced with a stub.",
        "Delivery used real Pika framing and consume with constructed events, not a broker.",
        "Broker acceptance of the invalid-UTF-8 control was not established.",
    ],
}
(here / "cki-independent-runtime.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
print("Four original cki-lib tests and local Pika delivery controls passed.")
