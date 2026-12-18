# Use case 8 · API contracts

_Author: Pradeep Sahoo_ · package `ecc-contracts` (`ecc_contracts`) · depends on `ecc-core` only

Compares each proposed event or API schema with the published one and classifies every field
change by rule. It finds every consumer from the service catalogue and from traces, and works out
each consumer's impact from the fields it reads and the contract tests that cover them. It also sets
up a migration plan and the notices to consumer teams. All of this is done in code. The
`contract-guardian` agent explains the check and words the notices. The producer team approves each
notice, and consumers own their migration. Why and how: root README
[section 5.8](../../README.md#58-use-case-8--api-contracts).

## Commands

```bash
python ecc.py contracts check                        # classify changes, consumer impacts, plan, notices -> runs/contracts/report.html
python ecc.py contracts evaluate                     # check + score against labels and pilot gates
python ecc.py contracts decide NOTICE-PointsAccrued-notification-worker --by lee.lead --note "Send Monday"
python ecc.py contracts decide NOTICE-PointsAccrued-promotion-engine --by dana.owner --reject --note "Same team; talk instead"
python ecc.py contracts status
```

Add `--provider claude` to `check` or `evaluate` to draft the explanation and notices with Claude.
Outputs go to `runs/contracts/` (override with `ecc contracts --workdir DIR ...`).

## How a change is classified

Each field of the proposed schema is compared with the published one. A field is keyed by its name,
and for an API also by whether it is in the request or the response.

| Rule | When | Breaking | Failure |
|------|------|----------|---------|
| renamed | A field disappears and a new field names it in `renamed_from` | yes | silent for readers; an error for a request field |
| removed | A field consumers read disappears | yes | silent: old readers get a default value |
| type changed | Same field, different type | yes | error |
| number changed | Same protobuf field, different field number | yes | silent |
| required added | A new required request field | yes | error, for every caller |
| made required | An optional request field becomes required | yes | error, for every caller |
| added optional | A new optional field, or any new response or event field | no | — |
| request field removed | The producer ignores it if it is still sent | no | — |

The proposed schema must start from the published version. A change based on an older version is
an error, not a guess.

## Who is affected

Consumers are the declared ones (service catalogue) plus the observed ones (traces in the last
`trace_window_days`). For a breaking change, each consumer gets one impact:

| Impact | When |
|--------|------|
| unknown | No traces in the window, so what it reads is not established |
| safe | It reads none of the affected fields, and no request-side rule applies |
| contract test fails | It is hit, and a CI contract test asserts on a field it is hit by, so CI catches it before release |
| breaks silently | It is hit, no test covers it, and the failure is silent |
| breaks with an error | It is hit, no test covers it, and the failure raises an error |

A contract test only counts if it asserts on the affected field. A consumer with a test that skips
the field still breaks silently.

The check also reports three kinds of finding:
- a consumer seen in traces but not declared in the catalogue;
- a catalogue entry that disagrees with CI about contract tests;
- a consumer with no owner in the catalogue.

## Migration plan and notices

For each breaking change, the plan follows expand, migrate, contract:
1. The producer publishes the new version alongside the old one and writes or serves both.
2. Each affected consumer moves, most at risk first: breaks silently, then breaks with an error,
   then unknown usage, then contract test fails.
3. Consumers without a contract test get one, and undeclared consumers are registered in the
   catalogue.
4. The old version is retired no earlier than `retire_after_days` after the new one is published,
   and only when traces show zero reads of it.

Each affected consumer with an owner gets one notice, addressed to its owning team. An affected
consumer without an owner is listed as blocked, because nobody can be notified.

## Who decides

Only an active engineering lead or service owner of the producer's team may approve or reject a
notice. The team directory says who that is. The producer owns the change and the migration it asks
of others. An agent never can decide, and a notice whose text failed validation cannot be approved.
A decision belongs to one check: a new check with different results gets a new check ID and needs
new decisions. Nothing here sends a notice or changes a schema.

## Configuration · `[use_cases.contracts]`

| Key | Default | Meaning |
|-----|---------|---------|
| `paths.contracts_dir` | — | Schema registry, proposed changes, traces, contract tests, labels |
| `settings.trace_window_days` | 7 | Consumers and the fields they read come from this many days of traces |
| `settings.retire_after_days` | 30 | The old version stays published at least this long after its successor |
| `gates.*` | see config | Classification, impact accuracy, findings, notices, rejected drafts, invented figures, notices sent |

Owners and declared consumers come from `[sources].catalogue`, which change risk also reads. The
team directory comes from `[sources].team_directory`.

## Code map

| Path | Role |
|------|------|
| `src/ecc_contracts/__init__.py` | `USE_CASE`, and the Claude drafter on `ecc_core.llm` |
| `src/ecc_contracts/cli.py` | Commands under `ecc contracts` |
| `src/ecc_contracts/sources.py` | Read-only schema registry, proposed changes, traces, contract tests and catalogue |
| `src/ecc_contracts/checks.py` | Field rules, consumer impacts, findings, migration plan, notices, `Limits` |
| `src/ecc_contracts/drafting.py` | Schema and prompt, mock drafter, validation (invented figures, compatibility claims, unknown notice IDs, evidence) |
| `src/ecc_contracts/review.py` | Run, producer-team approvals, status, Markdown report, evaluation |
| `src/ecc_contracts/html.py` | The report page with the schema diff, in the prototype's layout |
| `data/synthetic/` | Registry, proposed changes, traces, contract tests, labels (generated by `scripts/generate_synthetic_data.py`) |
| `reports/` | [`contracts-evaluation-mock.md`](reports/contracts-evaluation-mock.md), check [`contract-check-2026-11-17.md`](reports/contract-check-2026-11-17.md) and [page](reports/contract-check-2026-11-17.html) |
