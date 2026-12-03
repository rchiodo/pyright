# 3c6d-generator-iter-target-message: Protocol mismatch explanation prints a specialized Generator __iter__ target instead of the outer target (dedupe)

- Records: P90, P91
- Responsible commit: 3c6d80ab9 (#11973)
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
main.py:17:20 - error: Argument of type "Iterator[int]" cannot be assigned to parameter "value" of type "Generator[object, Any, None]" in function "accept_objects"
  "Iterator[int]" is incompatible with protocol "Generator[object, Any, None]"
    "send" is not present
    "throw" is not present
    "close" is not present
      "__iter__" is an incompatible type
        Type "() -> Iterator[int]" is not assignable to type "() -> Generator[_YieldT_co@Generator, _SendT_contra@Generator, _ReturnT_co@Generator]"
          Function return type "Iterator[int]" is incompatible with type "Generator[_YieldT_co@Generator, _SendT_contra@Generator, _ReturnT_co@Generator]" (reportArgumentType)
main.py:19:17 - error: Argument of type "Generator[str, Any, None]" cannot be assigned to parameter "value" of type "Generator[int, Any, None]" in function "accept_ints"
  "Generator[str, Any, None]" is not assignable to "Generator[int, Any, None]"
    Type parameter "_YieldT_co@Generator" is covariant, but "str" is not a subtype of "int"
      "str" is not assignable to "int" (reportArgumentType)
main.py:5:17 - information: Type of "value.__iter__" is "() -> Generator[object, Any, None]"
```

## Output on main 2981f9f1ce

```
main.py:17:20 - error: Argument of type "Iterator[int]" cannot be assigned to parameter "value" of type "Generator[object, Any, None]" in function "accept_objects"
  "Iterator[int]" is incompatible with protocol "Generator[object, Any, None]"
    "send" is not present
    "throw" is not present
    "close" is not present
      "__iter__" is an incompatible type
      Type "() -> Iterator[int]" is not assignable to type "() -> Generator[int, Any, None]" (reportArgumentType)
main.py:19:17 - error: Argument of type "Generator[str, Any, None]" cannot be assigned to parameter "value" of type "Generator[int, Any, None]" in function "accept_ints"
  "Generator[str, Any, None]" is not assignable to "Generator[int, Any, None]"
    Type parameter "_YieldT_co@Generator" is covariant, but "str" is not a subtype of "int"
      "str" is not assignable to "int" (reportArgumentType)
main.py:5:17 - information: Type of "value.__iter__" is "() -> Generator[object, Any, None]"
```
