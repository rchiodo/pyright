# b57-sklearn-learning-curve-train-sizes: b57fefae2: learning_curve's general inferred return now carries NDArray[float64] from the train_sizes default through the unannotated _translate_train_sizes helper

- Records: P591, P592, P593, P595, P596, P597, P598, P599, P600, P601, P602, P603, P604, P605
- Responsible commit: b57fefae2
- Rule(s): reportAssignmentType
- Status: verified

## Notes

Mechanism: learning_curve is unannotated and its train_sizes parameter defaults to np.linspace(0.1, 1.0, 5), so Pyright infers the parameter as NDArray[float64] when it infers learning_curve's general return type. learning_curve's body is complex enough that callers do not get call-site return inference (the repro's loop padding stands in for the real body; without it, call-site inference with the caller's Unknown argument yields NDArray[Unknown] on both builds). Inside that general inference, the nested call `_translate_train_sizes(train_sizes, n)` to an unannotated helper returned NDArray[Unknown] at parent bd343ad2a and returns NDArray[float64] at b57fefae2 (#11953, contextual return inference change; a reveal_type probe at that call shows exactly this flip). The first element of both returned tuples therefore changes from NDArray[Unknown] to NDArray[float64] in the pre-existing tuple-size-mismatch message. The size-mismatch diagnostic itself is unchanged (it comes from the return_times 3-vs-5 union). Verdict unchanged (verified-regression): callers pass fractional lists such as [0.3, 0.6, 0.9], and _translate_train_sizes converts them to integer sample counts (astype(int)), so float64 describes the default argument rather than the returned array (sklearn-learning-curve-audit.json). The repro's asarray/unique stubs omit the int conversion; it demonstrates the inference flip, not the runtime dtype.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:87:17 - information: Type of "learning_curve(estimator, X, y, train_sizes=train_sizes)" is "tuple[NDArray[Unknown], Unknown, Unknown, Unknown, Unknown] | tuple[NDArray[Unknown], Unknown, Unknown]"
main.py:88:5 - error: Expression with type "tuple[NDArray[Unknown], Unknown, Unknown, Unknown, Unknown] | tuple[NDArray[Unknown], Unknown, Unknown]" cannot be assigned to target tuple
  Type "tuple[NDArray[Unknown], Unknown, Unknown, Unknown, Unknown]" is incompatible with target tuple
    Tuple size mismatch; expected 3 but received 5 (reportAssignmentType)
```

## Output on main 2981f9f1ce

```
main.py:87:17 - information: Type of "learning_curve(estimator, X, y, train_sizes=train_sizes)" is "tuple[NDArray[float64], Unknown, Unknown, Unknown, Unknown] | tuple[NDArray[float64], Unknown, Unknown]"
main.py:88:5 - error: Expression with type "tuple[NDArray[float64], Unknown, Unknown, Unknown, Unknown] | tuple[NDArray[float64], Unknown, Unknown]" cannot be assigned to target tuple
  Type "tuple[NDArray[float64], Unknown, Unknown, Unknown, Unknown]" is incompatible with target tuple
    Tuple size mismatch; expected 3 but received 5 (reportAssignmentType)
```
