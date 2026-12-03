# a07-unknown-overload-prefect-flow: Call with Unknown argument now selects the first (NoReturn/None-returning or coroutine) overload instead of Unknown (Prefect flow/task)

- Records: P913, P914, P915, P916, P917, P918, P919, P920, P921, P922, P923, P924, P925, P926, P927, P928, P929, P930, P931, P932, P933, P934, P935, P936, P937, P938, P939, P940, P941, P942, P943, P944, P945, P946, P947, P948, P949, P950, P951, P952, P953, P954, P955, P956, P957, P958, P959, P960, P961, P962, P963, P964, P965, P966, P967, P968, P969, P970, P971, P972, P973, P974, P975, P976, P977, P978, P979, P980, P981, P982, P983, P984, P985, P986, P987, P988, P989, P990, P991, P992, P993, P994, P995, P996, P997, P998, P999, P1000, P1001, P1002, P1003, P1004, P1005, P1006, P1007, P1008, P1009, P1010, P1011, P1012, P1013, P1014, P1015, P1016, P1017, P1018, P1019, P1020, P1021, P1022, P1023, P1024, P1025, P1026, P1027, P1028, P1029, P1030, P1031, P1032, P1033, P1034, P1035, P1036, P1037, P1038, P1039, P1040, P1041, P1042, P1043, P1044, P1045, P1046, P1047, P1048, P1049, P1050, P1051, P1052, P1053, P1054, P1055, P1056, P1057, P1058, P1059, P1060, P1061, P1062, P1063, P1064, P1065, P1066, P1067, P1068, P1069, P1070, P1071, P1072, P1073, P1074, P1075, P1076, P1077, P1078, P1079, P1080, P1081, P1082, P1083, P1084, P1085, P1086, P1087, P1088, P1089, P1090, P1093, P1094, P1095, P1096, P1097, P1098, P1099, P1100, P1101, P1102, P909, P910, P911, P912, P1091
- Responsible commit: a07bbdeae
- Rule(s): 
- Status: verified

## Notes

Mimics Prefect Flow/Task __call__ overloads. Unknown fixture values (unannotated pytest-style parameters) make the call ambiguous; 1.1.414 evaluates to Unknown, while a07bbdeae (revert of nested overload materialization, #11739) picks an early overload. Parent e4967c79c matches release. Runtime execution prints 42.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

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
main.py:68:11 - error: Object of type "None" is not subscriptable (reportOptionalSubscript)
main.py:77:5 - error: Result of async function call is not used; use "await" or assign result to variable (reportUnusedCoroutine)
```
