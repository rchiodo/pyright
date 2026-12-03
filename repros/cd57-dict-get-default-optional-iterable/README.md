# cd57-dict-get-default-optional-iterable: Iterating dict.get(key, ()) on a value from a self attribute initialised via a conditional now reports Optional iteration (dd-trace-py)

- Records: P1163, P1164
- Responsible commit: cd578624f
- Rule(s): 
- Status: verified

## Notes

Exact parent 543798c27 is clean; cd578624f adds both reportOptionalIterable errors. origins is never None after __init__, and dict.get with a tuple default never returns None.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
0 diagnostics
```

## Output on main 2981f9f1ce

```
main.py:18:35 - error: Object of type "None" cannot be used as iterable value (reportOptionalIterable)
main.py:21:35 - error: Object of type "None" cannot be used as iterable value (reportOptionalIterable)
```
