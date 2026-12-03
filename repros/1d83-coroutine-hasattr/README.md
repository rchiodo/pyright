# 1d83-coroutine-hasattr: hasattr-guarded __name__/__qualname__ on a Coroutine now errors after the typeshed update (dd-trace-py)

- Records: P1161, P1162
- Responsible commit: 1d83ed0d0 (typeshed update)
- Rule(s): 
- Status: verified

## Notes

Cause is the bundled typeshed; the repro uses each build's own bundled typeshed.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:25:22 - error: Cannot access attribute "__name__" for class "object"
  Attribute "__name__" is unknown (reportAttributeAccessIssue)
```

## Output on main 2981f9f1ce

```
main.py:11:21 - error: Cannot access attribute "__name__" for class "Coroutine[Any, Any, Any]"
  Attribute "__name__" is unknown (reportAttributeAccessIssue)
main.py:13:25 - error: Cannot access attribute "__qualname__" for class "Coroutine[Any, Any, Any]"
  Attribute "__qualname__" is unknown (reportAttributeAccessIssue)
main.py:19:21 - error: Cannot access attribute "__name__" for class "Coroutine[Any, Any, Any]"
  Attribute "__name__" is unknown (reportAttributeAccessIssue)
main.py:25:22 - error: Cannot access attribute "__name__" for class "object"
  Attribute "__name__" is unknown (reportAttributeAccessIssue)
```
