# fbaf-omitted-default-overlap: Overlapping-overload check no longer reports overloads whose differing parameter is defaulted in both (pandas-stubs unnecessary type: ignore)

- Records: P1525, P1526, P1527, P1528, P1529, P1530
- Responsible commit: fbaf3ddc8 (#11579)
- Rule(s): 
- Status: verified

## Notes

In pandas-stubs the lost reportOverlappingOverload makes existing '# type: ignore' comments unnecessary (reportUnnecessaryTypeIgnoreComment). This repro shows the lost overlap diagnostic directly.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:6:5 - error: Overload 1 for "choose" overlaps overload 2 and returns an incompatible type (reportOverlappingOverload)
```

## Output on main 2981f9f1ce

```
0 diagnostics
```
