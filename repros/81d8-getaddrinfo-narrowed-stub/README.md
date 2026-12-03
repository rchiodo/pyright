# 81d8-getaddrinfo-narrowed-stub: Narrowed socket.getaddrinfo return type is no longer assignable to an existing wider list return annotation (mongo-python-driver)

- Records: P1247, P1248
- Responsible commit: 81d8253e1
- Rule(s): 
- Status: verified

## Notes

Line 25 is the new diagnostic, appearing between exact parent 361c8ffc3 and 81d8253e1 (which narrows the bundled getaddrinfo stub to a Literal-family union). Lines 29/37/41 are controls; line 48 shows the pre-existing str|int assignment error that the narrowing removes.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:29:12 - error: Type "list[tuple[AddressFamily, SocketKind, int, str, tuple[str, int] | tuple[str, int, int, int] | tuple[int, bytes]]]" is not assignable to return type "list[NarrowEntry]"
  "list[tuple[AddressFamily, SocketKind, int, str, tuple[str, int] | tuple[str, int, int, int] | tuple[int, bytes]]]" is not assignable to "list[NarrowEntry]"
    Type parameter "_T@list" is invariant, but "tuple[AddressFamily, SocketKind, int, str, tuple[str, int] | tuple[str, int, int, int] | tuple[int, bytes]]" is not the same as "NarrowEntry"
    Consider switching from "list" to "Sequence" which is covariant (reportReturnType)
main.py:37:12 - error: Type "list[NarrowEntry]" is not assignable to return type "list[WideEntry]"
  "list[NarrowEntry]" is not assignable to "list[WideEntry]"
    Type parameter "_T@list" is invariant, but "NarrowEntry" is not the same as "WideEntry"
    Consider switching from "list" to "Sequence" which is covariant (reportReturnType)
main.py:41:13 - error: Type "list[tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]]" is not assignable to return type "list[NarrowEntry]"
  Type "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to type "NarrowEntry"
    "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to "tuple[Literal[AddressFamily.AF_INET], SocketKind, int, str, tuple[str, int]]"
      Tuple entry 1 is incorrect type
        "AddressFamily" is not assignable to type "Literal[AddressFamily.AF_INET]"
    "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to "tuple[Literal[AddressFamily.AF_INET6], SocketKind, int, str, tuple[str, int, int, int] | tuple[int, bytes]]"
      Tuple entry 1 is incorrect type
        "AddressFamily" is not assignable to type "Literal[AddressFamily.AF_INET6]" (reportReturnType)
main.py:47:25 - information: Type of "entry[4]" is "tuple[str, int] | tuple[str, int, int, int] | tuple[int, bytes]"
main.py:48:25 - error: Type "str | int" is not assignable to declared type "str"
  Type "str | int" is not assignable to type "str"
    "int" is not assignable to "str" (reportAssignmentType)
```

## Output on main 2981f9f1ce

```
main.py:25:12 - error: Type "_GetAddrInfoResult" is not assignable to return type "list[WideEntry]"
  "list[tuple[Literal[AddressFamily.AF_INET], SocketKind, int, str, tuple[str, int]] | tuple[Literal[AddressFamily.AF_INET6], SocketKind, int, str, tuple[str, int, int, int] | tuple[int, bytes]]]" is not assignable to "list[WideEntry]"
    Type parameter "_T@list" is invariant, but "tuple[Literal[AddressFamily.AF_INET], SocketKind, int, str, tuple[str, int]] | tuple[Literal[AddressFamily.AF_INET6], SocketKind, int, str, tuple[str, int, int, int] | tuple[int, bytes]]" is not the same as "WideEntry"
    Consider switching from "list" to "Sequence" which is covariant (reportReturnType)
main.py:37:12 - error: Type "list[NarrowEntry]" is not assignable to return type "list[WideEntry]"
  "list[NarrowEntry]" is not assignable to "list[WideEntry]"
    Type parameter "_T@list" is invariant, but "NarrowEntry" is not the same as "WideEntry"
    Consider switching from "list" to "Sequence" which is covariant (reportReturnType)
main.py:41:13 - error: Type "list[tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]]" is not assignable to return type "list[NarrowEntry]"
  Type "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to type "NarrowEntry"
    "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to "tuple[Literal[AddressFamily.AF_INET], SocketKind, int, str, tuple[str, int]]"
      Tuple entry 1 is incorrect type
        "AddressFamily" is not assignable to type "Literal[AddressFamily.AF_INET]"
    "tuple[AddressFamily, SocketKind, int, str, tuple[str, int]]" is not assignable to "tuple[Literal[AddressFamily.AF_INET6], SocketKind, int, str, tuple[str, int, int, int] | tuple[int, bytes]]"
      Tuple entry 1 is incorrect type
        "AddressFamily" is not assignable to type "Literal[AddressFamily.AF_INET6]" (reportReturnType)
main.py:47:25 - information: Type of "entry[4]" is "tuple[str, int]"
```
