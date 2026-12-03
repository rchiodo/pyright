# a07-esphome-enum-mapper: Generic EsphomeEnumMapper.from_esphome with an Unknown argument now returns V | None, causing attribute assignment errors (Home Assistant ESPHome)

- Records: HO5, HO6, HO7
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: verified

## Notes

Uses Python 3.12 (PEP 695 class syntax). aioesphomeapi is intentionally left unresolved (reportMissingImports disabled) so its names are Unknown, as in the benchmark environment; no install is needed.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.12):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
0 diagnostics
```

## Output on main 2981f9f1ce

```
main.py:39:14 - error: Cannot assign to attribute "_attr_hvac_modes" for class "EsphomeClimateEntity*"
  Expression of type "list[HVACMode | None]" cannot be assigned to attribute "_attr_hvac_modes" of class "EsphomeClimateEntity"
    "list[HVACMode | None]" is not assignable to "list[HVACMode]"
      Type parameter "_T@list" is invariant, but "HVACMode | None" is not the same as "HVACMode"
      Consider switching from "list" to "Sequence" which is covariant (reportAttributeAccessIssue)
main.py:41:14 - error: Cannot assign to attribute "_attr_swing_modes" for class "EsphomeClimateEntity*"
  Expression of type "list[str | None]" cannot be assigned to attribute "_attr_swing_modes" of class "EsphomeClimateEntity"
    Type "list[str | None]" is not assignable to type "list[str] | None"
      "list[str | None]" is not assignable to "list[str]"
        Type parameter "_T@list" is invariant, but "str | None" is not the same as "str"
        Consider switching from "list" to "Sequence" which is covariant
      "list[str | None]" is not assignable to "None" (reportAttributeAccessIssue)
main.py:48:31 - error: Cannot assign to attribute "_attr_mode" for class "EsphomeNumber*"
  Type "NumberMode | None" is not assignable to type "NumberMode"
    "None" is not assignable to "NumberMode" (reportAttributeAccessIssue)
```
