# b57-sklearn-functiontransformer-self-transform: b57fefae2: nested self-method call-site inference exposes validate_data's str/tuple return arms through FunctionTransformer.transform

- Records: P714, P715, P716, P717, P718, P719, P720, P721, P722, P723, P724, P725, P726, P727, P728, P729, P730, P731, P732, P733, P734, P735, P736, P737
- Responsible commit: b57fefae2
- Rule(s): reportAttributeAccessIssue
- Status: verified

## Notes

Mechanism: b57fefae2 (#11953, 'Preserve bound receivers during contextual return inference') makes call-site return inference work for a method called on a bound receiver: `self._transform(X, func=self.func)` inside the unannotated FunctionTransformer.transform. Before, that nested self-call inferred Unknown, so transform's inferred return type was Unknown. Now `func` narrows from `Unknown | None` to `_identity`, which returns X. X is validate_data's inferred return union. Because the X/y parameters of validate_data default to the string 'no_validation', their inferred types are `str`, so the union includes `str` and `tuple[str, str]` (and, in sklearn, `tuple[Unknown, Unknown | Any]` from check_X_y). The caller passes an unannotated (Unknown) y, so no call-site inference is done for transform itself, and its general inferred return type is used. ndim, shape and squeeze are then reported on the str and tuple arms. The repro mirrors sklearn/compose/_target.py:281-283 and test_target.py (`transformer_.transform(...).squeeze()`). It flips exactly at parent bd343ad2a -> b57fefae2. Verdict unchanged (verified-regression): at runtime, validate_data with skip_check_array=False returns check_array output for a supplied X, never the 'no_validation' string or a (str, str) tuple. The new arms come from default-value parameter inference, not from reachable values.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:67:21 - information: Type of "y_trans" is "Unknown"
```

## Output on main 2981f9f1ce

```
main.py:67:21 - information: Type of "y_trans" is "str | tuple[str, str] | Array | tuple[Array, Array] | Unknown"
main.py:68:20 - error: Cannot access attribute "ndim" for class "str"
  Attribute "ndim" is unknown (reportAttributeAccessIssue)
main.py:68:20 - error: Cannot access attribute "ndim" for class "tuple[Array, Array]"
  Attribute "ndim" is unknown (reportAttributeAccessIssue)
main.py:68:20 - error: Cannot access attribute "ndim" for class "tuple[str, str]"
  Attribute "ndim" is unknown (reportAttributeAccessIssue)
main.py:68:42 - error: Cannot access attribute "shape" for class "str"
  Attribute "shape" is unknown (reportAttributeAccessIssue)
main.py:68:42 - error: Cannot access attribute "shape" for class "tuple[Array, Array]"
  Attribute "shape" is unknown (reportAttributeAccessIssue)
main.py:68:42 - error: Cannot access attribute "shape" for class "tuple[str, str]"
  Attribute "shape" is unknown (reportAttributeAccessIssue)
main.py:69:31 - error: Cannot access attribute "squeeze" for class "str"
  Attribute "squeeze" is unknown (reportAttributeAccessIssue)
main.py:69:31 - error: Cannot access attribute "squeeze" for class "tuple[Array, Array]"
  Attribute "squeeze" is unknown (reportAttributeAccessIssue)
main.py:69:31 - error: Cannot access attribute "squeeze" for class "tuple[str, str]"
  Attribute "squeeze" is unknown (reportAttributeAccessIssue)
```
