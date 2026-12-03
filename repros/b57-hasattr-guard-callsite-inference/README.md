# b57-hasattr-guard-callsite-inference: Call-site return inference of an unannotated helper now exposes a default str branch, adding an attribute error after a hasattr guard (scikit-learn FunctionTransformer)

- Records: P756, P757, P758, P759, P760, P761, P762, P763, P764, P765, P766, P767
- Responsible commit: b57fefae2
- Rule(s): 
- Status: verified

## Notes

Line 22 (Transformer.transform) is the new diagnostic; it appears between exact parent bd343ad2a and b57fefae2. The benchmark records name str / tuple branches of the real sklearn validation helper; this reduction yields a Literal['no_validation'] branch through the same unannotated default-parameter return. direct_guard and unguarded are unchanged controls (hasattr narrowing was already unsupported on concrete str/tuple types). Runtime controls pass when executed.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:28:21 - information: Type of "value" is "str | tuple[int, int]"
main.py:29:21 - error: Cannot access attribute "columns" for class "str"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:29:21 - error: Cannot access attribute "columns" for class "tuple[int, int]"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:33:17 - error: Cannot access attribute "columns" for class "str"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:37:17 - information: Type of "t.transform(x)" is "Unknown | None"
```

## Output on main 2981f9f1ce

```
main.py:22:24 - error: Cannot access attribute "columns" for class "Literal['no_validation']"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:28:21 - information: Type of "value" is "str | tuple[int, int]"
main.py:29:21 - error: Cannot access attribute "columns" for class "str"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:29:21 - error: Cannot access attribute "columns" for class "tuple[int, int]"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:33:17 - error: Cannot access attribute "columns" for class "str"
  Attribute "columns" is unknown (reportAttributeAccessIssue)
main.py:37:17 - information: Type of "t.transform(x)" is "Unknown | None"
```
