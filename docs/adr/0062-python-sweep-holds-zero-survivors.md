# ADR-0062: The Python mutation sweep holds zero survivors

**Date:** 2026-12-28
**Status:** Accepted

## Context

ADR-0033 reported cosmic-ray survivors in the monthly Python sweep and never made a cell red for
them, because every project had hundreds. That no longer holds: with #382 every Python project is
at 0 survivors or declared equivalents. The per-PR gate (ADR-0044, ADR-0048) keeps changed code
there, but it cannot see drift that no PR causes: a new Python release, a tool bump that adds
operators, a survivor that depends on the runner. The Rust sweep has been red on such a survivor
since ADR-0042.

## Decision

1. **`make mutants` passes `--max-survivors 0`**, as `make mutants-diff` does. One survivor makes
   the cell red, in CI and locally. A timeout still counts as a kill.
2. **The failure issue names the survivor.** `STATUS_OUT` receives the whole output of
   `cosmic_ray_cell_status.py`, so the `mutation-failure-python` issue lists line, column,
   operator and diff of each survivor, at most 20 lines for each cell. A body over GitHub's limit is cut.
3. **The monthly comment on the `mutation-report-python` issue stops.** It would say 0 every month,
   and a survivor has the failure issue. The table stays in the run's summary, and the locations
   stay for 90 days in artifact `mutants-survivors-python`.
4. **A cell leaves `marker/loop-began` before it calls `make`**, so the issue names the right cause
   when a runner dies during the run.

This supersedes two parts of ADR-0033: "survivors are reported and never make a cell red", and the
standing report issue.

## Consequences

- A survivor that appears without a code change turns the monthly sweep red. To close the issue,
  kill the survivor locally with `make -C <project> mutants`, merge, and dispatch
  `mutation-testing-python.yml` with no `subproject`: only a green full sweep closes it.
- A bump of `cosmic-ray` or Python can add survivors. Its PR runs a full sweep on its branch first.
- A red sweep changes only the "run" badge in the README, as for Rust; the scores stay at the last green run.

## Related

- ADR-0033 (fail-closed, sharded Python runs; partly superseded)
- ADR-0042 (the same rule for Rust)
- ADR-0044, ADR-0048 (the per-PR gates)
