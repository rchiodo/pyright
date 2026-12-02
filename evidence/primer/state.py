"""Compute per-record state for a snapshot: O (matches old), N (matches new), B (both), X (neither)."""
import json, os, re, collections, sys
F = r"C:\Users\rchiodo\.copilot\session-state\24ebeb86-2196-46b2-93a3-55409c654804\files\classify"
OUT = r"Q:\src\primer-cmp\sweep"
recs = json.load(open(F + r"\diags.json", encoding="utf-8"))
SEV = {"error": "error", "warning": "warning", "information": "information"}
def keys_for(sha, proj):
    p = os.path.join(OUT, sha, proj + ".json")
    if not os.path.exists(p): return None
    js = json.load(open(p, encoding="utf-8"))
    if "error" in js: return None
    c = collections.Counter()
    for d in js.get("generalDiagnostics", []):
        f = d.get("file", "").replace("\\", "/")
        f = re.sub(r"(?i)^q:/src/primer-cmp/base/projects/[^/]+/", "", f)
        r = d.get("range", {}).get("start", {})
        c[(f, r.get("line", -1) + 1, r.get("character", -1) + 1, d.get("severity"), d.get("rule"), d.get("message"))] += 1
    return c
def states(sha):
    cache = {}; out = {}
    for r in recs:
        if r["proj"] not in cache: cache[r["proj"]] = keys_for(sha, r["proj"])
        k = cache[r["proj"]]
        if k is None: out[r["id"]] = "?"; continue
        ok = (r["file"], r["line"], r["col"], r.get("old_sev"), r["old_rule"], r["old"]) if r["old"] is not None else None
        nk = (r["file"], r["line"], r["col"], r.get("new_sev"), r["new_rule"], r["new"]) if r["new"] is not None else None
        ho = ok is not None and k[ok] > 0; hn = nk is not None and k[nk] > 0
        if r["kind"] == "added": s = "N" if hn else "O"
        elif r["kind"] == "removed": s = "O" if ho else "N"
        else: s = "B" if ho and hn else "O" if ho else "N" if hn else "X"
        out[r["id"]] = s
    return out
if __name__ == "__main__":
    st = states(sys.argv[1]); exp = sys.argv[2] if len(sys.argv) > 2 else None
    c = collections.Counter(st.values()); print(sys.argv[1], dict(c))
    if exp:
        bad = collections.Counter(r["proj"] for r in recs if st[r["id"]] != exp)
        print("mismatch vs", exp, dict(bad))
