# 3fa4-re-escape-no-overloads: re.escape became overloaded; an existing argument error now gains a "No overloads for escape" diagnostic (Django makemessages)

- Records: DJ10
- Responsible commit: typeshed 3fa4803aa
- Rule(s): 
- Status: verified

## Notes

Django untyped cached_property makes old_path infer as cached_property; release already reported an argument error at re.escape(old_path). The typeshed update (3fa4803aa) adds a ReadableBuffer overload, so main adds a reportCallIssue summary at the same call. Verified also on b2df5a4fc (old) and 3fa4803aa (new). The two attribute errors inside the mimic cached_property are unchanged.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:15:38 - error: Cannot access attribute "name" for class "cached_property*"
  Attribute "name" is unknown (reportAttributeAccessIssue)
main.py:15:51 - error: Cannot access attribute "func" for class "cached_property*"
  Attribute "func" is unknown (reportAttributeAccessIssue)
main.py:29:48 - error: Argument of type "Self@cached_property | Unknown" cannot be assigned to parameter "pattern" of type "AnyStr@escape" in function "escape"
  Type "Self@cached_property | Unknown" is not assignable to constrained type variable "AnyStr" (reportArgumentType)
```

## Output on main 2981f9f1ce

```
main.py:15:38 - error: Cannot access attribute "name" for class "cached_property*"
  Attribute "name" is unknown (reportAttributeAccessIssue)
main.py:15:51 - error: Cannot access attribute "func" for class "cached_property*"
  Attribute "func" is unknown (reportAttributeAccessIssue)
main.py:29:38 - error: No overloads for "escape" match the provided arguments (reportCallIssue)
main.py:29:48 - error: Argument of type "cached_property | Unknown" cannot be assigned to parameter "pattern" of type "ReadableBuffer" in function "escape"
  Type "cached_property | Unknown" is not assignable to type "ReadableBuffer"
    "cached_property" is incompatible with protocol "Buffer"
      "__buffer__" is not present (reportArgumentType)
```
