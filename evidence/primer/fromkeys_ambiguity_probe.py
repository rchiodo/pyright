import json, os, subprocess, tempfile, shutil
from pathlib import Path
here = Path(__file__).resolve().parent
snap = Path(r"Q:\src\primer-cmp\bis\packages\snap")
node = r"C:\Users\rchiodo\AppData\Local\Author Software\nvm\installs\v24.22.2\node.exe"
env = dict(os.environ); env["NODE_OPTIONS"] = "--max-old-space-size=8192"
SHAS = ["a28cce407", "361c8ffc3", "e4967c79c", "a07bbdeae", "2981f9f1c"]
probe = '''from typing import Any, Generic, Hashable, TypeVar
T = TypeVar("T")
class Box(Generic[T]): ...
class Index: ...

def untyped_box():
    return Box()

def a_known(vs: dict[Hashable, object], v: Any) -> None:
    reveal_type(dict.fromkeys(vs, v))  # A
    d: dict[Hashable, Index] = {}
    d.update(dict.fromkeys(vs, v))  # A_UPD

def b_partly_unknown(vs: dict[Hashable, Box], v: Any) -> None:
    reveal_type(vs)
    reveal_type(dict.fromkeys(vs, v))  # B
    d: dict[Hashable, Index] = {}
    d.update(dict.fromkeys(vs, v))  # B_UPD

def c_keys_known_values_unknown(v: Any) -> None:
    vs = {"k": untyped_box()}
    reveal_type(vs)
    reveal_type(dict.fromkeys(vs, v))  # C

def d_getattr(index: Index, vs: dict[Hashable, Box], func: str) -> None:
    v = getattr(index, func)({})
    reveal_type(dict.fromkeys(vs, v))  # D

def e_none(vs: dict[Hashable, Box]) -> None:
    reveal_type(dict.fromkeys(vs, None))  # E_NONE
    reveal_type(dict.fromkeys(vs))  # E_MISSING

def f_any_first_overload(v: Any) -> None:
    reveal_type(dict.fromkeys(["a"], v))  # F
'''
tmp = Path(tempfile.mkdtemp(prefix="fromkeys_"))
(tmp / "p.py").write_text(probe, encoding="utf-8")
(tmp / "pyrightconfig.json").write_text(json.dumps({"typeCheckingMode": "standard"}))
lines = probe.split("\n"); res = {}
for sha in SHAS:
    s = snap / sha
    cmd = [node, "-e", f"require({json.dumps(str(s / 'out/packages/pyright-internal/src/pyright.js'))}).main()", "--", "--outputjson", "--typeshedpath", str(s / "typeshed"), str(tmp / "p.py")]
    p = subprocess.run(cmd, cwd=tmp, env=env, capture_output=True, encoding="utf-8", timeout=600)
    assert p.returncode in (0, 1), p.stderr[-1500:]
    res[sha] = [(d["range"]["start"]["line"] + 1, d["range"]["start"]["character"] + 1, d["severity"], d.get("rule"), d["message"].replace("\u00a0", " ").split("\n")[0]) for d in json.loads(p.stdout)["generalDiagnostics"]]
shutil.rmtree(tmp)
(here / "fromkeys-ambiguity-probe.json").write_text(json.dumps({"source": probe, "results": res}, indent=1, ensure_ascii=False), encoding="utf-8")
for sha, r in res.items():
    print("==", sha)
    for x in r: print("  ", x[0], x[1], x[2], x[3], x[4][:170], "   <<", lines[x[0]-1].strip()[-14:])
