# a07-series-any-overload: Overloads on Series[Any] receivers now resolve to a specific overload instead of Any, so assert_type mismatches disappear (pandas-stubs tests)

- Records: P1359, P1362, P1365, P1505, P1507, P1511, P1514, P1516, P1408, P1409, P1410, P1411, P1285, P1412, P1524
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: verified

## Notes

Mimics pandas-stubs Series[S] overloads (self: Series[Never] first). Covers clusters 14 and 30 directly; P records from clusters 139-141 (assert_type expected ndarray / floating / Series[Timestamp], received Any) share the same Any-receiver overload mechanism but use different pandas-stubs overloads that are not reproduced literally here.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:41:17 - error: "assert_type" mismatch: expected "Never" but received "Any" (reportAssertTypeFailure)
main.py:46:17 - error: "assert_type" mismatch: expected "CombinedDatetimelikeProperties" but received "Any" (reportAssertTypeFailure)
```

## Output on main 2981f9f1ce

```
0 diagnostics
```
