# Pyright diagnostic comparison

Primer revision 105 is final. 105 primer records remain undetermined because no reliable oracle settled them: SymPy 93, scikit-learn 7, JAX 2, and one each in xarray, Ibis and Open Library.
All Home Assistant records are now classified.

The comparison uses Pyright 1.1.414 at
[a28cce4077](https://github.com/microsoft/pyright/commit/a28cce4077d87b80bead12de809f79845e39c8ba)
and the selected main build at
[2981f9f1ce](https://github.com/microsoft/pyright/commit/2981f9f1ce41be5c15667da1f7a3cfda4f245089).

## Results by dataset

| Dataset | Records | Expected or no new regression | Regression or qualified change | Undetermined |
|---|---:|---:|---:|---:|
| Real-project primer | 3,560 | 2,609 | 846 | 105 |
| Django performance workload | 32 | 31 | 1 | 0 |
| pandas performance workload | 1,160 | 580 | 580 | 0 |
| Home Assistant performance workload | 48 | 44 | 4 | 0 |

A record is an added, removed, or paired changed diagnostic, not necessarily a distinct bug.
Some regression entries are additional misleading details at locations that already had warnings,
or losses of type precision shown with constructed consumers. Classifications based on particular
runtime witnesses do not establish correctness for all possible inputs.

## pandas `ellipsis` alias effects

The typeshed update in
[824f8ab0b](https://github.com/microsoft/pyright/pull/11874) removed the `ellipsis = EllipsisType`
alias from `builtins`. NumPy 2.1.3 stubs still use the bare name `ellipsis` for ndarray index keys,
so it becomes `Unknown`; the third `ndarray.__getitem__` overload then accepts any key and returns
`ndarray[Any, Unknown]`. A full pandas replay that restores the alias reverses 25 diagnostic
differences.

Seventeen removed diagnostics remain **expected** for the exercised inputs: PA42, PA49, PA73,
PA294, PA295, PA564, PA568, PA571, PA572, PA869, PA873, PA918, PA919, and PA1012–PA1015. The
affected operations use valid keys, so these removals are appropriate for these records. This is
not a deliberate fix, though: accepting any key can hide invalid indexing elsewhere.

Eight added false-positive diagnostics or misleading messages remain **regressions**: PA8, PA137,
PA138, PA140, PA144, PA337, PA340, and PA878. Each includes the `ndarray[Any, Unknown]` arm
introduced by the alias removal. PA8, PA337, and PA340 are attributed to 824f8ab0b; the other five
also require the call-site inference change in
[b57fefae2](https://github.com/microsoft/pyright/pull/11953). These verdicts were already present
in the report and remain unchanged; the primer ledger is unchanged.

The primer and performance workloads use different project revisions or environments; do not add
their counts. The performance workloads for scikit-learn and SymPy duplicate the primer's old and
new message multisets and are not listed again. At some locations, the two inventories pair
messages differently.

## Examples

- In the pandas performance workload, 349 added messages are false positives for the witnessed
  paths; another 231 add false-positive messages at already-flagged locations. For example, 48
  warnings claim that `.codes` is accessed on a `DatetimeArray`, while the exercised receivers
  were `Categorical` objects.
- A separate constructed SymPy control shows that `Basic() + oo` raises `TypeError`, but the
  candidate no longer reports the corresponding operator error. This control is not a newly
  missed diagnostic at the original primer location.
- A separate typeshed control shows valid `IOBase` subclasses rejected for their `read` signatures:
  the required-size form is rejected for Python 3.11 and the no-argument form for Python 3.12.
  These control diagnostics are not included in the primer totals.
- Three added ESPHome errors are false positives that occur only when `aioesphomeapi` is
  unresolved. For `EsphomeEnumMapper[Unknown, HVACMode].from_esphome(<Unknown>)`, 1.1.414 selects
  the first overload (`HVACMode`), as typing spec overload Step 5 requires. The candidate returns
  `HVACMode | None`. The change comes from
  [a07bbdeae](https://github.com/microsoft/pyright/commit/a07bbdeae085f59396acee8739c7d862dd3a1ff1),
  which reverts nested overload materialization. Explicit `Any` arguments already produce the union
  on every build.
- The removed Telldus error is expected. Both builds keep the primary `partial(Session, …)`
  argument error. The old build also let the unsolved `_T@partial` type variable propagate, which
  caused an `object*` cascade. Commit `b57fefae2` ([microsoft/pyright#11953](https://github.com/microsoft/pyright/pull/11953)) infers `Unknown` instead.

## Evidence

The full primer report and per-record ledger are:

`diagnostic-classification.md`

`classify\verification.json`

The performance-workload records and the overlap and count reconciliation are:

`performance-diagnostic-differences.json`

`pyright-diagnostic-inventory-reconciliation.json`

`homeassistant-remaining-four-evidence.json`

This snapshot uses primer ledger SHA-256
`94a4720facbf9d2bae191399e48683b11bceba833506fb367856cf020ff54889`.
