# unreduced-sympy-order-dependent: sympy: 14 record(s) attributed to checking-order dependence, not reduced to a standalone repro

- Records: P2983, P2984, P2985, P3408, P3409, P3410, P1686, P1687, P1697, P1698, P1564, P1690, P2857, P2964
- Responsible commit: 
- Rule(s): 
- Status: unreduced

## Notes

These differences are checking-order dependent: they appear or disappear depending on which project files are analysed first, so they cannot be reproduced by a standalone file.

Clusters (ledger reasons):
- cluster 56 (3 records, verified-regression): the new Point/Segment attribute branch is false for the original fixed Circle reflection; broader warnings already existed and different degenerate constructor inputs can return a point or segment (manticore-entity-independent-audit.json)
- cluster 60 (3 records, unverified): new One warning appears in the full-project parent/commit transition, but selected canonicalization results are TensMul and no general One-returning path or static violation was established (sympy-test-handoffs-independent-audit.json) Repeated original tests a
- cluster 79 (2 records, verified-regression): Two removed RewriteRule argument warnings are false for exercised trig-polynomial integrations, but full-project b57fefae2 overlays reveal new_integrand Expr and rewritten Basic both becoming Unknown; injected nonexistent-member checks disappear. The original
- cluster 81 (2 records, verified-regression): The retained matrix indexing operator errors simplify Integer|Basic|Expr to Basic, a nominally equivalent supertype, but their results i and j lose Integer|Unknown|Expr to Unknown and injected nonexistent-member diagnostics disappear. Original single-index tes
- cluster 144 (1 records, unverified): A retained Product division warning changes a conditional Product* alternative to synthesized Self@Product between full-project cd578624f and bd343ad2a snapshots; the exact commit is not isolated. Selected original tests reach the site with Expr operands, whil
- cluster 151 (1 records, verified-regression): The removed list += tuple warning is false for the two constructed unevaluated Meijer examples, whose list extension succeeds; three original tests passed without reaching the site. Full-project exact-parent overlays show arg2.args losing tuple[Basic, ...] to
- cluster 173 (1 records, unverified): Full-project exact-parent bd343ad2a to b57fefae2 changes the retained _combine_removed argument message from a flat tuple union to a deeper nested tuple union. The original test passes and reaches the call three times with flat Python tuples, and the helper so
- cluster 177 (1 records, unverified): The new Basic.as_leading_term warning appears in full-project parent bd343ad2a to b57fefae2. Three constructed ordinary Meijer expressions succeed with Expr returns; five selected original tests did not reach the exact call. A constructed subclass whose replac
