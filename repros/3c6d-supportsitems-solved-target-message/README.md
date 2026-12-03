# 3c6d-supportsitems-solved-target-message: Protocol mismatch explanation now prints a target solved from the source argument instead of the declared protocol type variables (SymPy subs with _SupportsItems)

- Records: P1699, P2824, P2825
- Responsible commit: 3c6d80ab9
- Rule(s): 
- Status: verified

## Notes

The primary diagnostic is unchanged; only the nested explanation changes, between exact parent bcdd89225 and 3c6d80ab9. With target SupportsItems[Animal, Animal], the new text prints Iterable[tuple[Cat, Animal]] (key derived from the source dict) although the declared target permits any Animal key, mirroring the SymPy MatrixSymbol key text.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:23:17 - information: Type of "value.items" is "() -> Iterable[tuple[Animal, Animal]]"
main.py:31:17 - error: Argument of type "dict[Cat, str]" cannot be assigned to parameter "value" of type "SupportsItems[Animal, Animal]" in function "accept_wide"
  "dict[Cat, str]" is incompatible with protocol "SupportsItems[Animal, Animal]"
    "items" is an incompatible type
      Type "() -> dict_items[Cat, str]" is not assignable to type "() -> Iterable[tuple[K@SupportsItems, V@SupportsItems]]"
        Function return type "dict_items[Cat, str]" is incompatible with type "Iterable[tuple[K@SupportsItems, V@SupportsItems]]"
          "dict_items[Cat, str]" is not assignable to "Iterable[tuple[K@SupportsItems, V@SupportsItems]]" (reportArgumentType)
main.py:33:19 - error: Argument of type "dict[Dog, Animal]" cannot be assigned to parameter "value" of type "SupportsItems[Cat, Animal]" in function "accept_narrow"
  "dict[Dog, Animal]" is incompatible with protocol "SupportsItems[Cat, Animal]"
    "items" is an incompatible type
      Type "() -> dict_items[Dog, Animal]" is not assignable to type "() -> Iterable[tuple[K@SupportsItems, V@SupportsItems]]"
        Function return type "dict_items[Dog, Animal]" is incompatible with type "Iterable[tuple[K@SupportsItems, V@SupportsItems]]"
          "dict_items[Dog, Animal]" is not assignable to "Iterable[tuple[K@SupportsItems, V@SupportsItems]]" (reportArgumentType)
```

## Output on main 2981f9f1ce

```
main.py:23:17 - information: Type of "value.items" is "() -> Iterable[tuple[Animal, Animal]]"
main.py:31:17 - error: Argument of type "dict[Cat, str]" cannot be assigned to parameter "value" of type "SupportsItems[Animal, Animal]" in function "accept_wide"
  "dict[Cat, str]" is incompatible with protocol "SupportsItems[Animal, Animal]"
    "items" is an incompatible type
    Type "() -> dict_items[Cat, str]" is not assignable to type "() -> Iterable[tuple[Cat, Animal]]" (reportArgumentType)
main.py:33:19 - error: Argument of type "dict[Dog, Animal]" cannot be assigned to parameter "value" of type "SupportsItems[Cat, Animal]" in function "accept_narrow"
  "dict[Dog, Animal]" is incompatible with protocol "SupportsItems[Cat, Animal]"
    "items" is an incompatible type
    Type "() -> dict_items[Dog, Animal]" is not assignable to type "() -> Iterable[tuple[Cat, Animal]]" (reportArgumentType)
```
