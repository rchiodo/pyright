import ast
import copy
import dis
import hashlib
import json
import sys
import xmlrpc.client
from pathlib import Path
from types import SimpleNamespace


FILES = Path(__file__).parent
ROOT = Path(r"Q:\perfbench\projects\homeassistant")
SOURCE = ROOT / r"homeassistant\components\rtorrent\sensor.py"
LEDGER = json.loads((FILES / "performance-diagnostic-differences.json").read_text(encoding="utf-8"))
records = [
    record for record in LEDGER["projects"]["homeassistant"]["records"]
    if record["file"].endswith(r"\homeassistant\components\rtorrent\sensor.py")
    and record["start"]["line"] in {183, 185, 187}
]
assert len(records) == 4 and all(record["verdict"] == "verified message refinement" for record in records)
assert all(not record["pairing_ambiguous"] for record in records)

tree = ast.parse(SOURCE.read_text(encoding="utf-8"), filename=str(SOURCE))
owner = next(node for node in tree.body if isinstance(node, ast.ClassDef) and node.name == "RTorrentSensor")
methods = [
    copy.deepcopy(next(node for node in owner.body if isinstance(node, ast.FunctionDef) and node.name == name))
    for name in ("__init__", "update")
]
constants = {
    ast.unparse(node.targets[0]): ast.literal_eval(node.value)
    for node in tree.body
    if isinstance(node, ast.Assign)
    and len(node.targets) == 1
    and isinstance(node.targets[0], ast.Name)
    and node.targets[0].id.startswith("SENSOR_TYPE_")
}
assert len(constants) == 9
module = ast.Module(
    body=[
        ast.ImportFrom(module="__future__", names=[ast.alias(name="annotations")], level=0),
        ast.ClassDef(name="RTorrentSensor", bases=[], keywords=[], body=methods, decorator_list=[]),
    ],
    type_ignores=[],
)
ast.fix_missing_locations(module)
namespace = {"xmlrpc": xmlrpc, "STATE_IDLE": "idle", **constants}
exec(compile(module, str(SOURCE), "exec"), namespace)
sensor_type = namespace["RTorrentSensor"]


class Server:
    def __init__(self, upload, download):
        self.upload = upload
        self.download = download
        self.calls = []
        self.system = SimpleNamespace(multicall=self.multicall)

    def multicall(self, calls):
        self.calls = calls
        raw = [[self.upload], [self.download], [[]], [[]], [[]], [[[1], [0]]], [[[0], [1]]]]
        response = xmlrpc.client.dumps((raw,), methodresponse=True, allow_none=True)
        decoded = xmlrpc.client.loads(response)[0][0]
        assert type(decoded[0][0]) is type(self.upload)
        assert type(decoded[1][0]) is type(self.download)
        return decoded


code = sensor_type.update.__code__
comparisons = {
    instruction.offset: instruction.positions
    for instruction in dis.get_instructions(sensor_type.update)
    if instruction.opname == "COMPARE_OP"
    and instruction.argrepr == ">"
    and instruction.positions.lineno in {183, 185, 187}
}
expected = {
    (record["start"]["line"], record["start"]["character"], record["end"]["character"])
    for record in records
}
actual = {(position.lineno, position.col_offset + 1, position.end_col_offset + 1) for position in comparisons.values()}
assert actual == expected


def run_case(upload, download):
    server = Server(upload, download)
    sensor = sensor_type(server, "client", SimpleNamespace(key="current_status", name="Status"))
    observed = []

    def trace(frame, event, argument):
        if frame.f_code is code:
            if event == "call":
                frame.f_trace_opcodes = True
            elif event == "opcode" and frame.f_lasti in comparisons:
                position = comparisons[frame.f_lasti]
                observed.append((position.lineno, position.col_offset + 1, position.end_col_offset + 1))
        return trace

    previous_trace = sys.gettrace()
    try:
        sys.settrace(trace)
        try:
            sensor.update()
            result = {"status": sensor._attr_native_value, "exception": None}
        except TypeError as error:
            result = {"status": None, "exception": str(error)}
    finally:
        sys.settrace(previous_trace)
    assert len(server.calls) == 7
    assert [call["methodName"] for call in server.calls] == [
        "throttle.global_up.rate", "throttle.global_down.rate", "d.multicall2",
        "d.multicall2", "d.multicall2", "d.multicall2", "d.multicall2",
    ]
    return {"upload": upload, "download": download, "observed": observed, **result}


warmup = run_case(1, 1)
assert warmup["status"] == "up_down"
cases = [
    run_case(5, 6),
    run_case(5, 0),
    run_case(0, 6),
    run_case(0, 0),
    run_case("bad", 0),
    run_case(5, "bad"),
    run_case(0, "bad"),
]
assert [case["status"] for case in cases[:4]] == ["up_down", "seeding", "downloading", "idle"]
assert all(case["exception"] is None for case in cases[:4])
assert all("'>' not supported between instances of 'str' and 'int'" in case["exception"] for case in cases[4:])
observed = {tuple(position) for case in cases for position in case["observed"]}
assert observed == expected
assert {tuple(position) for position in cases[0]["observed"]} == {
    (183, 20, 30), (183, 35, 47)
}
output = {
    "source": str(SOURCE),
    "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
    "records": records,
    "trace_warmup": warmup,
    "cases": cases,
    "limitation": (
        "The original RTorrentSensor initializer and update method were extracted without "
        "the Home Assistant base class. Actual xmlrpc.client.MultiCall and MultiCallIterator "
        "decoded synthetic XML-RPC replies from a fake server; there was no live rTorrent "
        "server or original integration test. The string replies are valid XML-RPC values "
        "but are not evidence that a conforming rTorrent server returns strings for rates. "
        "The first traced call captured no comparison opcodes and was treated as a warmup; "
        "the recorded calls subsequently captured all four spans."
    ),
}
(FILES / "homeassistant-rtorrent-runtime.json").write_text(json.dumps(output, indent=2, ensure_ascii=False), encoding="utf-8")
for case in cases:
    print(case["upload"], case["download"], "->", case["status"] or case["exception"], "spans", case["observed"])
