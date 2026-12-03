# ad78-not-type-checking-import: Local import guarded by 'if not TYPE_CHECKING' is now unbound, with a cascading Unbound attribute error (aiohttp-devtools)

- Records: P246, P247
- Responsible commit: ad7828412
- Rule(s): 
- Status: verified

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
main.py:10:12 - error: "dependency" is unbound (reportUnboundVariable)
main.py:10:23 - error: Cannot access attribute "datetime" for class "Unbound" (reportAttributeAccessIssue)
```
