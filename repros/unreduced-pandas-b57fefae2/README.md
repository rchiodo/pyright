# unreduced-pandas-b57fefae2: b57fefae2: call-site inference of get_array(DataFrame) now reads DataFrame._values through the narrowed <subclass of DataFrame and Index/Series> receiver instead of Unknown

- Records: PA342, PA343, PA344, PA345, PA346, PA347, PA348, PA349, PA350, PA351, PA352, PA353, PA354, PA355, PA356, PA357, PA358, PA359, PA360, PA361, PA362, PA363, PA364, PA365, PA366, PA367, PA368, PA369, PA370, PA371, PA372, PA373, PA374, PA375, PA376, PA377, PA378, PA379, PA380, PA381, PA382, PA383, PA384, PA385, PA386, PA387, PA388, PA389
- Responsible commit: b57fefae2
- Rule(s): reportAttributeAccessIssue
- Status: verified

## Notes

Mechanism: test code calls the unannotated helper get_array(df, "a") with a DataFrame, so Pyright performs call-site return inference with obj: DataFrame. Inside, `isinstance(obj, Index)` and `isinstance(obj, Series)` narrow obj to the synthesized intersections `<subclass of DataFrame and Index>` / `<subclass of DataFrame and Series>`, and `obj._values` resolves to DataFrame._values, declared `np.ndarray | DatetimeArray | TimedeltaArray | PeriodArray` (pandas/core/frame.py:1112). At parent bd343ad2a that member access on the narrowed receiver evaluated to Unknown during call-site (contextual) return inference, so get_array(df) returned `ndarray | Categorical | Any | ExtensionArray | Unknown`. b57fefae2 (#11953, 'Preserve bound receivers during contextual return inference') keeps the receiver, so the declared union flows into the result and `arr.codes` is newly reported on DatetimeArray, TimedeltaArray and PeriodArray. control_method.py replaces the property with a plain method and flips the same way, so the change is in receiver binding, not property handling. Ordinary (non-call-site) evaluation of the same body reveals the declared union on both builds. The ndarray/ExtensionArray `.codes` errors and the `_get_column_array` error on the Series arm are unchanged on both builds. Verdict unchanged (regression, verified false positive): the tests pass a real DataFrame, which is never an Index or Series, and instrumentation witnessed Categorical receivers at every reported span (pandas_categorical_runtime.py). The new arms come from intersection branches that the narrowing keeps but no runtime value reaches.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
control_method.py:37:19 - error: Cannot access attribute "_get_column_array" for class "Series"
  Attribute "_get_column_array" is unknown (reportAttributeAccessIssue)
control_method.py:47:17 - information: Type of "arr" is "ndarray | Categorical | Any | ExtensionArray | Unknown"
control_method.py:48:9 - error: Cannot access attribute "codes" for class "ExtensionArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
control_method.py:48:9 - error: Cannot access attribute "codes" for class "ndarray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:40:19 - error: Cannot access attribute "_get_column_array" for class "Series"
  Attribute "_get_column_array" is unknown (reportAttributeAccessIssue)
main.py:51:17 - information: Type of "arr" is "ndarray | Categorical | Any | ExtensionArray | Unknown"
main.py:52:9 - error: Cannot access attribute "codes" for class "ExtensionArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:52:9 - error: Cannot access attribute "codes" for class "ndarray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
```

## Output on main 2981f9f1ce

```
control_method.py:37:19 - error: Cannot access attribute "_get_column_array" for class "Series"
  Attribute "_get_column_array" is unknown (reportAttributeAccessIssue)
control_method.py:47:17 - information: Type of "arr" is "ndarray | Categorical | Any | DatetimeArray | TimedeltaArray | PeriodArray | ExtensionArray"
control_method.py:48:9 - error: Cannot access attribute "codes" for class "DatetimeArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
control_method.py:48:9 - error: Cannot access attribute "codes" for class "ExtensionArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
control_method.py:48:9 - error: Cannot access attribute "codes" for class "PeriodArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
control_method.py:48:9 - error: Cannot access attribute "codes" for class "TimedeltaArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
control_method.py:48:9 - error: Cannot access attribute "codes" for class "ndarray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:40:19 - error: Cannot access attribute "_get_column_array" for class "Series"
  Attribute "_get_column_array" is unknown (reportAttributeAccessIssue)
main.py:51:17 - information: Type of "arr" is "ndarray | Categorical | Any | DatetimeArray | TimedeltaArray | PeriodArray | ExtensionArray"
main.py:52:9 - error: Cannot access attribute "codes" for class "DatetimeArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:52:9 - error: Cannot access attribute "codes" for class "ExtensionArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:52:9 - error: Cannot access attribute "codes" for class "PeriodArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:52:9 - error: Cannot access attribute "codes" for class "TimedeltaArray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
main.py:52:9 - error: Cannot access attribute "codes" for class "ndarray"
  Attribute "codes" is unknown (reportAttributeAccessIssue)
```
