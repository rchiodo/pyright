# a07-bthome-set-never: set() of Any | tuple[()] now infers set[Never] instead of set[Any] (Home Assistant BTHome)

- Records: HO2
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: verified

## Notes

The benchmark record is an argument error at bthome/__init__.py:139; this reduced probe shows the same set[Never] inference as a return-type error and reveal_type output. The invalid_control function is an unchanged control. Parent e4967c79c matches release. Runtime: both the empty default and a stored list[str] produce string sets.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:10:21 - information: Type of "result" is "set[Any]"
main.py:15:12 - error: Type "set[int]" is not assignable to return type "set[str]"
  "set[int]" is not assignable to "set[str]"
    Type parameter "_T@set" is invariant, but "int" is not the same as "str"
    Consider switching from "set" to "Container" which is covariant (reportReturnType)
main.py:9:21 - information: Type of "stored" is "Any"
```

## Output on main 2981f9f1ce

```
main.py:10:21 - information: Type of "result" is "set[Never]"
main.py:11:12 - error: Type "set[Never]" is not assignable to return type "set[str]"
  "set[Never]" is not assignable to "set[str]"
    Type parameter "_T@set" is invariant, but "Never" is not the same as "str"
    Consider switching from "set" to "Container" which is covariant (reportReturnType)
main.py:15:12 - error: Type "set[int]" is not assignable to return type "set[str]"
  "set[int]" is not assignable to "set[str]"
    Type parameter "_T@set" is invariant, but "int" is not the same as "str"
    Consider switching from "set" to "Container" which is covariant (reportReturnType)
main.py:9:21 - information: Type of "stored" is "Any | tuple[()]"
```
