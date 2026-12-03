# unreduced-sympy-cd578624f-order-dependent: sympy: 3 cd578624f binder-driven records that flip only under full-project evaluation order

- Records: P1810, P1892, P3106
- Responsible commit: cd578624f
- Rule(s): reportAttributeAccessIssue
- Status: unreduced

## Notes

P1810 (polys/fields.py:110) and P1892 (polys/rings.py:274) lose `Cannot access attribute "order" for class "Options"`: opt changes from Unknown|Options to Unknown (Options.clone assigns obj[option] = value in loops). P3106 (simplify/trigsimp.py:1252) gains `Cannot access attribute "as_coeff_Mul" for class "Basic"`. Attribution: full-project SymPy runs. Disabling either binder hunk alone (cd57nbIdx, cd57nbCall) or swapping in the parent codeFlowEngine.js (cd57engOld) does not revert these 3. Disabling both binder hunks (cd57nbBoth) reverts them, and the whole-project output is identical to parent 543798c27 (+0/-0). See classify/sympy-cd578624f-hunk-revert.json. Blocking construct: evaluation order across the 1,568-file project. Selected-file replays of sympy/polys/fields.py+rings.py and of sympy/simplify/trigsimp.py (in the SymPy tree, same venv) show the parent state on BOTH 543798c27 and cd578624f. A reduced Options/clone/build_options mimic infers `Options` on both builds. The flip needs an earlier file to start inference of these helpers inside a circular dependency, and that file has not been identified. Ledger verdicts are unchanged.
