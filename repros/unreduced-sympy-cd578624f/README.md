# unreduced-sympy-cd578624f: cd578624f: variable-index assignment in a loop collapses a recursive helper's inferred return to Unknown

- Records: P2598, P2617, P2624, P2638, P2651, P2659, P2701, P2715, P2718, P1584, P1592, P1622, P1672, P1673, P1674, P2873, P2875, P2573, P2575, P2577, P2579, P2574, P2576, P2578, P2580, P2637, P2658, P2714, P2717, P2722, P2723, P2724, P2725, P2583, P2589, P2732, P2584, P2590, P2733, P2663, P2664, P2671, P2605, P2694, P1560, P2560, P2585, P2586, P2591, P2686, P2734, P3183
- Responsible commit: cd578624f
- Rule(s): reportAttributeAccessIssue
- Status: verified

## Notes

Mechanism: cd578624f (#11612) added a binder hunk ('Key presence changes the containing TypedDict's narrowed type') that adds the base expression of an Index assignment target (`args` in `args[i] = ...`) to the current scope's code-flow expressions. Inside a loop, _trackCodeFlowExpressions uses a fresh set that becomes the loop label's affected expressions, so `args` is now tracked by the loop label, and later reads of `args` go through the loop. Before this change, `args[i]` was not a supported reference and `args` was never added. In SymPy's recursive, unannotated separatevars -> _separatevars helpers, the inferred return type then collapses from `Mul | Expr` (SymPy: Expr | Abs | Basic | ...) to Unknown. Every downstream diagnostic loses its known-type alternatives, and checks on those values disappear. The repro (main.py) reproduces this standalone: the parent 543798c27 and release show `Mul | Expr` plus the two injected attribute errors; cd578624f and main show Unknown and no errors. Hunk-revert evidence (classify/sympy-cd578624f-hunk-revert.json): with only this hunk disabled in built binder.js (cd57nbIdx), the repro and 52 of 55 full-project SymPy records revert to the parent. Swapping in the parent codeFlowEngine.js (cd57engOld) does not revert them. The other 3 cd578624f records (P1810, P1892, P3106) are in unreduced-sympy-cd578624f-order-dependent. Inferred, not traced: that loop evaluation is left incomplete during recursive return inference. Ledger verdicts are unchanged.

## Reproduce

Run from this folder (no third-party packages to install; `pyrightconfig.json` pins Python 3.11):

```
node -e "require('Q:/src/primer-cmp/bis/packages/snap/a28cce407/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\a28cce407\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # release 1.1.414 (a28cce4077)
node -e "require('Q:/src/primer-cmp/bis/packages/snap/2981f9f1c/out/packages/pyright-internal/src/pyright.js').main()" -- --outputjson --typeshedpath Q:\src\primer-cmp\bis\packages\snap\2981f9f1c\typeshed --pythonpath <bare Python 3.11 venv>\Scripts\python.exe   # main (2981f9f1ce)
```

Equivalently: `pyright --outputjson` with the matching Pyright build and its bundled typeshed.

## Output on release a28cce4077 (1.1.414)

```
main.py:77:17 - information: Type of "r" is "Mul | Expr"
main.py:78:7 - error: Cannot access attribute "no_such_member" for class "Expr"
  Attribute "no_such_member" is unknown (reportAttributeAccessIssue)
main.py:78:7 - error: Cannot access attribute "no_such_member" for class "Mul"
  Attribute "no_such_member" is unknown (reportAttributeAccessIssue)
```

## Output on main 2981f9f1ce

```
main.py:77:17 - information: Type of "r" is "Unknown"
```
