# b57-cd57-openlibrary-query-dump: process(data) now yields list[bytes] | list[str] (join warning) and limit=False pagination result gains unsized alternatives (len warning) (Open Library)

- Records: P1259, P1260, P1261
- Responsible commit: b57fefae2 (#11953) and cd578624f (#11612)
- Rule(s): 
- Status: verified

## Notes

One file reproduces both Open Library clusters; release-to-main comparison spans both commits.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:71:17 - error: "datetime" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:71:17 - error: "datetime" is not iterable (reportGeneralTypeIssues)
main.py:76:29 - error: Argument of type "Literal['limit']" cannot be assigned to parameter "s" of type "slice[SupportsIndex | None, SupportsIndex | None, SupportsIndex | None]" in function "__getitem__"
  "Literal['limit']" is not assignable to "slice[SupportsIndex | None, SupportsIndex | None, SupportsIndex | None]" (reportArgumentType)
main.py:76:29 - error: No overloads for "__getitem__" match the provided arguments (reportCallIssue)
main.py:93:26 - error: Argument of type "Literal['\t']" cannot be assigned to parameter "sep" of type "ReadableBuffer | None" in function "split"
  Type "Literal['\t']" is not assignable to type "ReadableBuffer | None"
    "Literal['\t']" is incompatible with protocol "Buffer"
      "__buffer__" is not present
    "Literal['\t']" is not assignable to "None" (reportArgumentType)
```

## Output on main 2981f9f1ce

```
main.py:105:27 - error: No overloads for "join" match the provided arguments (reportCallIssue)
main.py:105:33 - error: Argument of type "list[bytes] | list[str] | Any | Unknown" cannot be assigned to parameter "iterable" of type "Iterable[str]" in function "join"
  Type "list[bytes] | list[str] | Any | Unknown" is not assignable to type "Iterable[str]"
    "list[bytes]" is not assignable to "Iterable[str]"
      Type parameter "_T_co@Iterable" is covariant, but "bytes" is not a subtype of "str"
        "bytes" is not assignable to "str" (reportArgumentType)
main.py:71:17 - error: "datetime" is not iterable
  "__iter__" method not defined (reportGeneralTypeIssues)
main.py:71:17 - error: "datetime" is not iterable (reportGeneralTypeIssues)
main.py:74:36 - error: Argument of type "Generator[Unknown, Unknown, None] | list[list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, Unknown]]] | Reference | Text | datetime | Unknown | dict[Unknown, list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, Unknown]]" cannot be assigned to parameter "obj" of type "Sized" in function "len"
  Type "Generator[Unknown, Unknown, None] | list[list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, Unknown]]] | Reference | Text | datetime | Unknown | dict[Unknown, list[Unknown] | Reference | Text | datetime | Unknown | dict[Unknown, Unknown]]" is not assignable to type "Sized"
    "datetime" is incompatible with protocol "Sized"
      "__len__" is not present (reportArgumentType)
main.py:76:29 - error: Argument of type "Literal['limit']" cannot be assigned to parameter "s" of type "slice[SupportsIndex | None, SupportsIndex | None, SupportsIndex | None]" in function "__getitem__"
  "Literal['limit']" is not assignable to "slice[SupportsIndex | None, SupportsIndex | None, SupportsIndex | None]" (reportArgumentType)
main.py:76:29 - error: No overloads for "__getitem__" match the provided arguments (reportCallIssue)
main.py:93:26 - error: Argument of type "Literal['\t']" cannot be assigned to parameter "sep" of type "ReadableBuffer | None" in function "split"
  Type "Literal['\t']" is not assignable to type "ReadableBuffer | None"
    "Literal['\t']" is incompatible with protocol "Buffer"
      "__buffer__" is not present
    "Literal['\t']" is not assignable to "None" (reportArgumentType)
```
