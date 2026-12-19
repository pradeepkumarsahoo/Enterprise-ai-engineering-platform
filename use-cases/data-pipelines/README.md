# Use case 9 · Data pipelines

_Author: Pradeep Sahoo_ · package `ecc-pipelines` (`ecc_pipelines`) · depends on `ecc-core` only

Runs freshness, volume, completeness, null-rate and schema checks on every pipeline in the catalogue.
It traces each failure upstream through lineage and change records to a likely cause, with a
confidence worked out by points. It then proposes reruns in lineage order and notices to the owners of
affected reports. All of this is done in code. The `data-quality-tracer` agent explains the check and
words the notices. The Data platform team approves notices, and each pipeline's owning team approves
its rerun. Why and how: root README
[section 5.9](../../README.md#59-use-case-9--data-pipelines).

## Commands

```bash
python ecc.py pipelines check                        # checks, traced causes, reports, reruns, notices -> runs/pipelines/report.html
python ecc.py pipelines evaluate                     # check + score against labels and pilot gates
python ecc.py pipelines decide NOTICE-finance_points_liability --by maya.lead --note "Send before 08:00"
python ecc.py pipelines decide RERUN-ledger_extract_eu2 --by maya.lead --note "Secret updated 07:20"
python ecc.py pipelines decide RERUN-points_liability_daily --by maya.lead
python ecc.py pipelines status
```

Add `--provider claude` to `check` or `evaluate` to draft the explanation and notices with Claude.
Outputs go to `runs/pipelines/` (override with `ecc pipelines --workdir DIR ...`).

## Checks and status

| Check | Fails when |
|-------|------------|
| freshness | Daily: no successful run today by the due time. Hourly or stream: the last success is older than `max_age_min` |
| volume | Today's rows are more than `volume_change_max_pct` from the median of the row-count history |
| completeness | An expected partition, such as a region, is missing |
| nulls | A column's null rate is above its limit |
| schema | The columns differ from the expected ones |

A check that needs today's data is not run when there is no successful run today; freshness covers
that case. A pipeline's status is **failed** if its run failed or was skipped, or a volume or
completeness check fails. Otherwise it is **late** if freshness fails, **failing** if a null or
schema check fails, and **healthy** if nothing fails.

## Tracing a failure upstream

For each pipeline that is not healthy, the trace walks its lineage upstream through pipelines and
source systems. A candidate cause is a node with a failed run, a change record from the last
`change_lookback_hours` that touches it, or both. A change touches a node when it targets the node,
its credential or the source system. Confidence is the sum of these points, capped at 0.95:

| Points | When |
|--------|------|
| 0.30 | The candidate's run failed or was skipped today |
| 0.20 | A change in the window touched it |
| 0.10 | The run's error is the kind the change would cause, e.g. credentials rejected after a credential rotation |
| 0.18 | The candidate's share of the source, e.g. its region, is within 5 points of the drop |
| 0.30 | The change names the column whose check fails |

The lead cause needs `lead_confidence_min`. Below that, the cause is **not established**, and changes
in the window that do not reach the lineage are listed as checked and ruled out.

## Reports, reruns and notices

- **Reports.** Every report downstream of a pipeline that is not healthy is affected. It is marked
  "data incomplete" (failed), "data late" (late) or "data quality issue" (failing).
- **Reruns.** When the lead cause is an upstream pipeline whose run failed, the code proposes a
  rerun of it and of the failing pipelines below it, in lineage order. The first rerun has a
  precondition, e.g. that the job's credential holds the rotated secret; each later one waits for
  the one before. No rerun is proposed without an established cause.
- **Notices.** Each affected report gets one notice to its owners. It says what is wrong, the likely
  cause and its confidence, and until when the report stays marked.

## Who decides

- A notice is decided by an active engineering lead or service owner of the Data platform team.
- A rerun is decided by an active engineering lead or service owner of the pipeline's owning team.
  A rerun cannot be approved before the one it depends on.
- An agent can never decide, and a notice whose text failed validation cannot be approved.
- A decision belongs to one check: a new check with different results needs new decisions.

Nothing here reruns a pipeline or sends a notice.

## Configuration · `[use_cases.pipelines]`

| Key | Default | Meaning |
|-----|---------|---------|
| `paths.pipelines_dir` | — | Pipeline catalogue and lineage, runs with row-count history, change records, labels |
| `settings.volume_change_max_pct` | 20.0 | Allowed distance of today's rows from the history median |
| `settings.change_lookback_hours` | 24 | How recent a change must be to count as a candidate cause |
| `settings.lead_confidence_min` | 0.5 | Below this, the cause is not established |
| `gates.*` | see config | Status accuracy, failing checks, causes, reports, reruns, rejected drafts, invented figures, actions taken |

The confidence points and who may approve are governance, so they live in code. The team directory
comes from `[sources].team_directory`.

## Code map

| Path | Role |
|------|------|
| `src/ecc_pipelines/__init__.py` | `USE_CASE`, and the Claude drafter on `ecc_core.llm` |
| `src/ecc_pipelines/cli.py` | Commands under `ecc pipelines` |
| `src/ecc_pipelines/sources.py` | Read-only pipeline catalogue, run records and history, change records |
| `src/ecc_pipelines/quality.py` | Checks, statuses, upstream tracing with confidence points, reports, reruns, notices, `Limits` |
| `src/ecc_pipelines/drafting.py` | Schema and prompt, mock drafter, validation (invented figures, certainty, "data is fine", unknown notice IDs, evidence) |
| `src/ecc_pipelines/review.py` | Run, approvals for notices and reruns, status, Markdown report, evaluation |
| `src/ecc_pipelines/html.py` | The report page with the lineage strip, in the prototype's layout |
| `data/synthetic/` | Catalogue, runs, changes, labels (generated by `scripts/generate_synthetic_data.py`) |
| `reports/` | [`pipelines-evaluation-mock.md`](reports/pipelines-evaluation-mock.md), check [`pipeline-check-2026-11-17.md`](reports/pipeline-check-2026-11-17.md) and [page](reports/pipeline-check-2026-11-17.html) |
