# Pyright 1.1.414 → main diagnostic comparison

Interactive report: [index.html](https://rchiodo.github.io/pyright/) — every diagnostic difference between Pyright 1.1.414 (`a28cce4077`) and main (`2981f9f1ce`), grouped by causing commit, then project and file.

- `index.html` — interactive report (filter by verdict, project, commit).
- `pyright-diagnostic-full-report.csv` — one row per diagnostic record.
- `pyright-diagnostic-summary.md` — summary of totals and notable groups.
- `repros/` — one small project per distinct cause for every regression and undetermined record (21 verified on both builds, 50 that could not be reduced, with the reason).
- `evidence/` — replay, probe and audit artifacts referenced by the records.

Totals: 4,800 records. Primer (revision 105, final): 2,609 expected, 846 regression or qualified, 105 undetermined.
