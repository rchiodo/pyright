# b57-cloudinit-bytes-path: Inherited reader return inferred as list[str] instead of list[Unknown], although an override can return bytes paths (cloud-init ConfigDriveReader)

- Records: P800
- Responsible commit: b57fefae2 (#11953)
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
main.py:29:17 - information: Type of "versions" is "list[Unknown]"
```

## Output on main 2981f9f1ce

```
main.py:29:17 - information: Type of "versions" is "list[str]"
```
