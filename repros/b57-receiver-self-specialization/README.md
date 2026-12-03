# b57-receiver-self-specialization: Call-site return inference now specializes Self/synthesized-self return types to the concrete receiver (Self@Entity / Entity* -> Point)

- Records: P1678, P1679, P1680, P1681
- Responsible commit: b57fefae2
- Rule(s): reportAttributeAccessIssue
- Status: verified

## Notes

Entity.reflect has an unannotated parameter, so its return type is inferred per call site. Before b57fefae2 the inferred return leaked the method's own Self@Entity (printed Entity* when narrowed) to the caller; b57fefae2 partially specializes the call-site return type with the bound receiver, so the caller sees Point (or Point | Triangle). The diagnostic at line 28 exists on both builds; only the class named in the message changes. Mirrors SymPy GeometryEntity.reflect -> Point and pandas Self@Index/Index* -> Index. Moved from: unreduced-sympy-b57fefae2 (4)

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.12):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:24:13 - information: Type of "p.reflect(1)" is "Self@Entity"
main.py:26:13 - information: Type of "t.reflect(1)" is "Self@Entity"
main.py:28:3 - error: Cannot access attribute "tz" for class "Entity*"
  Attribute "tz" is unknown (reportAttributeAccessIssue)
main.py:7:25 - error: Cannot access attribute "missing" for class "None"
  Attribute "missing" is unknown (reportAttributeAccessIssue)
```

## Output on main 2981f9f1ce

```
main.py:24:13 - information: Type of "p.reflect(1)" is "Point"
main.py:26:13 - information: Type of "t.reflect(1)" is "Point | Triangle"
main.py:28:3 - error: Cannot access attribute "tz" for class "Point"
  Attribute "tz" is unknown (reportAttributeAccessIssue)
main.py:7:25 - error: Cannot access attribute "missing" for class "None"
  Attribute "missing" is unknown (reportAttributeAccessIssue)
```
