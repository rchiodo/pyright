# b57-cloudinit-sentinel-object: Sentinel-default getter now infers object instead of None, moving Optional-member warnings to a different rule (cloud-init)

- Records: P798, P799
- Responsible commit: b57fefae2 (#11953)
- Rule(s): 
- Status: verified

## Notes

Default rule settings shown. The ledger record is configuration-dependent: under reportOptionalMemberAccess=true and reportAttributeAccessIssue=false the old None warnings caught failing operations and the new object-rule warnings are suppressed.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:27:21 - information: Type of "value" is "Unknown | LiteralString | Literal['value'] | None"
main.py:29:27 - error: "encode" is not a known attribute of "None" (reportOptionalMemberAccess)
main.py:31:27 - error: "strip" is not a known attribute of "None" (reportOptionalMemberAccess)
```

## Output on main 2981f9f1ce

```
main.py:27:21 - information: Type of "value" is "object | LiteralString | Literal['value']"
```
