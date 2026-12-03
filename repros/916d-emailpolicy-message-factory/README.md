# 916d-emailpolicy-message-factory: Constructing an EmailPolicy subclass now reports a missing message_factory argument (packaging, pip, pyproject-metadata)

- Records: P6, P20, P794
- Responsible commit: typeshed 916d7dc62
- Rule(s): 
- Status: verified

## Notes

Exact parent 5e816f5a7 is clean; 916d7dc62 (typeshed update) adds the diagnostic at every constructor call of the policy subclass. EmailPolicy() itself is unaffected. Runtime: EmailPolicy subclasses construct without arguments.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:8:13 - information: Type of "P()" is "P"
```

## Output on main 2981f9f1ce

```
main.py:10:25 - error: Argument missing for parameter "message_factory" (reportCallIssue)
main.py:7:1 - error: Argument missing for parameter "message_factory" (reportCallIssue)
main.py:8:13 - error: Argument missing for parameter "message_factory" (reportCallIssue)
main.py:8:13 - information: Type of "P()" is "P"
```
