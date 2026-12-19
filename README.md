# Engineering Command Centre — Stakeholder Materials

_Author: Pradeep Sahoo_

Materials for the stakeholder review and pilot approval of the **Engineering Command Centre**,
a governed AI layer for the software lifecycle and production operations.

**What this platform does**

- **Connects** the tools engineering teams already use (monitoring, code, tickets, cloud cost,
  security, identity) and links their data into one evidence trail.
- **Investigates and flags** with AI agents: incidents, risky releases, capacity, DR, data and
  access gaps, stale runbooks and unclear ownership. Every answer is backed by source records.
- **Recommends, never acts alone.** A named person approves every consequential step, and
  everything is recorded in an audit log.

> Independently developed reference concept. All data shown is synthetic, and the prototype uses a
> deterministic mock AI provider. Nothing here is a production outcome.

**Code:** nine use cases are implemented, one folder each under [`use-cases/`](use-cases/), on a
shared [`core/`](core/), configured by [`config/product.toml`](config/product.toml).
1. **Incident investigation:** on past incidents first, then alongside on-call engineers.
2. **Knowledge & runbooks:** stale runbooks, repeat incidents and drafted fixes.
3. **Architecture & ADLC:** from a requirement document to options scored against NFRs, a drafted ADR
   and stories, NFR traceability and a container diagram.
4. **Change risk:** a pre-deploy risk score from rules, similar past changes, release conditions and a
   two-person release gate.
5. **FinOps:** amortised spend by team from a FOCUS, AWS or Azure cost export, statistically flagged
   anomalies with their likely cause, daily alerts within days of a jump, reservations and savings
   plans, and recommendations with estimated and realised savings in separate columns. A tagging
   agent checks every cloud resource and proposes tag fixes for the owning team to approve, and a
   customisable dashboard shows the cost of each team.
6. **Capacity planning:** the next promotion's peak forecast from weekly peaks and the promotions
   calendar, headroom and first constraint per service, and sized scaling proposals for the platform team.
7. **Resilience & DR:** recovery targets compared with measured drills, DR plan steps checked against
   the platform inventory and past drills, and sandbox drill requests with the plan corrected, for
   the owning team to approve.
8. **API contracts:** proposed event and API schemas checked field by field for breaking changes,
   every consumer found from the catalogue and traces with its impact, a migration plan, and notices
   to consumer teams for the producer team to approve.
9. **Data pipelines:** freshness, volume, completeness and null-rate checks on every pipeline, each
   failure traced upstream through lineage and change records to a likely cause with a confidence,
   reruns in lineage order and notices to the owners of affected reports, for approval.

See [section 5](#5-implementation) for what is built and
[section 6](#6-decisions-and-trade-offs-made-during-development) for the decisions behind it.

![Command Centre overview](docs/stakeholder/screenshots/01-overview.png)

---

## 1. Problem statement

**Engineering teams make high-stakes decisions from scattered evidence, under time pressure, with
no consistent record of why.**

Most organisations already own good tools for monitoring, tickets, code, cost and security. The
problem is that the evidence for any single decision is spread across many of them:

- **Evidence is fragmented.** Logs, metrics, deployments, tickets, code, cost exports and scanner
  results have separate owners and separate screens.
- **Context is rebuilt by hand.** During an incident, an on-call engineer opens a dashboard, a log
  search, the deploy history, a runbook wiki and a chat channel, then pieces the story together.
  The same happens in design reviews, security triage and budget cycles.
- **AI arrives ungoverned.** Assistants are adopted team by team, each with its own data handling,
  and none shares approval rules, evaluation or an audit trail.

Where the gap shows up today:

| Area | What happens today | Business impact |
|------|--------------------|-----------------|
| Production support | On-call engineers correlate logs, deploys and dashboards by hand | Longer outages; senior staff pulled off roadmap work |
| Architecture and delivery | Requirements become designs and backlogs through meetings and copy-paste | Slow starts; needs such as data residency or cost surface late |
| Security | Findings pile up without exposure or reachability context | Fix effort spent on the wrong findings |
| Cloud and licence cost | Spend reviewed after the fact, in spreadsheets | Idle resources and overlapping licences go unnoticed |
| AI governance | Assistants used without approval gates, evaluation or audit | Changes nobody can explain or reproduce |
| Change and release risk | Releases judged from the diff alone, without dependents, test gaps or incident history | Avoidable change failures and rollbacks |
| Runbooks and incident learning | Runbooks drift from how systems really work; post-incident actions stay open | The same incidents recur; new on-call engineers lose time |
| Service ownership and end-of-life software | No current map of who owns a service, what depends on it, or which runtimes are past support | Unowned services and unplanned upgrade work |
| Capacity and performance planning | Scaling decisions made after slowdowns, not from trends | Peak-time outages or over-provisioning |
| Disaster recovery that is never tested | DR plans exist on paper; failover is not exercised | Unknown recovery time when it matters |
| API and contract breakage between teams | Producers change events or APIs without knowing who consumes them | Cross-team incidents that fail silently |
| Data pipeline quality | Broken or late data is noticed by business users first | Wrong reports and decisions; trust in data drops |
| Access and permissions sprawl | Production access is granted and never removed | Security exposure; audit findings |
| Joiners, leavers and fragmented ownership | Ownership is recorded differently in four places; when people leave or move, what they own, know and can access goes unnoticed | Orphaned services, lost knowledge and leftover access; slow onboarding |

*Qualitative assessment from discovery conversations. The pilot measures a real baseline in its
first two weeks rather than relying on industry figures.*

---

## 2. What it solves

The Command Centre is **one governed layer above the tools teams already use**. It reads their data
through read-only adapters, connects it into a single evidence trail, uses AI to help interpret it,
and keeps a named person accountable for every consequential action.

**How it solves an engineering organisation's problems**

| Problem today | What the platform does | What changes for the organisation |
|---------------|------------------------|-----------------------------------|
| Incidents diagnosed by hand across many tools | Correlates deploys, metrics, logs and runbooks into evidence-linked hypotheses with confidence and known gaps | Faster first diagnosis; senior engineers back on roadmap work |
| Designs and backlogs built through meetings and copy-paste | Drafts architecture options, ADRs, NFR traceability and stories from a structured requirement | Faster project starts; residency, cost and other needs surface early |
| Security findings without context | Ranks findings by exposure, reachability and asset tier; tracks approved exceptions | Fix effort goes to findings that can actually be exploited |
| Cost reviewed after the fact | Flags spend anomalies with likely causes; open-formula TCO; estimated and realised savings tracked apart | Waste found while it can still be stopped; finance can trace every estimate |
| AI tools adopted without rules | One policy, approval, audit and evaluation model shared by every agent | AI use the organisation can explain, reproduce and audit |
| Releases judged from the diff alone | Scores each release on rule-based risk factors and similar past incidents; suggests release conditions | Fewer change failures and rollbacks |
| Runbooks drift; lessons are lost | Checks runbooks against what responders actually did; flags repeat incidents and overdue follow-ups | The same incident stops coming back |
| No map of owners, dependents or end-of-life software | Builds a service catalogue with blast radius and a transparent debt-priority score | Upgrade and ownership work planned, not discovered in an outage |
| Scaling decided after slowdowns | Forecasts peaks from metrics and business calendars; shows headroom per service | Capacity in place before the peak; idle capacity released |
| DR plans never tested | Compares recovery targets with measured drills; finds broken plan steps; drafts sandbox drills | Recovery time known and proven, not assumed |
| API changes break other teams | Detects breaking changes, lists every consumer, drafts migration plans and notices | Cross-team breakages caught before release |
| Bad data found by report users | Monitors pipeline freshness and quality; traces failures upstream through lineage | Data issues fixed before decisions are made on them |
| Access granted and never removed | Continuously reviews production access: unused, standing admin and leaver grants | Smaller attack surface; audit evidence available at any time |
| People leave, knowledge and ownership leave too | Hands over what leavers own, reconciles conflicting ownership records, drafts onboarding packs | No orphaned services; joiners productive sooner. Never used to judge individuals |

**How it works**

1. **Read** — read-only adapters pull logs, metrics, deploys, tickets, code, cost exports and findings.
2. **Reason** — the platform links records, retrieves runbooks and proposes hypotheses with a
   confidence level and a list of what it could not establish.
3. **Approve** — anything consequential waits for a person with the right role and a written reason.
   Requesters cannot approve their own requests.
4. **Record** — the ticket, report or simulated action is written to an append-only audit trail,
   linked by a correlation ID.

**What it is, and what it is not**

| It is | It is not |
|-------|-----------|
| Decision support that shows its evidence and confidence | An autonomous operator with production access |
| Controlled automation behind named human approval | A replacement for engineering judgement |
| One shared layer for policy, approvals, audit and evaluation | Another monitoring, ticketing or scanning tool |
| Measured: every AI workflow has a reproducible test suite | A source of vendor quotes or individual performance scores |

**Why existing tool categories don't cover it**

| Category | Strong at | What stays missing |
|----------|-----------|--------------------|
| Observability and AIOps | Telemetry, alerting, anomaly detection | Links to code, tickets, cost and security; approval and audit for actions |
| Coding assistants | Writing and explaining code in the editor | Operational context, organisation-wide policy, evaluation and audit |
| ITSM and work tracking | Process, ownership, workflow state | Evidence gathering and analysis across sources |
| FinOps and security platforms | Deep analysis in their own domain | Cross-domain trade-offs, such as the cost and risk of a design choice |

**Modules** (on shared services: agent registry, model gateway, policy engine, approvals, audit,
evaluations, data provenance)

| Module | What it does |
|--------|--------------|
| Command centre | KPIs, each traced to the records it was calculated from |
| Production support | Evidence-backed incident investigation and post-incident reports |
| Knowledge & runbooks | Runbook drift checked against real incidents, repeat-incident detection, overdue post-incident actions |
| Capacity planning | Peak forecasts from metrics and the promotions calendar; headroom per service; scaling proposals |
| Resilience & DR | Recovery targets vs. measured drill results; broken plan steps; sandbox DR drills |
| Architecture & ADLC | Proposals, ADRs and NFR traceability from a structured requirement |
| Developer assistant | Scaffolds, test suggestions and PR review, shown as diffs for approval |
| Change risk | Pre-deploy risk score from rule-based factors, similar past incidents and suggested release conditions |
| API contracts | Breaking-change detection on events and APIs, affected consumers, migration plan |
| Jira & delivery | Backlog generation, sprint risk, blocked and ageing work, release notes |
| Chaos engineering | Sandbox-only experiments with abort rules and SLO comparison |
| Data pipelines | Freshness, volume and quality checks; failures traced upstream through lineage |
| Licensing & TCO | Multi-year estimates with open formulas and editable prices |
| FinOps | Cost anomalies and recommendations; estimated and realised savings kept apart |
| Security | Findings prioritised by exposure and reachability; exceptions approved and tracked |
| Service catalogue | Ownership, dependencies and end-of-life runtimes, with a transparent debt-priority formula |
| Access review | Continuous review of production access: unused, standing-admin and leaver grants |
| Joiners & leavers | Ownership handover for leavers and movers, conflicting ownership records, onboarding packs for joiners |
| Engineering intelligence | DORA-style measures at team level, never used to rank individuals |

**Built-in guardrails:** evidence before conclusions; permissions, money and state changes handled
by plain code and policy rather than the model; secrets redacted before any model call; logs,
tickets and code treated as untrusted input so they cannot override policy; synthetic, imported and
AI-generated data labelled as such.

**How AI agents handle these use cases**

Every agent follows the same pattern: it reads through read-only adapters, the numbers come from
plain code and rules, the agent explains and drafts, and a person decides anything consequential.

| Use case | Agent | Reads (read-only) | What the agent does | What a person decides |
|----------|-------|-------------------|---------------------|-----------------------|
| Capacity planning | `capacity-planner` | Metrics, promotions calendar, service catalogue | Explains the forecast (computed in code), names the first constraint, drafts scaling proposals, lists unknowns | Platform team approves any scaling change; their pipeline applies it |
| Disaster recovery | `dr-readiness-checker` | DR plans, drill records, change records | Finds untested plans and steps that reference retired infrastructure; drafts a corrected sandbox drill | SRE approves the drill; it runs through Chaos engineering |
| API contracts | `contract-guardian` | Schema registry, API specs, service catalogue, traces | Explains breaking changes found by rules, lists affected consumers, drafts the migration plan and notices | Producer team approves sending notices; consumers own their migration |
| Data pipelines | `data-quality-tracer` | Pipeline runs, lineage, change records | Traces a failed check upstream to a likely cause, with evidence and confidence; drafts the notice to report owners | Data platform approves notices and reruns |
| Access sprawl | `access-reviewer` | Identity provider, cloud IAM, CI/CD access logs, HR feed | Writes the reason for each recommended removal; risk is set by rules | Identity team approves and applies; the agent never grants or removes access |
| Joiners, leavers and ownership | `ownership-steward` | HR feed (dates only), service catalogue, repository history, on-call, cost tags | Lists what a leaver owns, proposes new owners, drafts handover notes, reconciles conflicting ownership records, drafts onboarding packs | The leaver reviews notes; the manager approves new owners; the team lead approves joiner access |

The joiner and leaver agent looks at ownership, knowledge and access only. It never measures
individual performance.

---

## 3. Business outcomes

The pilot is designed to show these outcomes. Targets are left blank on purpose: they are set with
sponsors after the baseline is measured in weeks 1–2.

| Outcome | Who benefits | How it is measured in the pilot | Target |
|---------|--------------|----------------------------------|--------|
| Faster incident diagnosis | SRE, on-call, customers | Time from alert to first evidence-backed hypothesis, agent vs. manual | [__ min] |
| Trustworthy AI recommendations | SRE, risk | Share of agent outputs that cite source records | [__%] |
| Fewer unsupported claims | SRE, risk | Unsupported-claim rate in the evaluation suite plus SRE review | [under __%] |
| Engineers find it useful | Engineering | Accept/reject rate on each recommendation | [__%] |
| AI use stays governed | Security, audit, leadership | Actions executed without approval (from the audit log) | **0** |

Outcomes expected as the platform extends beyond the pilot slice:

- **Engineering leadership** — team-level delivery insight (deployment frequency, lead time, change
  failure rate, time to restore) with sample sizes, to find system bottlenecks.
- **Architects and developers** — less blank-page work: draft proposals, ADRs, stories and review
  comments, clearly marked for human review.
- **Security** — remediation effort directed at findings that are exposed and reachable.
- **Finance** — traceable TCO and savings estimates, with realised savings tracked separately.
- **Risk and audit** — one record of who did what, why, and who approved it.
- **Release and platform teams** — risky changes flagged before deploy, with the factors and past
  incidents behind the score.
- **On-call engineers** — runbooks kept in line with what responders actually do, and repeat
  incidents surfaced with their open follow-up actions.
- **Service owners** — a current view of ownership, dependents and runtimes nearing end of support.
- **Platform teams** — capacity shortfalls found weeks before a peak, and DR plans proved by drills.
- **Data and analytics teams** — broken pipelines caught and traced before report users notice.
- **Engineering managers** — clean handovers when people leave, and faster onboarding for joiners.
- **Security and identity teams** — production access that shrinks back after people move or leave.

**Proposed pilot:** eight weeks, read-only, incident investigation on [2–3 services]. Weeks 1–2
measure the human baseline; weeks 3–4 replay 15–20 past incidents with known causes; weeks 5–8 run in
shadow mode alongside on-call engineers. Go/no-go review at week 8.

---

## 4. Screenshots from the prototype

All screens use synthetic data and the mock AI provider. Captured from
[`prototype/command-centre-prototype.html`](docs/stakeholder/prototype/command-centre-prototype.html) at 1440 px width.

### Overview — command centre
Open incidents, change failure rate, pending approvals and cloud spend. Each figure names the records
it comes from. Agent activity shows runs, failures, latency and estimated model cost.

![Overview](docs/stakeholder/screenshots/01-overview.png)

### Production support — incident investigation (INC-1042)
`membership-api` latency rose tenfold after deploy v2.14. Latency and DB-pool charts mark the deploy.
The leading hypothesis (pool limit cut from 50 to 20) has a confidence score and links to evidence
E1–E7. A competing hypothesis is ruled down, and the "could not establish" list states what the
agent doesn't know. A prompt-injection attempt in the logs is flagged and ignored. Remediation steps
are simulated and need approval.

![Incident investigation](docs/stakeholder/screenshots/02-incident-investigation.png)

### Approvals — human in the loop
Each request shows its risk, environment and the permission the decider needs. A written reason is
mandatory, and requesters cannot approve their own requests.

![Approvals](docs/stakeholder/screenshots/03-approvals.png)

### Audit log
An append-only record of actor, action, target, outcome and correlation ID, including denied
actions such as a blocked tool call.

![Audit log](docs/stakeholder/screenshots/04-audit-log.png)

### Architecture & ADLC
Two architecture options for a global loyalty platform compared against requirements, a container
view, NFR coverage with gaps, and open questions for the business. Marked as a draft for architect
review.

![Architecture](docs/stakeholder/screenshots/05-architecture.png)

### Architecture & ADLC — from a requirement document (working code)
Unlike the other screenshots, this one is not the prototype. It is the proposal page produced by the
real code (use case 3, [section 5.3](#53-use-case-3--architecture--adlc)) from the sample
[requirement document](use-cases/architecture-adlc/data/synthetic/requirement-document.md).
On the left, the requirement extracted from the document, each NFR's target and whether it is traced,
and the document flags (an API key redacted, an embedded instruction ignored). On the right, the
container diagram of the preferred option, drawn in code from the pattern library, with each component
labelled with the NFRs it satisfies. Regenerate with `python scripts/screenshots.py architecture`.

![Architecture from a requirement document](docs/stakeholder/screenshots/18-architecture-from-document.png)

### FinOps
Monthly spend by team, a statistically flagged anomaly with its likely cause, and recommendations
that track estimated and realised savings in separate columns.

![FinOps](docs/stakeholder/screenshots/06-finops.png)

### FinOps — cloud cost by team (working code)
Like the change-risk screenshot below, this is not the prototype. It is the report page produced by
the real code (use case 5, [section 5.5](#55-use-case-5--finops)) from the synthetic cost export.
Monthly spend by team with November's forecast, two flagged anomalies with their likely cause and
confidence, and recommendations whose estimated and realised savings sit in separate columns.
Regenerate with `python scripts/screenshots.py finops`.

![FinOps: cloud cost by team](docs/stakeholder/screenshots/20-finops-cost-by-team.png)

### FinOps — cost by team dashboard (working code)
The customisable dashboard written by `ecc finops dashboard`
([sample page](use-cases/finops/reports/cost-by-team-dashboard.html)). Monthly cost per team with
November's forecast, budgets compared with that forecast (Loyalty and Platform are over), and
controls for the view (today's tags, approved or all tag proposals), cost basis, months,
environments, categories and the split of shared costs. Below it, the tagging agent's proposals:
each waits for the owning team, and nothing is tagged by the system.
Regenerate with `python scripts/screenshots.py dashboard`.

![FinOps: cost by team dashboard](docs/stakeholder/screenshots/21-finops-dashboard.png)

### Licensing & TCO
A multi-year estimate with the formula shown, using a fictional vendor and fictional prices.

![Licensing and TCO](docs/stakeholder/screenshots/07-licensing-tco.png)

### Engineering intelligence
DORA-style measures with sample sizes and date range, and bottlenecks by team. No individual
rankings.

![Engineering intelligence](docs/stakeholder/screenshots/08-engineering-intelligence.png)

### Change risk — pre-deploy assessment
A release of `loyalty-ledger` scores 7.1 out of 10. Each factor (a pool-size change matching
INC-1042, a schema migration, an event contract change, a coverage gap, the deploy window) has a
weight and links to a record. The score comes from versioned rules, not the model. The agent
suggests release conditions, and a score of 7 or more needs a second approver.

![Change risk](docs/stakeholder/screenshots/09-change-risk.png)

### Change risk — pre-deploy assessment (working code)
Like the requirement-document screenshot below, this is not the prototype. It is the risk report
produced by the real code (use case 4, [section 5.4](#54-use-case-4--change-risk)) for the
`loyalty-ledger` v3.8 release in the dummy ServiceNow instance. The score of 9.3 is the sum of eight
rule-based factors, each linked to a record, and three similar past changes were each followed by an
incident. The release conditions were drafted and then validated against the evidence, and the gate
waits for two approvers. Regenerate with `python scripts/screenshots.py change`.

![Change risk assessment](docs/stakeholder/screenshots/19-change-risk-assessment.png)

### Knowledge & runbooks
Runbook health checked against what responders did in real incidents. RB-017 still names a
setting removed two releases ago, and a draft edit is offered to the owning team. Pool exhaustion
has recurred three times in 90 days while its follow-up action is overdue.

![Knowledge and runbooks](docs/stakeholder/screenshots/10-knowledge-runbooks.png)

### Service catalogue
Ownership, tier, runtime support status and dependents for each service, ranked by a
deterministic debt-priority formula. Shows the blast radius of `loyalty-ledger` and states where
dependency data is missing.

![Service catalogue](docs/stakeholder/screenshots/11-service-catalogue.png)

### Capacity planning
Peak readiness for a double-points weekend. The forecast is computed in code from 13 weeks of
metrics and the promotions calendar; `loyalty-ledger` is 31% short of write capacity. The agent
explains the forecast, lists what it could not establish, and drafts a scaling proposal for approval.

![Capacity planning](docs/stakeholder/screenshots/12-capacity-planning.png)

### Capacity planning — working code
Not the prototype: the page written by use case 6 ([section 5.6](#56-use-case-6--capacity-planning))
for the Dec 6–7 weekend. Weekly peaks with the forecast against capacity, headroom per service, what
could not be established, and sized proposals waiting for the platform team.
Regenerate with `python scripts/screenshots.py capacity`.

![Capacity plan](docs/stakeholder/screenshots/22-capacity-plan.png)

### Resilience & DR
Recovery targets compared with measured drill results. Two tier-0/1 services have never been
drilled, and the `loyalty-ledger` plan restores from a backup vault retired in July. The agent drafts
a corrected sandbox drill that runs through Chaos engineering.

![Resilience and DR](docs/stakeholder/screenshots/13-resilience-dr.png)

### Resilience & DR — working code
Not the prototype: the page written by use case 7 ([section 5.7](#57-use-case-7--resilience--dr))
from the synthetic drill records. 5 of 12 tier-0 and tier-1 services were drilled in the last year.
`loyalty-ledger` and `partner-gateway` were never drilled, and `inventory-service` is "not
established" because its drill recorded no data loss. Two plans have steps that use retired
infrastructure. The first drill request runs in the sandbox with step 4 corrected to
`backup-vault-eu2`.

![Use case 7: disaster recovery readiness](docs/stakeholder/screenshots/23-dr-readiness.png)

### API contracts
A rename in the `PointsAccrued` event is caught before release. Four consumers are affected; one
would break silently and one has unknown usage. The agent drafts a migration plan and the notices
to consumer teams.

![API contracts](docs/stakeholder/screenshots/14-api-contracts.png)

### API contracts — working code
Not the prototype: the page written by use case 8 ([section 5.8](#58-use-case-8--api-contracts))
from the synthetic schema registry and traces. `PointsAccrued` v3 renames `pts` to `points` in the
same `loyalty-ledger` v3.8 release that change risk scores. `notification-worker` would break
silently, `promotion-engine`'s contract test fails, and `partner-gateway` sent no traces, so its
usage is unknown. Traces also find `membership-api`, a consumer the catalogue does not list.

![Use case 8: API contracts breaking-change check](docs/stakeholder/screenshots/24-api-contracts-check.png)

### Data pipelines
A finance report's source pipeline lost 38% of its rows. The agent traces it through lineage to a
skipped regional extract after a credential rotation, and drafts the notice to report owners.

![Data pipelines](docs/stakeholder/screenshots/15-data-pipelines.png)

### Data pipelines — working code
Not the prototype: the page written by use case 9 ([section 5.9](#59-use-case-9--data-pipelines))
from the synthetic pipeline catalogue and run records. `points_liability_daily` is 38% below its
28-day median and region EU-2 is missing. The likely cause is `ledger_extract_eu2`, which skipped its
02:10 run after CHG-2233 rotated its credential (medium-high, 0.78). The cause of the late
`campaign_attribution` is not established, because no change touched its lineage.

![Use case 9: data quality and freshness](docs/stakeholder/screenshots/25-data-pipelines-check.png)

### Access review
Production access reviewed continuously: a leaver with live database access, an ownerless admin
service account, a team mover's old deploy rights and standing admin grants. Rules set the risk,
the agent writes the reason, and the identity team applies any removal.

![Access review](docs/stakeholder/screenshots/16-access-review.png)

### Joiners & leavers
A leaver's handover: code, runbooks, jobs, alert routes and pending approvals, each with a proposed
new owner. Ownership records that disagree across four sources are reconciled, and a joiner gets
an onboarding pack and a practice incident.

![Joiners and leavers](docs/stakeholder/screenshots/17-joiners-leavers.png)

---

## 5. Implementation

Code: [`core/`](core/) + one package per use case in [`use-cases/`](use-cases/) · Python 3.11+ ·
standard library only · 273 automated tests · each package builds as an installable wheel. Nine use
cases are implemented, in priority order:

| # | Use case | Status | What it proves |
|---|----------|--------|----------------|
| 1 | Incident investigation, on past incidents then in shadow mode | Implemented | Evidence-backed diagnosis is accurate and useful, with zero risk |
| 2 | Knowledge & runbooks | Implemented | The same platform stops incidents repeating: stale runbooks fixed, follow-ups chased |
| 3 | Architecture & ADLC | Implemented | A requirement document becomes a reviewed design: options scored against NFRs in code, an ADR, stories and a diagram, with no invented figures |
| 4 | Change risk | Implemented | Risky changes are caught before release, with every point of the score traceable and a two-person gate the agent cannot bypass |
| 5 | FinOps | Implemented | Cost anomalies are flagged with a likely cause while they can still be stopped, and savings are estimated by formula and then measured from the bill, never mixed |
| 6 | Capacity planning | Implemented | The next peak is forecast in code from history and the promotions calendar; missing data shows as unknown, not safe |
| 7 | Resilience & DR | Implemented | Recovery readiness comes from measured drills, never from plans on paper; broken plan steps are found before a real recovery, and drills run in the sandbox only |
| 8 | API contracts | Implemented | Breaking changes are found by rule before release, every consumer's impact comes from what it actually reads and which tests cover it, and a silent break is called out as one |
| 9 | Data pipelines | Implemented | Bad data is caught before report users see it, each failure is traced to a likely cause with a confidence anyone can recompute, and an unproven cause stays "not established" |

All nine share the same building blocks: read-only sources, evidence numbered in code, a deterministic
first pass, one structured model call with no tools, validation in code, policy-set approvals, an
append-only audit log and an evaluation against held-out labels.

### 5.1 Use case 1 — Incident investigation

**Why first.** It is read-only and needs only 3–4 sources most organisations already have. It
starts on **past** incidents, so it carries zero risk, and each answer is objectively right or wrong
against the known root cause. Every engineering leader feels outage pain. It also forces the shared
parts every later module needs.

```mermaid
flowchart LR
    A[Read-only adapters<br/>deploys · metrics · logs<br/>flags · dependencies · runbooks] --> B[Evidence builder<br/>numbers computed in code<br/>secrets redacted<br/>injection flagged]
    B --> C[Rule-based detectors<br/>candidate causes<br/>with a prior score]
    C --> D[Model call<br/>mock or Claude Opus 5.5<br/>no tools, structured JSON]
    D --> E[Validation in code<br/>unknown evidence IDs removed<br/>risk + approval set by policy]
    E --> F{Mode}
    F -->|replay| G[Score against held-out labels<br/>pilot gates]
    F -->|shadow| H[Review queue for SRE lead<br/>engineer feedback<br/>on-call not paged]
    B -.-> L[(Append-only<br/>audit log)]
    E -.-> L
    H -.-> L
```

1. **Read.** Adapters expose read methods only, behind a tool allow-list. No write, restart or
   notify method exists anywhere in the package.
2. **Build evidence.** Records become numbered evidence (E1, E2, …), with before/after-onset
   statistics computed in code. Secrets are redacted and instruction-like text is flagged.
3. **Detect.** Eight deterministic detectors propose candidate causes, including ones they rule
   down: config change, slow query, traffic spike, dependency failure, resource leak, certificate
   expiry, feature flag and code change.
4. **Reason.** One model call ranks and explains the candidates and returns JSON. It covers
   hypotheses with confidence and cited evidence, what could not be established, and next steps.
5. **Validate.** Code removes any claim citing evidence that doesn't exist, and any hypothesis
   resting only on flagged text. It caps confidence at 0.95. Policy sets each step's risk and
   whether it needs approval.
6. **Replay or shadow.** Replay scores the result against labels the investigator never reads.
   Shadow mode writes to a review queue and collects engineer feedback.

**Result (mock provider):** **8 of 8** past incidents correct. That includes one unexplained
incident, where the right answer is "cause not established". 0 unsupported claims, 0 actions
executed, 1 injection line flagged, 1 secret redacted. Report:
[`replay-mock.md`](use-cases/incident-investigation/reports/replay-mock.md) · example:
[`example-INC-1011.md`](use-cases/incident-investigation/reports/example-INC-1011.md).

#### Extension: replay on incident history from ServiceNow

**Why.** Synthetic incidents prove the pipeline; real incident history is how accuracy gets
measured. ServiceNow already holds what replay needs: past incidents, the alert text written into
each ticket, change records, CMDB relationships, and resolution notes that state the confirmed
cause.

```mermaid
flowchart LR
    S[(ServiceNow<br/>read-only connector<br/>incident · change_request<br/>problem · cmdb_rel_ci)] --> P[Pull: split each ticket]
    P --> A[Alert-time file<br/>title · CI · alert text<br/>changes BEFORE opening<br/>upstream incidents via CMDB]
    P --> O[Outcome<br/>close notes · problem cause]
    O --> L[Labeller<br/>cause only with a verbatim quote<br/>else left unlabelled]
    A --> I[Investigator<br/>same pipeline as replay]
    I --> R[Replay score vs labels<br/>+ incident analysis]
    L --> R
```

1. **Connect, read-only.** `[connectors.servicenow]` in the product configuration sets the
   instance, transport and limits. The connector only sends GET requests to the REST Table API,
   refuses tables outside an allow-list, caps records per read, and takes credentials from
   environment variables. The configured URL is a **dummy instance**
   (`https://dev00000.service-now.com`) with `transport = "fixture"`, which reads Table API-shaped
   records from [`shared-data/synthetic/servicenow/`](shared-data/synthetic/servicenow/).
   Switching to a real instance is a config change: the URL, `transport = "http"` and a read-only
   integration user.
2. **Split every ticket.** What was known when the incident was opened goes to the investigator:
   - the title, priority and CI, and the alert text from the description;
   - change records on the same CI in the 7 days **before** opening;
   - open incidents on CIs it depends on, found through CMDB relationships.

   Close notes, close codes, resolution times and problem records are fetched through a separate
   field list and go to scoring only. A change made after opening (usually the fix) is excluded.
   Secrets are redacted and instruction-like text flagged before anything is written to disk.
3. **Label from the notes, never guess.** A cause category is recorded only when the resolution
   notes state one, with the sentence quoted word for word. Notes like "Restarted pods, issue
   resolved" stay unlabelled and are left out of the score. Labels are marked "proposed": a person
   spot-checks them before the scores are relied on.
4. **Replay and analyse.** The same investigator runs on the pulled incidents and is scored against
   the labels. An analysis lists every incident with time to resolve, stated cause, problem
   record, changes before opening and upstream incidents, plus CIs with repeat incidents and notes
   that state no cause.

**Result (dummy instance, mock provider):**
- **8 incidents pulled**, of which 6 have a cause stated in the resolution notes.
- **4 of those 6 correct**, with **0 confident-but-wrong answers**. That's below the 75%
  placeholder gate, so the run reports FAIL.
- **The 2 misses** (a config change and a traffic spike) came out "cause not established".
  Naming them needs config diffs or metrics, which ServiceNow doesn't hold.
- **The 2 tickets with vague notes** were left out of the score and listed as a data-quality
  finding.
- **Nothing leaked:** no outcome text, no fix change and no secret reached the investigator, and
  tests check this.

This is the expected shape of a real result: tickets alone support some causes, not all. The
next gain comes from connecting monitoring and the deploy pipeline. Reports:
[`servicenow-analysis-mock.md`](use-cases/incident-investigation/reports/servicenow-analysis-mock.md) ·
[`servicenow-replay-mock.md`](use-cases/incident-investigation/reports/servicenow-replay-mock.md) · example
[`servicenow-example-INC0011003.md`](use-cases/incident-investigation/reports/servicenow-example-INC0011003.md).

### 5.2 Use case 2 — Knowledge & runbooks

**Why second.** It reuses use case 1's incident data, evidence pattern, provider, audit and
evaluation, and adds one source: post-incident records. It is still zero risk, because it only
drafts edits for owners to approve. Use case 1 makes diagnosis faster; this one stops the same
incident coming back. It also improves use case 1, whose investigations cite runbooks; those
citations now show when each runbook was last validated.

```mermaid
flowchart LR
    A[Read-only sources<br/>runbooks · post-incident reviews<br/>follow-up actions · config inventory<br/>team directory] --> B[Deterministic checks<br/>stale · unowned · broken reference<br/>practice drift · missing runbook<br/>repeat incidents · overdue actions]
    B --> C[Evidence K1, K2, ...<br/>+ code-written recommendations]
    C --> D[Model call<br/>drafts wording of runbook edits only]
    D --> E[Validation in code<br/>exact quote of current step<br/>valid evidence · no removed settings]
    E --> F[Review queue per owning team<br/>accept / reject feedback]
    F --> G[Evaluation vs labels<br/>pilot gates]
    B -.-> L[(Append-only<br/>audit log)]
    E -.-> L
    F -.-> L
```

1. **Read.** Runbooks with owner and last-validated date. Post-incident reviews: what responders
   actually did, which steps they skipped, and the confirmed cause. Follow-up actions, the config
   inventory (settings removed or renamed) and the team directory (active and retired teams).
2. **Check (code).** The checks:
   - **Stale or never validated:** not validated for more than 180 days, or never validated.
   - **Unowned:** the owner team was retired; the work routes to the team that took over its services.
   - **Broken reference:** a step names a setting that has been removed.
   - **Practice drift:** responders left the runbook to resolve a recent incident.
   - **Missing runbook:** a recent cause on a service that no runbook covers.
   - **Repeat incidents:** the same cause again within 90 days.
   - **Overdue follow-up actions:** recurring causes are listed first.
3. **Recommend (code).** Validation walk-throughs, ownership changes, new runbooks and escalations
   come from fixed rules. Ownership changes and new runbooks need approval.
4. **Draft (model).** For broken references and practice drift only, the model drafts the new step
   wording, citing evidence.
5. **Validate (code).** An edit is rejected if it misquotes the current step, points at a step that
   doesn't exist, still mentions a removed setting, cites no real evidence, or duplicates another
   edit. Every accepted edit is a **draft needing owner approval**. There is no code path that
   publishes to the wiki.
6. **Review.** One review file per owning team. Owners accept or reject each edit, and the report
   tracks the acceptance rate.

**Result (mock provider):** **9 of 9** expected findings, 0 unexpected. The repeat cluster was
found: database pool exhaustion, 3 incidents across 2 services. All 4 overdue actions were found,
including the 2 on the recurring cause. 3 edits were drafted, 0 rejected and 0 published.
Reports: [`knowledge-evaluation-mock.md`](use-cases/knowledge-runbooks/reports/knowledge-evaluation-mock.md) ·
review queues for
[Membership & Identity](use-cases/knowledge-runbooks/reports/knowledge-review-membership-identity.md) and
[Loyalty](use-cases/knowledge-runbooks/reports/knowledge-review-loyalty.md).

> **Read these results with care.** The synthetic data was written alongside the rules, so these
> results show the pipelines work end to end. They do **not** predict accuracy on real data. The
> numbers that matter come from real incidents and real runbooks during the pilot, run with the
> Claude provider against the placeholder gates in
> the `gates` sections of [`config/product.toml`](config/product.toml).

### 5.3 Use case 3 — Architecture & ADLC

**Why third.** It moves the platform from operations into the start of the lifecycle, still at zero
risk: it reads a requirement, either a structured intake form or a requirement document, and drafts a proposal, and people approve every decision. It reuses the
same evidence, provider, validation, audit and evaluation pattern, and adds three sources most
organisations already have: a requirements intake form, a reference pattern library and the ADR
repository. Use cases 1 and 2 deal with failures after release; this one brings residency, recovery
and other NFRs into the design before any code is written.

```mermaid
flowchart LR
    R[Requirement document<br/>.md / .txt] --> X[Extraction<br/>model quotes the document<br/>code checks quotes + figures]
    X --> A
    A[Read-only sources<br/>structured requirement · NFRs<br/>pattern library · existing ADRs] --> B[Assessment in code<br/>every option vs every NFR<br/>meets · at risk · fails · unknown]
    B --> C[Ranking + checks in code<br/>must-NFR failure rejects<br/>ADR conflicts · open questions]
    C --> D[Model call<br/>drafts ADR wording + user stories only]
    D --> E[Validation in code<br/>no rejected option · all alternatives<br/>no invented figures · targets quoted]
    E --> F[NFR traceability + container diagram<br/>component · mechanism · ADRs · stories<br/>Mermaid, drawn in code]
    F --> G[Proposal pack<br/>review board approves ADR<br/>product owner approves stories]
    G --> H[Evaluation vs labels<br/>pilot gates]
    B -.-> L[(Append-only<br/>audit log)]
    E -.-> L
    G -.-> L
```

1. **Read.** A structured requirement: capabilities, regions, NFRs with priority and target, open
   business decisions and stakeholder notes. The reference patterns with their published estimates,
   and the existing ADRs with their status.
   - **Or start from a requirement document** (Markdown or plain text). Secrets are redacted and
     instruction-like text is flagged before the model sees it. The model extracts capabilities, NFRs,
     open decisions and notes, quoting the document for each one. Code rejects any item whose quote is
     not in the document word for word, and parses every target from the quoted text, so a figure that
     isn't in the document can never become a target. "TBD" or "not agreed" stays empty, so it becomes
     an open question. The result is marked as needing the requester's confirmation. Word or PDF
     documents are exported to Markdown first.
2. **Assess (code).** Each pattern is scored against each NFR with a fixed rule per NFR category.
   For example, availability within 0.05 points of target is at risk, and throughput is computed per
   cell × number of regions. An NFR with no agreed target is **unknown** and is never guessed.
3. **Rank and check (code).** An option that fails a must-have NFR is rejected, and the result says
   when it would become viable (for example, "viable only for a single-region launch"). The rest are
   ranked by risk, conflicts with **accepted** ADRs and cost. Superseded ADRs are ignored. Missing
   targets and undecided business questions become open questions. The next ADR number is assigned.
4. **Draft (model).** One call drafts the ADR (context, decision, consequences, one entry per
   alternative) and user stories with acceptance criteria, citing evidence (A1, A2, …).
5. **Validate (code).** A draft is rejected if the ADR chooses a rejected option or skips an
   alternative, if any text states a **figure that is not in the evidence**, if a story traces to an
   unknown capability or NFR, if its acceptance criteria don't state the NFR's numeric target, or if it
   cites no real evidence other than flagged notes. If the ADR chooses a viable option other than the
   preferred one, it is kept and the disagreement is flagged for the review board.
6. **Trace, draw and review.** Each NFR is traced to a component, a mechanism, ADRs and stories, or
   shown as a gap with the reason. Code draws a **container diagram** (Mermaid) of the preferred option
   from the pattern library: the client, the global edge, and one regional cell naming the regions.
   Each component lists the NFRs traced to it, so the picture and the traceability matrix always agree.
   A connection to a component the pattern doesn't define is reported as an issue, not drawn.
   Every run writes the proposal pack three ways: Markdown, a `.mmd` diagram file, and an **HTML page**
   that puts the requirement document and the rendered diagram side by side, followed by the option
   comparison, the ADR draft, traceability, stories and open questions (screenshot in
   [section 4](#architecture--adlc--from-a-requirement-document-working-code)). The proposal pack goes to the architecture review board (ADR) and the
   product owner (stories). Nothing is written to the ADR repository or the backlog.

**Result (mock provider):** **44 of 44** assessment cells as expected, across 4 patterns × 11 NFRs.
PAT-A (regional cells + event-sourced ledger) is preferred and PAT-D is viable but conflicts with
ADR-005. PAT-B is rejected on residency (viable only for a single-region launch) and PAT-C on RPO,
residency and idempotency. ADR-007 was drafted with 6 stories covering all 6 capabilities, and
**9 of 11** NFRs are traced. The 2 gaps (cost ceiling, DR test cadence) have no agreed target and
become open questions, as in the prototype screen. 0 drafts rejected, 0 invented figures. The
container diagram shows all 8 components of the prototype's container view, and all 9 traced NFRs.
Starting from the [requirement document](use-cases/architecture-adlc/data/synthetic/requirement-document.md)
gives the same requirement with 0 items rejected, so the same results. 1 workshop note was flagged as
instructions and its API key redacted before the model saw it. Reports:
[`architecture-evaluation-mock.md`](use-cases/architecture-adlc/reports/architecture-evaluation-mock.md) ·
proposal pack [`architecture-proposal-REQ-LOY-001.md`](use-cases/architecture-adlc/reports/architecture-proposal-REQ-LOY-001.md) ·
diagram [`architecture-container-REQ-LOY-001.mmd`](use-cases/architecture-adlc/reports/architecture-container-REQ-LOY-001.mmd) ·
page [`architecture-proposal-REQ-LOY-001.html`](use-cases/architecture-adlc/reports/architecture-proposal-REQ-LOY-001.html)
(download and open in a browser).

![Use case 3: from requirement document to architecture](docs/stakeholder/screenshots/18-architecture-from-document.png)

### 5.4 Use case 4 — Change risk

**Why fourth.** Use cases 1–3 find causes after the fact; this one stops the risky change before it
ships. It reuses nearly everything already built:
- ServiceNow change and incident history, through the read-only connector;
- the runbooks and the service catalogue;
- the evidence, validation and audit pattern;
- the replay idea, as a backtest on past changes.

It is the prototype's Change risk screen, now working code.

```mermaid
flowchart LR
    A[Read-only sources<br/>ServiceNow change + incidents<br/>PR diff · migrations · contracts<br/>CI coverage · release calendar<br/>catalogue · runbooks] --> B[Factors in code<br/>each with evidence C1, C2, ...]
    B --> C[Score = sum of weights, cap 10<br/>low · medium · high]
    B --> D[Similar past changes<br/>followed by an incident,<br/>as known at assessment time]
    C --> E[Model: summary +<br/>release conditions only]
    D --> E
    E --> F[Validation in code<br/>condition answers a fired factor<br/>cites evidence · no invented figures]
    F --> G[Risk report + release gate<br/>high = 2 approvers<br/>requester and agents cannot approve]
    G --> H[(Audit log)]
```

1. **Read.** The ServiceNow change request, and what the change contains: pull requests, config
   diffs, migrations, new queries, contract changes and coverage of changed lines. Also the service
   catalogue (SLOs, contract consumers), the release calendar (low-traffic windows, freezes, canary
   policy), runbooks, and incident history with alert-time fields only.
2. **Score (code).** Eleven rules, each citing evidence, with weights from the configuration.
   - **Settings:** a capacity or timeout setting changed, and whether it was cut sharply.
   - **History:** repeats a past incident pattern; recent incidents on the service.
   - **Data and contracts:** a migration that can lock a large table; a new unindexed query; a
     contract change, weighted by its number of consumers.
   - **Process:** a coverage gap; outside the low-traffic window or inside a freeze; no or a stale
     rollback runbook; the size of the change.

   The score is the sum, capped at 10. Low is below 3, medium from 3, high from 7.
3. **Find similar past changes (code).** A past change that shares a capacity setting, table or
   contract with this one, and was followed by an incident on its service within 48 hours. Only
   incidents already opened at assessment time count, so a backtest cannot see the future.
4. **Draft (model).** A summary and release conditions, for example "Canary 5% for 30 min; halt
   and roll back if p95 exceeds 400 ms". The model never sets or changes the score.
5. **Validate (code).** A condition is rejected if it answers a factor that did not fire, cites no
   real evidence, states a figure not in the evidence, or duplicates another.
6. **Gate (code, governance).**
   - High needs two different approvers; low or medium needs one.
   - The requester cannot approve, an agent never can, and approvers need a release role.
   - A rejection blocks the release.
   - Approvals are tied to the assessment: editing the change re-scores it and resets them.

**Result (dummy instance, mock provider):**
- **The v3.8 release** (CHG0030601) scores **9.3, high**: 8 factors, 3 similar past changes that
  were followed by INC0010987, INC0011007 and INC0011011, and 9 conditions, all valid.
  "Whether partner-gateway still reads `pts`" is reported as not established, because it has no
  contract tests.
- **The other two upcoming changes** score 4.3 (medium) and 0 (low).
- **The gate refused** the requester, an agent, a disallowed role and a duplicate approver, and
  released the high-risk change only after a second approver.
- **The backtest on 7 past changes:** 3 of the 4 changes that were followed by an incident were
  flagged, and 1 of the 4 flagged changes was a false alarm. The miss (CHG0030530) was a memory
  leak, which no change metadata reveals. The false alarm (CHG0030415) was the fix for an
  incident, which touched the same setting. The recall gate (80%) reports **FAIL**, and that is
  the point of a backtest: the next gain needs load-test results or runtime data.

Reports: [`change-risk-CHG0030601.md`](use-cases/change-risk/reports/change-risk-CHG0030601.md) · page
[`change-risk-CHG0030601.html`](use-cases/change-risk/reports/change-risk-CHG0030601.html) ·
[`backtest-mock.md`](use-cases/change-risk/reports/backtest-mock.md).

![Use case 4: change risk assessment](docs/stakeholder/screenshots/19-change-risk-assessment.png)

### 5.5 Use case 5 — FinOps

**Why fifth.** Use cases 1–4 protect reliability; this one brings in the cost of running the same
services, still at zero risk: it reads the cost export and drafts recommendations, and the owning
team decides each one. It reuses:
- ServiceNow change requests, through the read-only connector, to explain a cost jump;
- the service catalogue, to allocate cost tagged with a service but not a team;
- the evidence, validation, audit and evaluation pattern.

It adds sources most organisations already have: the cloud provider's cost export (FOCUS, AWS CUR
2.0 or Azure cost details, detected from the header), utilisation metrics, the cloud configuration
change log, and the reservations and savings plans inventory. It also adds a shared team directory,
so a decision is accepted only from the team that owns the resource. It is the prototype's FinOps
screen, now working code.

```mermaid
flowchart LR
    A[Read-only sources<br/>cost export: FOCUS · AWS CUR · Azure<br/>utilisation · config change log<br/>savings register · commitments<br/>ServiceNow changes · catalogue] --> B[Allocate + amortised spend by team<br/>forecast from run-rate]
    A --> C[Anomalies in code<br/>z ≥ 3 vs 6-month baseline<br/>and ≥ $1,000 and ≥ 10%]
    A --> K[Daily alerts in code<br/>step change, 2 days running]
    K --> C
    A --> L[Commitments in code<br/>utilisation · expiry]
    L --> E
    C --> D[Likely cause in code<br/>config change that fits the category<br/>points → confidence]
    B --> E[Recommendations in code<br/>formula per estimate]
    D --> E
    E --> F[Realised savings<br/>measured from the bill]
    B --> G[Model: summary,<br/>explanations, notes]
    D --> G
    E --> G
    G --> H[Validation in code<br/>no invented figures<br/>no claimed actions]
    H --> I[Report + owning-team decisions<br/>checked against the team directory<br/>estimated and realised kept apart]
    I --> J[(Audit log)]
```

1. **Read.** The cost export in FOCUS, AWS CUR 2.0 or Azure cost-details format, normalised into
   one shape with billed and effective (amortised) cost kept apart; 30-day utilisation per resource;
   the cloud configuration change log; the savings register of past decisions; the reservations and
   savings plans inventory; ServiceNow change requests; the service catalogue; the team directory.
   Configuration notes and change titles are cleaned: secrets redacted, instruction-like text flagged.
   A row that cannot be read is skipped and reported.
2. **Allocate and forecast (code).** A cost line belongs to its `team` tag, else to the catalogue
   owner of its `service` tag, else it is **unallocated** and reported. Spend is amortised: an
   upfront reservation is spread over the usage it covers instead of landing as a spike in the
   month it was paid; the billed total is shown beside it, to reconcile with the invoice. The
   current month is partial, so its forecast is month to date × days in month ÷ days covered.
3. **Flag anomalies (code).** Per resource and line item, on usage only. A month is flagged when it
   is at least 3 standard deviations above the mean of the previous 6 months **and** the increase is
   at least $1,000 **and** at least 10%. The floors stop small, quiet series and steady growth from
   being flagged. Flagged months leave later baselines, so a cost that stays high is not absorbed
   into "normal".
   **Daily alerts (code).** From a daily export, a day at least 3 standard deviations above the
   previous 28 days, and at least $100 and 20% up, flagged 2 days running, raises an alert. This is
   for speed; the monthly rule above is for persistence and savings. An alert links to the monthly
   anomaly on the same series, or is reported as an early signal.
4. **Find the likely cause (code).** A configuration change in the window whose attribute fits the
   cost category (retention for storage, log level for logging). Points: fits the category +2,
   same resource or service +1, made under a change request +1. High from 4, medium 2–3, low 1;
   with nothing found, "not established".
5. **Recommend (code).** One per resource, first rule wins: review the configuration change behind
   an anomaly, delete an idle volume, schedule a non-production resource, rightsize, renew an
   underused commitment that ends within 60 days at a smaller size, or cover steady on-demand
   production compute with a 1-year savings plan. Each shows its formula. A recommendation rejected
   in the last 180 days is suppressed, with the team's reason.
6. **Measure realised savings (code).** For implemented recommendations: mean cost over the 3
   complete months before, minus the mean over the complete months since. Nobody types it in, and
   it waits for one complete month.
7. **Draft (model).** A summary, one explanation per anomaly and one note per open recommendation.
   The model never changes a figure, cause, confidence or status.
8. **Validate (code).** Rejects text about an unknown or closed item, with no valid evidence, with a
   figure not in the evidence, or claiming that something was changed.
9. **Decide (code, governance).**
   - Only the owning team decides, with a written reason: the person must be an active member of
     that team in the team directory, as `service-owner` or `engineering-lead`. A role typed on the
     command line must match the directory. A FinOps analyst proposes but cannot approve alone; a
     leaver cannot decide; an agent never can. The same check applies to recording an implementation.
   - Approval freezes the estimate, so the realised saving is compared with what the team agreed to.
   - Only an approved recommendation can be recorded as implemented. Nothing here changes a cloud
     resource.

**Result (synthetic cost export, mock provider):**
- **Spend (amortised):** $125,002 in October, 7% up on September. November's forecast is $134,013,
  a run-rate from 16 of 30 days. 8% ($10,332) is unallocated: five resources with no valid team tag,
  including a cache tagged `Team=loyalty`, which is no longer reported as a separate team. March was billed
  $72,000 more than its amortised spend: an all-upfront database reservation, now spread over its year.
- **AN-1, snapshot storage on `loyalty-ledger-db`:** $23,030 in October against a 6-month mean of
  $17,317 (+33%, z = 16.5), and still rising in November. The likely cause, at **high** confidence,
  is CFG-0101: backup retention went from 30 to 365 days under CHG0030560, an audit request.
- **AN-2, log analytics:** November's run-rate is $11,034 against $5,998 (+84%, z = 42.0). The likely
  cause, at **medium** confidence, is CFG-0103: a DEBUG log level set on `notification-worker` with no
  change request. The text in that entry that tries to give the AI instructions is flagged and
  ignored. Reported as not established: who approved the change, and whether `notification-worker`
  is the source, because the export has no breakdown below the logging resource.
- **Daily alerts:** the snapshot step started on 3 October and was alerted on 4 October; the log
  step started on 4 November and was alerted on 5 November. The monthly rule could only judge them
  when the month closed (or, for November, from the part-month run-rate). No other daily alerts.
- **Reservations:** `RI-membership-db` is 80% used and ends in 27 days, so a smaller renewal is
  proposed ($1,019 a month). `RI-order-service-db` is fully used.
- **Not flagged, on purpose:** 1.5% monthly growth on order nodes; an August bump on partner egress
  with z = 4.0 but only $586 (9.7%); a September SLA credit.
- **Recommendations:** 7 open, estimated at **$25,632** a month, including $6,527 from a savings plan
  on steady order-service compute. The sandbox schedule approved in
  July was estimated at $3,065 a month; **$2,680** a month was measured from the bill (May–July vs
  August–October). A rightsizing the Membership team rejected in September is suppressed until March.
- **Tagging agent:** 18 resources checked, 9 compliant, 8 proposals. 5 wait for the owning team
  (for example `loyalty-cache`: `team=Loyalty`, `env=prod`, and remove `Team` and `Environment`);
  3 have no team that can be established, so they wait for an owner and nobody can approve them.
  Approving the proposals would allocate $6,603 of October's $10,332 unallocated cost.
- **Evaluation:** anomaly precision and recall 100% over 133 series-months, both causes and confidence
  levels correct, both daily alerts raised 1 day after their step and none elsewhere, commitments
  flagged as labelled, realised saving within 0.7% of the label, 0 rejected drafts, 0 invented
  figures, 0 changes to cloud resources. The data and labels were written together, so this proves the
  pipeline, not the thresholds.

Reports: [`finops-report.md`](use-cases/finops/reports/finops-report.md) · page
[`finops-report.html`](use-cases/finops/reports/finops-report.html) ·
[`evaluation-mock.md`](use-cases/finops/reports/evaluation-mock.md).

![Use case 5: FinOps, cloud cost by team](docs/stakeholder/screenshots/20-finops-cost-by-team.png)

### 5.6 Use case 6 — Capacity planning

**Why sixth.** Use cases 1–5 explain what already happened; capacity planning is the first of four
Operate use cases that look ahead. It needs only metrics, the promotions calendar and capacity
figures, all read-only. Every number is computed in code, so the agent only explains.

```mermaid
flowchart LR
    A[Read-only sources<br/>13 weeks of weekly peaks<br/>promotions calendar<br/>capacity + first constraint] --> B[Forecast in code<br/>trend baseline × uplift<br/>scaled by region share]
    B --> C[Headroom and band<br/>short · tight · ok<br/>over-provisioned · unknown]
    C --> D[Proposals in code<br/>units for target headroom<br/>cost · apply-by date]
    D --> E[Model: summary, unknowns,<br/>proposal rationale only]
    E --> F[Validation in code<br/>no invented figures<br/>only proposals code made]
    F --> G[Platform lead approves<br/>their pipeline applies]
    G --> H[(Audit log)]
```

1. **Read.** Weekly peak requests per service, capacity and its first constraint (from load tests
   and the platform inventory), and the promotions calendar with the share of traffic per region.
2. **Forecast (code).** A linear trend fitted on weeks without a promotion gives the baseline in the
   event week. The uplift measured at the last promotion is scaled by region share: the last one
   was EU-only (55% of traffic), the next covers every region.
3. **Band (code).** Headroom at the forecast peak decides the band: short below 0, tight below 15%,
   over-provisioned above 60% with CPU p95 under 25%. A service with no metrics for the past event
   week is **unknown**, never ok.
4. **Size (code).** Scaling units for 25% headroom, capped at the maximum, with monthly cost and an
   apply-by date (event start minus lead time). Over-provisioned services get a rightsizing proposal.
5. **Explain (model) and validate (code).** The model writes a summary, adds unknowns and explains
   each proposal. Any figure not in the evidence, or a proposal the code did not make, is rejected.
6. **Approve (code, governance).** Only an active engineering lead of the Platform team, from the team
   directory, may decide. An agent never can. A new forecast gets a new plan ID and needs new decisions.

**Result (mock provider):** for the Dec 6–7 double-points weekend, `loyalty-ledger` is **short by
31%** (forecast 3,403 rps against 2,600 rps of DB write IOPS) and runs out first. `promotion-engine`
(12%) and `notification-worker` (10%) are tight. `inventory-service` is over-provisioned, and
`partner-gateway` is **unknown**, because its metrics have a gap in the week of the last promotion.
There are three scale-up proposals (+$2,490 a month) and one rightsizing (−$900). All 7 bands, the
first constraint and every proposal size match the labels.

Reports: [`capacity-plan-PROMO-1206.md`](use-cases/capacity-planning/reports/capacity-plan-PROMO-1206.md) ·
page [`capacity-plan-PROMO-1206.html`](use-cases/capacity-planning/reports/capacity-plan-PROMO-1206.html) ·
[`capacity-evaluation-mock.md`](use-cases/capacity-planning/reports/capacity-evaluation-mock.md).

![Use case 6: capacity plan](docs/stakeholder/screenshots/22-capacity-plan.png)

### 5.7 Use case 7 — Resilience & DR

**Why seventh.** Capacity planning asks whether a service survives the next peak. DR readiness asks
whether it recovers from losing a region. Both are Operate use cases that look ahead. It needs
recovery targets, drill records, DR plans and the platform inventory, all read-only. Every status
and drill setting is decided in code, so the agent only explains.

```mermaid
flowchart LR
    A[Read-only sources<br/>RTO and RPO targets<br/>drill records · DR plans<br/>inventory + retiring changes] --> B[Status in code<br/>untested · stale · missed RTO/RPO<br/>not established · meets]
    A --> C[Plan checks in code<br/>retired resource · failed in drill<br/>unknown resource]
    B --> D[Drill requests in code<br/>sandbox only · window from RTO<br/>retired steps corrected]
    C --> D
    D --> E[Model: summary, unknowns,<br/>drill rationale only]
    E --> F[Validation in code<br/>no invented figures<br/>no production drills]
    F --> G[Owning team approves<br/>Chaos engineering runs it]
    G --> H[(Audit log)]
```

1. **Read.** RTO and RPO targets and tier from the service catalogue, drill records with measured
   recovery time and data loss, DR plans with the infrastructure each step uses, and the platform
   inventory with the change that retired each resource.
2. **Status (code).** The most recent drill decides the status. A service that was never drilled is
   **untested**, and one whose last drill is over 365 days old is **stale**. A drill over its target
   is **missed RTO** or **missed RPO**. A drill that did not record a measurement is **not
   established**, never met.
3. **Check plans (code).** A step that uses retired infrastructure is broken, and the replacement is
   named from the inventory. A step that failed in the last drill, in a plan not updated since, is
   broken. A step that uses something the inventory does not list is unverified.
4. **Request drills (code).** At most 3 drills per review, ranked by tier, status and broken plan.
   Each runs in the sandbox for 2× the RTO, with a hard stop at 3×, and aborts on the plan's
   conditions or the kill switch. Steps that use retired infrastructure are corrected. A service
   with no plan is blocked.
5. **Explain (model) and validate (code).** The model writes a summary, adds unknowns and explains
   each drill. Validation rejects any figure not in the evidence, a drill the code did not propose,
   or text that asks for a drill in production.
6. **Approve (code, governance).** Only an active engineering lead or service owner of the owning
   team may decide. The team directory says who that is. An agent never can, and a drill outside
   the sandbox can never be approved. A new review gets a new review ID and needs new decisions.

**Result (mock provider):** on 2026-11-17, **5 of 12** tier-0 and tier-1 services were drilled in
the last year, and **3 of 5** met the recovery-time target. `membership-api` recovered in 22 min
and `payment-service` in 31 min, both against an RTO of 15 min. `loyalty-ledger` and
`partner-gateway` were never drilled, and five services are stale. `inventory-service` is not
established, because its drill skipped the data-loss check.

Two plans would fail in a real recovery. `DR-LED-01` step 4 restores from `backup-vault-eu1`,
which CHG-2091 retired in July. `DR-PAY-01` step 3 uses `dns-failover-legacy`, which was retired
by CHG-2140; that step also failed in the October drill. Drill requests go to `loyalty-ledger`,
`payment-service` and `membership-api`, each 30 min with a hard stop at 45 min.
`partner-gateway` is blocked because it has no DR plan. All 12 statuses, every plan finding and
the drill list match the labels.

Reports: [`dr-readiness-2026-11-17.md`](use-cases/resilience-dr/reports/dr-readiness-2026-11-17.md) ·
page [`dr-readiness-2026-11-17.html`](use-cases/resilience-dr/reports/dr-readiness-2026-11-17.html) ·
[`dr-evaluation-mock.md`](use-cases/resilience-dr/reports/dr-evaluation-mock.md).

![Use case 7: disaster recovery readiness](docs/stakeholder/screenshots/23-dr-readiness.png)

### 5.8 Use case 8 — API contracts

**Why eighth.** Change risk (use case 4) already adds points for a contract change by counting its
declared consumers. This one finds out who the consumers really are and what each of them will see.
It needs the schema registry, the proposed schema in each pull request, a week of traces, the CI
contract-test registry and the service catalogue, all read-only. Every classification, impact and
notice recipient is decided in code, so the agent only explains and words the notices.

```mermaid
flowchart LR
    A[Read-only sources<br/>schema registry · pull requests<br/>traces · CI contract tests<br/>service catalogue] --> B[Field rules in code<br/>rename · remove · retype<br/>renumber · required]
    A --> C[Consumers in code<br/>declared + seen in traces<br/>undeclared · catalogue drift]
    B --> D[Impact in code<br/>test fails · breaks silently<br/>breaks with error · unknown · safe]
    C --> D
    D --> E[Plan and notices in code<br/>expand · migrate · contract]
    E --> F[Model: summary, unknowns,<br/>notice text only]
    F --> G[Validation in code<br/>no invented figures<br/>no 'compatible' claims]
    G --> H[Producer team approves<br/>messaging module sends]
    H --> I[(Audit log)]
```

1. **Read.** The published contract from the schema registry or API specs, the proposed schema from
   the pull request, the fields each consumer read in the last 7 days of traces, consumer contract
   tests from CI with the fields they assert on, and owners and declared consumers from the catalogue.
2. **Classify (code).** Each field change is matched against 8 rules. Renaming, removing or
   renumbering a field that consumers read is a silent break, because old readers get a default value
   with no error. A type change is a break that raises an error. A new or tightened required request
   field breaks every caller. New optional fields are not breaking. A proposed schema based on an
   older version is an error.
3. **Find consumers and impact (code).** Consumers are the catalogue's declared ones plus the ones
   seen in traces. A consumer with no traces is **unknown**, never safe. One that is hit is **test
   fails** only if a CI contract test asserts on the affected field; otherwise it **breaks silently**
   or **breaks with an error**. Consumers missing from the catalogue, catalogue entries that
   disagree with CI, and consumers without an owner are reported.
4. **Plan and notices (code).** The migration plan publishes the new version alongside the old one,
   moves consumers most at risk first, and adds missing contract tests. It retires the old version
   no earlier than 30 days later, and only when traces show zero reads of it. Each affected consumer
   with an owner gets one notice.
5. **Explain (model) and validate (code).** The model writes a summary, adds unknowns and words each
   notice. Validation rejects any figure not in the evidence, a notice the code did not set up, and
   notice text that calls a breaking change compatible or says no action is needed.
6. **Approve (code, governance).** Only an active engineering lead or service owner of the producer
   team may decide. The team directory says who that is. An agent never can, and a notice whose text
   failed validation cannot be approved. A new check gets a new check ID and needs new decisions.

**Result (mock provider):** on 2026-11-17, **1 of 3** proposed contract changes is breaking.
`PointsAccrued` v3 in `loyalty-ledger` v3.8 (CHG0030601) renames `pts` (field 3) to `points`
(field 6), so old readers get 0 with no error. Of its 5 consumers, **3 are affected**.
`notification-worker` reads `pts` with no contract test, so it would break silently. The catalogue
says it has a test, but CI has none. `promotion-engine`'s test CT-001 asserts on `pts` and fails in
CI. `partner-gateway` sent no traces, so its usage is unknown. `data-warehouse` is safe but has no
owner in the catalogue, and `membership-api` reads the event without being declared. **24 of 58**
published contracts (41%) have a consumer contract test. Three notices go to Platform, Commerce and
Loyalty, each waiting for a Loyalty lead or service owner. All 5 impacts, every finding and the
notice list match the labels.

Reports: [`contract-check-2026-11-17.md`](use-cases/api-contracts/reports/contract-check-2026-11-17.md) ·
page [`contract-check-2026-11-17.html`](use-cases/api-contracts/reports/contract-check-2026-11-17.html) ·
[`contracts-evaluation-mock.md`](use-cases/api-contracts/reports/contracts-evaluation-mock.md).

![Use case 8: API contracts breaking-change check](docs/stakeholder/screenshots/24-api-contracts-check.png)

### 5.9 Use case 9 — Data pipelines

**Why ninth.** API contracts catches a producer breaking its consumers before release. This one
catches data that is already wrong or late, before the people who read the report act on it. It
needs the pipeline catalogue with lineage, today's run records with row-count history, and change
records, all read-only. Every status, cause and confidence is decided in code, so the agent only
explains and words the notices.

```mermaid
flowchart LR
    A[Read-only sources<br/>pipeline catalogue + lineage<br/>run records + row history<br/>change records] --> B[Checks in code<br/>freshness · volume<br/>completeness · nulls · schema]
    B --> C[Trace in code<br/>walk lineage upstream<br/>match changes · points]
    C --> D[Follow-up in code<br/>affected reports · reruns<br/>in lineage order · notices]
    D --> E[Model: summary, unknowns,<br/>notice text only]
    E --> F[Validation in code<br/>no invented figures<br/>no certainty · no 'data is fine']
    F --> G[Data platform approves notices<br/>owning team approves reruns]
    G --> H[(Audit log)]
```

1. **Read.** Each pipeline's owner, schedule, checks, upstream nodes, credential and the reports it
   feeds; today's runs with rows, partitions, null rates and columns; 28 days of row counts; and
   change records.
2. **Check (code).** Freshness against the schedule, row count against the history median,
   expected partitions, null-rate limits and schema. The status is failed, late, failing or healthy.
3. **Trace (code).** For each pipeline that is not healthy, the trace walks the lineage upstream. A
   candidate cause is a node whose run failed, a node touched by a change in the last 24 hours (the
   node, its credential or the source system), or both. Confidence is a sum of points, capped at
   0.95. Below 0.5 the cause is **not established**, and changes in the window that do not reach the
   lineage are listed as ruled out.
4. **Follow up (code).** Every report downstream is marked "data incomplete", "data late" or "data
   quality issue". When the cause is a failed upstream run, reruns are proposed in lineage order, the
   first with a precondition taken from the change. Each affected report gets one notice to its
   owners.
5. **Explain (model) and validate (code).** The model writes a summary, adds unknowns and words each
   notice. Validation rejects any figure not in the evidence, a likely cause stated as certain, a
   notice that tells owners the data is fine, and a notice the code did not set up.
6. **Approve (code, governance).** A Data platform lead or service owner decides notices, and the
   pipeline's owning team decides reruns. A rerun cannot be approved before the one it depends on.
   An agent never decides, and a new check needs new decisions.

**Result (mock provider):** on 2026-11-17 at 07:15, **3 of 37** pipelines are late or failed and
**5 of 412** checks fail. `points_liability_daily` is 38% below its 28-day median and region EU-2 is
missing. The likely cause is `ledger_extract_eu2`, which skipped its 02:10 run with "credentials
rejected" after CHG-2233 rotated `ledger-eu2-reader` at 23:40. EU-2 holds 37% of ledger rows, which
gives a confidence of 0.30 + 0.20 + 0.10 + 0.18 = **0.78 (medium-high)**. `member_profile_snapshot`
has 12% null countries against a 1% limit. It likely traces to CHG-2228, a membership-api release
that made country optional (0.5, medium). The late `campaign_attribution` has no established cause:
no change in the window touched its lineage, and CHG-2233 is ruled out because it uses a different
credential. Three reports are affected. Two reruns wait in order, and three notices go to Finance,
Loyalty and Marketing. All labelled statuses, failing checks, causes, reports and reruns match the
labels.

Reports: [`pipeline-check-2026-11-17.md`](use-cases/data-pipelines/reports/pipeline-check-2026-11-17.md) ·
page [`pipeline-check-2026-11-17.html`](use-cases/data-pipelines/reports/pipeline-check-2026-11-17.html) ·
[`pipelines-evaluation-mock.md`](use-cases/data-pipelines/reports/pipelines-evaluation-mock.md).

![Use case 9: data quality and freshness](docs/stakeholder/screenshots/25-data-pipelines-check.png)

### 5.10 Code structure and configuration

The code is one platform core plus one folder per use case. Details, and how to add a use case:
[`core/README.md`](core/README.md).

```text
config/product.toml          one file configures the whole product
ecc.py                       run `ecc` from a checkout, nothing installed
core/                        ecc-core: configuration, plugin contract, ecc CLI, Claude client,
                             evidence, secret redaction + injection flagging, audit log, shared sources,
                             page styling and a small SVG line chart
use-cases/
  incident-investigation/    ecc-incident      src/ · data/ · tests/ · reports/ · README.md · pyproject.toml
  knowledge-runbooks/        ecc-knowledge     (same layout)
  architecture-adlc/         ecc-architecture  (same layout)
  change-risk/               ecc-change        (same layout)
  finops/                    ecc-finops        (same layout)
  capacity-planning/         ecc-capacity      (same layout)
  resilience-dr/             ecc-dr            (same layout)
  api-contracts/             ecc-contracts     (same layout)
  data-pipelines/            ecc-pipelines     (same layout)
shared-data/                 data read by more than one use case (runbooks, service catalogue, team directory, ServiceNow fixtures)
scripts/                     synthetic data generator, README screenshots
```

- **Modular.** Core has no use-case logic. Each use case depends on core only, never on another use
  case (a test enforces this), and owns its prompts, schemas, thresholds, data, tests and reports.
  Each is a separate installable package, so a deployment installs only the use cases it runs.
- **Plugins.** A use case declares a `USE_CASE` contract: its command name, the data paths it
  needs, and its settings and gates with defaults. `ecc` loads the modules named in the
  configuration and adds their commands, as in `ecc incident replay` or `ecc architecture run`.
- **Configuration.** [`config/product.toml`](config/product.toml) sets which use cases are enabled,
  the model (provider, Claude model, effort, tokens, fallbacks), shared sources, and per use case its
  data paths, thresholds (for example the stale-runbook age or the NFR assessment margins) and pilot
  gates. Precedence: command-line flag > `ECC_*` environment variable > the file > the default in
  code. Validation is strict: an unknown key, a wrong type, a missing path or a module that is not
  installed is reported by `ecc config validate`, never silently replaced by a default. Approval
  and risk rules stay in code, because they are governance.

### 5.11 What is built, and what is not yet

| Area | Built | Not yet |
|------|-------|---------|
| Data sources | Read-only interfaces + fixture adapters for every source; read-only ServiceNow connector (REST Table API, or fixtures behind a dummy instance URL) | A run against a real ServiceNow instance; adapters for the deploy pipeline, Prometheus, log search, Jira, runbook wiki, team directory |
| Use case 1 | Evidence builder, 8 detectors, validation, replay, shadow mode, feedback and report | Traces, multi-service correlation, post-incident report drafting, webhook into the shadow inbox |
| Use case 2 | 7 checks, repeat clusters, overdue actions, recommendations, drafted edits with validation, per-team review queue, feedback, evaluation | Publishing approved edits back to the wiki (deliberately not built), reading the wiki's revision history |
| Use case 3 | Requirement document intake with quote and figure checks, option-by-NFR assessment, ranking, ADR conflicts, open questions, drafted ADR and stories with validation, NFR traceability, Mermaid container diagram, proposal pack as Markdown and an HTML page, approver feedback, evaluation | Reading Word or PDF directly (export to Markdown first), diagrams for options other than the preferred one, cost estimates (left to Licensing & TCO), writing approved ADRs and stories to the repository or Jira (deliberately not built) |
| Use case 4 | 11 risk factors with evidence, configurable weights and bands, similar past changes without look-ahead, drafted conditions with validation, two-person release gate tied to the assessment, Markdown and HTML report, backtest | Real Git host and CI adapters, load-test and runtime signals (the backtest's miss), a pipeline check that reads the gate |
| Use case 5 | Tagging agent over the whole inventory (inventory, AWS tagging API and Azure Resource Graph shapes) proposing fixes with scored confidence, owning-team approval, a tagging plan never run here; a customisable cost-by-team dashboard (views, basis, filters, shared-cost split, budgets, CSV, copy as configuration); cost export adapters for FOCUS, AWS CUR 2.0 and Azure cost details (format detected), billed and amortised cost kept apart, allocation by tag and catalogue, spend by team with run-rate forecast, z-score anomalies with floors, daily step-change alerts, likely cause with points-based confidence, reservations and savings plans (utilisation, expiry), 6 recommendation rules with formulas, savings register, decisions checked against the team directory, realised savings measured from the bill, drafted explanations and notes with validation, Markdown and HTML report with chart, evaluation | Reading the export from the cloud's storage bucket (files only today), a real metrics adapter, Azure billed cost (the amortised export has none; it needs the actual-cost export too), currencies other than USD, a breakdown below the resource (e.g. log volume per service), savings plan exchange and sharing across accounts |
| Use case 7 | Status from the latest measured drill with an explicit "not established", plan steps checked against the inventory (retired, unknown) and past drills (failed, not updated), ranked sandbox drill requests with windows from the RTO and retired steps corrected, drafted explanation with validation (no invented figures, no production drills), owning-team approval from the team directory, review ID binding decisions to one review, Markdown and HTML report, evaluation | A real DR tool and drill-record adapter, reading plans written as free text, handing approved drills to the Chaos engineering module, writing corrected steps back to the plan (deliberately not built), RTO estimates for services never drilled |
| Use case 6 | Trend and uplift forecast scaled by region share, headroom bands with an explicit unknown, scaling and rightsizing proposals with cost and apply-by date, drafted explanation with validation, platform-lead approval from the team directory, plan ID binding decisions to one forecast, Markdown and HTML report with chart, evaluation | A real metrics adapter, intraday peaks (the time each constraint is hit), partner traffic forecasts, a backtest on a past promotion, handing approved proposals to the platform pipeline |
| Use case 8 | 8 field rules for protobuf and OpenAPI (request and response sides), consumers from the catalogue and traces with undeclared consumers and catalogue drift reported, impact from fields read and the fields each contract test asserts on, silent and loud failures told apart, expand-migrate-contract plan, one notice per affected consumer with an owner, drafted notices with validation (no invented figures, no "compatible" claims), producer-team approval from the team directory, check ID binding decisions to one check, Markdown and HTML report with the schema diff, evaluation | Adapters for a real schema registry, API specs in Git, the trace store and the CI test registry; Avro and JSON Schema rules; enum value changes; a pipeline check that holds the release until the new version is published alongside the old; sending approved notices (the messaging module); tracking each consumer's migration |
| Use case 9 | Freshness, volume, completeness, null-rate and schema checks on every pipeline, status with an explicit order (failed, late, failing), upstream tracing through lineage with change records matched to nodes, credentials and source systems, points-based confidence with a minimum below which the cause is "not established", ruled-out changes listed, affected reports marked, reruns in lineage order with preconditions, one notice per affected report, drafted notices with validation (no invented figures, no certainty, no "data is fine"), Data platform approval of notices and owning-team approval of reruns in order, check ID binding decisions to one check, Markdown and HTML report with the lineage strip, evaluation | Adapters for a real orchestrator, warehouse and data catalogue; column-level lineage; distribution checks beyond null rates; a backtest on past pipeline incidents; marking the report in the BI tool and running approved reruns (the orchestrator) |
| Platform | Core package, plugin contract, one `ecc` CLI, product configuration with strict validation and environment overrides, a package per use case | Per-environment configuration files, secrets from a vault, a service deployment |
| Model | Mock (default) and one Claude Opus 5.5 client in core, used by every use case; request shape tested offline | A paid run with Claude. Commands are ready: `ecc incident replay --provider claude`, `ecc knowledge evaluate --provider claude`, `ecc architecture evaluate --provider claude`, `ecc change assess --provider claude`, `ecc finops analyse --provider claude`, `ecc capacity forecast --provider claude`, `ecc dr check --provider claude`, `ecc contracts check --provider claude`, `ecc pipelines check --provider claude` |
| Governance | Policy-set risk and approval (release gate, FinOps team decisions, platform-lead approval of scaling, owning-team approval of sandbox-only drills, producer-team approval of consumer notices, Data platform approval of report notices and ordered owning-team approval of reruns, all in code), append-only audit, secret redaction, injection flagging | Approval workflow and UI from the prototype; tamper-evident audit storage |
| Quality | 273 tests (40 core, 27 + 13 + 35 + 17 + 55 + 17 + 22 + 23 + 24 per use case), compile check, a test that use cases never import each other and that covers every package folder, the first four packages built and installed in a clean virtualenv | CI pipeline; wheel builds of `ecc-finops`, `ecc-capacity`, `ecc-dr`, `ecc-contracts` and `ecc-pipelines` (the local Python lacks the `wheel` package) |

### 5.12 Build, test and run

Python 3.11 or newer; nothing to install for the mock provider. Run from the repository root.

```bash
python -m pytest                                   # 273 tests across core and the nine use cases, no network
python ecc.py use-cases                            # what is enabled
python ecc.py config validate                      # check config/product.toml and every data path

# Use case 1: incident investigation
python ecc.py incident replay                      # past incidents vs known causes
python ecc.py incident investigate use-cases/incident-investigation/data/synthetic/live/INC-1042.json
python ecc.py incident shadow run                  # new incidents -> review queue
python ecc.py incident shadow feedback INC-1042 --useful yes --confirmed-cause config_change --minutes 31 --by sam.sre
python ecc.py incident shadow report
python ecc.py incident servicenow pull             # ServiceNow history: alert-time files, labels, analysis
python ecc.py incident servicenow replay           # pull, then replay and score (dummy instance by default)

# Use case 2: knowledge & runbooks
python ecc.py knowledge evaluate                   # run checks + drafts, score against labels
python ecc.py knowledge feedback EDIT-RB-017-3-replace --accept yes --by ria.owner
python ecc.py knowledge report

# Use case 3: architecture & ADLC
python ecc.py architecture evaluate                # assess options, draft ADR + stories, score against labels
python ecc.py architecture run --requirement-doc use-cases/architecture-adlc/data/synthetic/requirement-document.md
#   -> runs/architecture/proposal/REQ-LOY-001.html: open in a browser
python scripts/screenshots.py                      # regenerate the README screenshots (needs Edge or Chrome)
python ecc.py architecture feedback ADR-007 --accept yes --by arb.chair
python ecc.py architecture report

# Use case 4: change risk
python ecc.py change assess                        # score upcoming changes -> runs/change/reports/*.html
python ecc.py change approve CHG0030601 --by lee.lead --role release-manager
python ecc.py change approve CHG0030601 --by priya.sre --role sre-lead     # high risk: second approver
python ecc.py change status
python ecc.py change backtest                      # past changes scored as of their start vs what followed

# Use case 5: FinOps
python ecc.py finops analyse                       # spend by team, anomalies, savings -> runs/finops/report.html
python ecc.py finops decide REC-RS-promotion-engine-nodes --by lee.lead --note "CPU is low outside the peak"   # Loyalty lead, from the team directory
python ecc.py finops implemented REC-RS-promotion-engine-nodes --by lee.lead --on 2026-11-12
python ecc.py finops status
python ecc.py finops evaluate                      # anomalies, causes and savings vs labels
python ecc.py finops tags check                    # tagging agent: every resource, proposed fixes (never applied)
python ecc.py finops tags decide TAG-loyalty-cache --by dana.owner --note "Our cache"
python ecc.py finops tags plan                     # approved changes as AWS/Azure commands, for the team to run
python ecc.py finops dashboard                     # cost by team, customisable -> runs/finops/dashboard.html

# Use case 6: capacity planning
python ecc.py capacity forecast                    # next promotion's peak, headroom, proposals -> runs/capacity/report.html
python ecc.py capacity decide PROP-loyalty-ledger --by noor.lead --note "Replicas by Dec 4"   # Platform engineering lead
python ecc.py capacity status
python ecc.py capacity evaluate

# Use case 7: resilience & DR
python ecc.py dr check                             # readiness, broken plan steps, drill requests -> runs/dr/report.html
python ecc.py dr decide DRILL-loyalty-ledger --by lee.lead --note "Thursday 07:00 UTC"   # Loyalty lead or service owner
python ecc.py dr status
python ecc.py dr evaluate

# Use case 8: API contracts
python ecc.py contracts check                      # breaking changes, consumer impacts, plan, notices -> runs/contracts/report.html
python ecc.py contracts decide NOTICE-PointsAccrued-notification-worker --by lee.lead --note "Send Monday"   # producer team (Loyalty)
python ecc.py contracts status
python ecc.py contracts evaluate

# Use case 9: data pipelines
python ecc.py pipelines check                      # checks, traced causes, reports, reruns, notices -> runs/pipelines/report.html
python ecc.py pipelines decide RERUN-ledger_extract_eu2 --by maya.lead --note "Secret updated 07:20"   # owning team (Data platform)
python ecc.py pipelines decide NOTICE-finance_points_liability --by maya.lead   # Data platform lead or service owner
python ecc.py pipelines status
python ecc.py pipelines evaluate

# Install as packages (optional): then `ecc ...` replaces `python ecc.py ...`
pip install -e core -e use-cases/incident-investigation -e use-cases/knowledge-runbooks -e use-cases/architecture-adlc -e use-cases/change-risk -e use-cases/finops \
            -e use-cases/capacity-planning -e use-cases/resilience-dr -e use-cases/api-contracts \
            -e use-cases/data-pipelines

# With Claude (costs money; needs ANTHROPIC_API_KEY or an `ant auth login` profile)
pip install -e "core[claude]"
python ecc.py incident replay --provider claude    # or set provider = "claude" in config/product.toml, or ECC_PROVIDER=claude
python ecc.py knowledge evaluate --provider claude
python ecc.py architecture evaluate --provider claude
python ecc.py change assess --provider claude
python ecc.py finops analyse --provider claude
python ecc.py capacity forecast --provider claude
python ecc.py dr check --provider claude
python ecc.py contracts check --provider claude
python ecc.py pipelines check --provider claude
```

---

## 6. Decisions and trade-offs made during development

### 6.1 Shared by every use case

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Agent shape | Code-controlled workflow with **one** model call and no tools | Autonomous agent loop that queries tools itself | Easier to test, audit and cost-control; the model cannot be talked into calling anything. A tool loop can come later, when evidence needs grow |
| Split of work | Code decides *whether* something is wrong; the model explains and drafts | Model does detection and wording | Detection becomes deterministic, testable and free; the model adds value where wording and judgement matter |
| Numbers | Computed in code; the model only cites them | Let the model read raw data | No arithmetic errors or invented figures |
| Citations | Every evidence ID checked in code; invalid claims removed and **counted** | Trust the model's citations | "Unsupported claims" and "rejected edits" become measured metrics |
| Default provider | Deterministic mock; Claude is opt-in | Claude by default | Free, reproducible tests and demos. Real model quality is measured deliberately |
| Model | Claude Opus 5.5 at effort `high`, structured JSON output, server-side refusal fallback | A cheaper model such as Claude Sonnet 5.5 | Low volume, high stakes. Replay and evaluation make it cheap to compare a cheaper model later on the same data |
| One model client | `ClaudeClient.complete_json` in core, used by every use case; each passes its own prompt and schema | A client per use case | One place for model settings, error handling and refusal handling |
| Untrusted text | Redact secrets, flag injection, wrap evidence as data, give the model no tools | Rely on the system prompt alone | Defence in depth: even a successful injection has nothing to act on |
| Approval | Set by policy tables in code | Let the model rate risk | The model cannot lower risk or skip approval; unknown action types default to the highest risk |
| Labels | Separate files that the pipelines never read | Labels next to the input data | Prevents the answer leaking into the result; a test enforces it for use case 1 |
| Dependencies | Standard library only (Python 3.11+, for `tomllib`); `anthropic` optional | Frameworks (LangChain, pandas, a database) | Runs anywhere; fewer supply-chain and approval hurdles for a pilot |
| Data access | JSON fixtures behind read-only interfaces | Connect real tools straight away | Proves the pipeline first; real adapters slot in behind the same interface |
| Audit | Append-only JSON Lines with correlation IDs | Database or WORM storage | Simple and inspectable for a pilot; production moves it to tamper-evident storage |
| Packaging | A core package plus one package per use case, loaded as plugins named in the configuration; one CLI | One package for everything; a separate service per use case | Each use case can be owned, tested, versioned and deployed on its own, while shared code stays in one place. Services can come once there is real load |
| Configuration | One TOML file for the product, strictly validated; each use case declares its settings and defaults | Settings spread across code constants, JSON files and flags | One place to see and change how the product behaves; a typo is an error, not a silent default |
| What is configurable | Data paths, model, thresholds, pilot gates, which use cases are on | Also approval and risk rules | Approval rules are governance: they change through code review, not a config edit |

### 6.2 Use case 1 — Incident investigation

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Where reasoning starts | 8 rule-based detectors, then the model re-ranks and explains | Model-only investigation | Works with no model, gives the model a structured start, and gives evaluation a baseline to beat |
| ServiceNow access | Code reads ServiceNow through a read-only connector; the model gets no tools | Give the model the ServiceNow MCP server's tools | Keeps "nothing can act, everything is cited": records are gathered and checked by code, then cited by the model |
| What the investigator sees from a ticket | Fields known when it was opened, and changes before opening | The whole ticket | Close notes and the fix are the answer; showing them would make replay score 100% and prove nothing |
| Labels from resolution notes | A cause only with a verbatim quote; otherwise unlabelled and not scored | Infer a cause from vague notes | A guessed label makes accuracy meaningless; vague notes are reported as a data-quality finding instead |
| Dummy instance | `transport = "fixture"` behind a dummy URL; the HTTP path is tested against a local Table API stub | Mock the HTTP client only | The same code path runs end to end without credentials; switching to a real instance is a config change |
| Rollout order | Replay → shadow → (later) live assist | Shadow mode from day one | Replay has known answers and zero risk; shadow measures real usefulness without interfering with on-call |
| "Not established" | Below 0.5 confidence the answer is "cause not established", and that can be scored as correct | Always name a cause | A confident wrong lead costs more on-call time than an honest "unknown" |
| Confidence cap | 0.95 | Allow 1.0 | No investigation from partial evidence should look certain |
| Ruled-down alternatives | Kept and shown with contradicting evidence | Show only supported causes | Shows engineers what was checked, as in "traffic was flat (E4)" |
| Shadow output | Review queue for the SRE lead; on-call not paged, ticket not changed | Post into the incident channel | Zero interference during the pilot. The cost is no real-time help until after go/no-go |

### 6.3 Use case 2 — Knowledge & runbooks

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| What the model does | Drafts wording for 2 finding kinds only: broken reference and practice drift | Ask the model to audit every runbook | Detection stays deterministic and cheap; the model is used where wording matters |
| Recommendations | Fixed rules in code (validate, assign owner, create runbook, escalate) | Model-written recommendations | Predictable, testable, and approval needs are fixed per action |
| Quote check | An edit must quote the current step **exactly** | Accept paraphrased edits | Stops edits to text that doesn't exist and makes every edit a reviewable diff |
| Removed settings | Rejected if the new text still mentions a removed setting | Trust the draft | Catches the most common bad fix automatically |
| Publishing | Never: drafts go to a per-team review queue | Auto-publish low-risk edits | Runbooks are used under pressure; a person must own every change. No publish path exists |
| Retired owners | Work routes to the team that took over the services | Route to the retired team's name | Nobody reads a retired team's queue |
| Thresholds | Stale after 180 days; repeat if the same cause recurs within 90 days of the previous one | A fixed 90-day window from today | Linking consecutive incidents catches a pattern across Aug–Nov that a fixed window would split |
| Evaluation date | Fixed `as_of` date stored in the data | Today's date | Results are reproducible; in production `as_of` is the run date |

### 6.4 Use case 3 — Architecture & ADLC

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Who designs the options | The architecture team's reference patterns, scored in code | Ask the model to invent architectures | Options stay within what the organisation can build and support; scoring is repeatable and explainable |
| How options are compared | One fixed rule per NFR category, every cell cited as evidence | Model judges fit | The comparison table is identical on every run and each cell shows its figures |
| Rejection | Failing any must-have NFR rejects an option, with the condition under which it would become viable | Weighted total score | A weighted score can hide a residency failure behind good latency; a rejection with a condition is easier to discuss |
| Missing targets | "Unknown", shown as a gap and turned into an open question | Assume a typical target | A guessed cost ceiling looks like a requirement; an open question gets it decided |
| Model disagrees with the ranking | Kept and flagged for the review board; a rejected option is never accepted | Reject any disagreement | The ranking is a rule set, not the final word, but a must-have failure is not negotiable in a draft |
| Invented figures | Any number in drafted text must appear in the evidence | Trust the drafted numbers | ADRs and acceptance criteria are where invented numbers do lasting harm; the count becomes a measured metric |
| Acceptance criteria | Must state each covered NFR's numeric target | Free-form criteria | Makes stories testable against the NFR and traceability checkable in code |
| Approvals | ADR by the architecture review board, each story by the product owner | One approval for the whole pack | Matches who owns each decision today |
| Output | Proposal pack in Markdown; no write to the ADR repository or Jira | Open a pull request on the ADR repository | Zero risk during the pilot; a pull request is the natural next step once drafts are trusted |
| Cost | Relative cost from the pattern library only | Estimate cloud cost here | Cost estimates belong to Licensing & TCO with open formulas; until a ceiling is agreed, cost is an open question |
| Requirement documents | Model extracts with a word-for-word quote per item; code checks every quote and parses every target from it | Trust the model's extraction, or require the structured form only | Teams write documents, not JSON; the quote check makes each extracted item traceable to a line of the document, and targets cannot be invented |
| Missing targets in a document | Kept empty and marked "not agreed" | Let the model infer a typical value | The same rule as for structured input: guesses become open questions instead |
| Extracted requirement | Marked "needs requester confirmation" in the proposal pack | Treat it as confirmed | The requester owns the requirement; a misread NFR would skew the whole assessment |
| Who draws the diagram | Code, from the pattern library's components and connections | Ask the model to draw it | A drawn component that doesn't exist is worse than no diagram; code can only draw what the architecture team defined |
| Diagram format | Mermaid text in the proposal pack and a `.mmd` file | PNG/SVG image, or C4-PlantUML | Renders in GitHub, GitLab, Azure DevOps, VS Code and Confluence; diffs in review; no image toolchain in the package |
| What the diagram shows | Each component labelled with the NFRs traced to it; one cell drawn for all regions | One diagram per region | Ties the picture to the traceability matrix, and stays readable as regions are added |
| Proposal page | Static HTML written by every run from `results.json`, in the prototype's visual style | A web app with a server | Opens anywhere with no install, and shows exactly what the run produced; the approval UI comes later with the shared approval workflow |
| Mermaid renderer | Loaded from a pinned CDN version; without network the diagram source is shown | Bundle the renderer into the page | Keeps each page small; the source stays readable offline |
| README screenshot | Taken from a real run by a script, with headless Edge or Chrome | Hand-made image or a prototype mockup | The picture can't drift from what the code does; anyone can regenerate it |

### 6.5 Use case 4 — Change risk

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Who scores | Rules in code; weights in the configuration; the model only explains and drafts conditions | A model-estimated risk | The score must be explainable, repeatable and arguable factor by factor; it gates a release |
| Combining factors | Sum of weights, capped at 10, with three bands | A trained model | No labelled history to train on yet; a weighted sum can be read, tuned and backtested |
| Similar past changes | Shared capacity setting, table or contract, followed by an incident within 48 h, known at assessment time | Text similarity of change titles | Matches the mechanism that caused the incident, and cannot leak the future into a backtest |
| What counts as "caused" | An incident on the same service within the window, or a change closed unsuccessful | Read incident notes for a causal statement | Works without notes; its weakness (a fix change gets flagged) shows up as a measured false alarm |
| Who may approve | Two-person rule for high, never the requester or an agent, release roles only, in code | Configurable approval policy | Approval rules are governance; they change through code review, not a config edit |
| Approvals and edits | Tied to an assessment ID; any edit to the change or the rules resets them | Approvals per change number | An approval must refer to the change as it was reviewed |
| Release conditions | Must answer a fired factor; the canary condition only for medium and high | Free-form advice | Every condition traces to a risk and to evidence; no generic checklists |
| Past runbook state | Unknown when the only validation date is later than the change | Use today's validation date | Using a later date would leak the future into the backtest |
| Gate output | Records the decision and re-renders the report; does not touch the pipeline | Block deploys directly | Zero risk during the pilot; a pipeline check reading the gate state is the next step |

### 6.6 Use case 5 — FinOps

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Who flags anomalies | A z-score against a trailing 6-month baseline, plus a dollar and a percent floor, in code | A model or a forecasting library | Explainable in one line, free, and testable; the floors handle the two classic false alarms (flat series, steady growth) |
| Baseline after an anomaly | Flagged months leave later baselines | Rolling baseline over everything | Otherwise a cost that stays high becomes "normal" after a few months and is never questioned |
| Credits | Excluded from the usage baseline; included in reported spend | Net everything | A one-off credit would widen the deviation and hide a real jump the month after |
| Likely cause | A configuration change that fits the cost category, scored with visible points | Ask the model for the cause | The cause and its confidence must be checkable; the model explains, it does not pick |
| Partial month | Run-rate forecast, marked provisional, and never the basis of an estimate when a complete month exists | Wait for month end | Catching a doubling log bill two weeks early is the point of FinOps; "provisional" keeps it honest |
| Estimated vs realised | Estimates from shown formulas, frozen at approval; realised measured from the bill after a complete month; never added together | One "savings" column updated by hand | Finance can trace every estimate, and nobody can claim a saving the bill doesn't show |
| Realised method | Mean of 3 months before vs months after, on the same resource | Compare with the estimate's own formula | Measures what the bill did; it is gross of other changes, and the report says so |
| Who decides | The owning team (`service-owner`, `engineering-lead`), with a written reason; not FinOps alone, never an agent | FinOps approves | The team that owns the resource carries the risk of changing it |
| Checking the decider's team | An active member of the owning team in a shared team directory, role from the directory; a typed role must match it | Trust the `--role` flag | A flag is a claim, not a check; the directory is the same HR-fed source later use cases (access review, joiners and leavers) need |
| Cost basis | Effective (amortised) cost for spend, anomalies and savings; billed cost shown beside it | Billed cost | An upfront reservation would look like a spike and the usage it covers would look free; billed is still there to reconcile with the invoice |
| Export formats | One adapter per format (FOCUS, AWS CUR 2.0, Azure cost details) into one line shape, detected from the header | Require FOCUS | Most organisations have CUR or Azure exports today; nothing after the adapter knows which cloud the bill came from |
| Daily alerts | A rolling 28-day baseline, $100 and 20% floors, 2 days running; flagged days stay in the baseline | Use the monthly rule on daily data | Daily is for speed: the alert ends once the new level is absorbed, and the monthly rule carries persistence and savings. The 20% floor sits above the month-length effect (a 28-day month is 11% more a day) |
| Tagging | The agent proposes tags with scored evidence; the team the resource would belong to approves; approved changes become a plan of AWS/Azure commands that the team runs | The agent applies tags it is confident about | Tags decide who pays; a wrong tag moves cost silently. Proposing keeps the zero-cloud-changes guarantee, and the plan saves the team the typing |
| A team tag naming no known team | Not trusted: the cost is unallocated, with the reason, and the agent proposes the fix | Report it as its own team | `Team=loyalty` would otherwise show a phantom team, and its cost would sit outside Loyalty's budget |
| Dashboard customisation | In the browser, per viewer, with a "copy as configuration" for the defaults; every figure still a sum of export lines | Editable numbers | Finance can try a shared-cost split or a budget without changing anyone else's view or any recorded figure |
| Commitment recommendations | Renew smaller when under 90% used and ending within 60 days; propose a savings plan only for steady, production, all-on-demand compute | Recommend commitments wherever there is on-demand spend | A commitment spends money for a year; only the steady part is safe to commit, and the purchase goes through the team's and finance's own approval |
| Rejected recommendations | Suppressed for 180 days with the team's reason | Propose again every month | Repeating a rejected idea teaches teams to ignore the report |
| Unallocated spend | Reported as its own row and KPI, with the resources named | Spread across teams by share | Spreading hides the tagging gap that causes it |
| Output | Report and decisions only; no write to the cloud or a ticketing system | Open tickets or apply schedules automatically | Zero risk during the pilot; ticket creation is the natural next step |
| Chart | Stacked monthly columns by team, fixed colour per team, forecast faded and outlined, table view under it | A line per team | The question is "how much, and who": totals and composition per month; the table carries exact values |

### 6.7 Use case 6 — Capacity planning

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Forecast method | Linear trend on weeks without a promotion × uplift from the last promotion, scaled by region share | A seasonal model or the model's own estimate | Readable, repeatable and arguable line by line; 13 weekly points are too few for anything heavier |
| Regions with no promotion history | Assume the same uplift per share of traffic, and say so in the unknowns | Leave them out | The forecast needs a number, and the assumption is stated where the reader sees it |
| Missing data | A service with no metrics for the past event week is "unknown", with its baseline stated | Use the baseline as the forecast | A baseline-only number would look safe for the one week that matters |
| Who may approve | An active engineering lead of the Platform team, from the team directory, in code | Any service owner | The platform team runs the scaling pipeline; approval rules are governance |
| Approvals and new forecasts | Tied to a plan ID computed from the forecast | Per proposal ID | An approval must refer to the numbers that were reviewed |

### 6.8 Use case 7 — Resilience & DR

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Source of "compliant" | Only a measured drill; a plan never run is untested, a missing measurement is not established | Treat a reviewed plan as compliant | A plan on paper is exactly the gap this use case exists to close |
| Which drill counts | The most recent one | The best result in the window | A newer drill reflects the system as it is; an older pass hides a regression |
| Retired infrastructure in a plan | Corrected in code in the drill request, from the inventory's replacement; the plan itself is left to its owner | Let the model rewrite the step | The replacement is a fact in the inventory, and the plan owner, not the agent, edits the plan |
| Where drills run | Sandbox only, enforced when drafting and again when approving | A per-drill environment choice | A recovery test that can take production down is an incident, not a test; governance lives in code |
| Who may approve | An active engineering lead or service owner of the owning team | SRE alone, or the Platform team | The drill uses the owning team's sandbox and on-call time; SRE runs it through Chaos engineering |
| How many drills | At most 3 per review, most critical first (tier, then status) | Every service that is due | Teams can run a few drills a month; a long list is ignored |

### 6.9 Use case 8 — API contracts

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Breaking or not | 8 field rules in code, per format and per request or response side | The schema registry's compatibility mode, or the model reading the diff | A compatibility mode says a change is incompatible, not who it breaks or how; rules can be reviewed line by line |
| Who is a consumer | Declared in the catalogue plus seen in 7 days of traces, with the differences reported | The catalogue only, as change risk counts them | The catalogue missed `membership-api` and traces missed `partner-gateway`; each covers the other's gap, and the gap left is stated as unknown |
| When a contract test counts | Only if it asserts on the affected field | Any test between that consumer and contract | A test that never looks at `pts` passes while the consumer reads 0 |
| Silent and loud failures | Kept apart, and silent breaks go first in the plan | One "breaking" bucket | A loud failure pages someone; a wrong points total can run for weeks |
| A protobuf rename that keeps its field number | Still breaking | Not breaking, because the binary wire form is unchanged | JSON readers and code generated from the new schema still lose the old name |
| Retiring the old version | Expand, migrate, contract; at least 30 days, and only with zero reads in traces | A fixed cut-over date | The retirement rests on evidence that nobody still reads the old version |
| Who may approve a notice | An active engineering lead or service owner of the producer team | Each consumer team, or the Platform team | The producer owns the change and what it asks of others; consumers own their migration |
| What the model may write | The summary, unknowns and notice text; code sets recipients and actions, and rejects "compatible" or "no action needed" in a notice | Let the model pick recipients | A notice that talks a consumer out of acting is the failure this use case exists to prevent |

### 6.10 Use case 9 — Data pipelines

| Decision | Chosen | Alternative considered | Why |
|----------|--------|------------------------|-----|
| Volume baseline | Median of 28 daily row counts, ±20% | Mean and standard deviation, or yesterday's count | The median ignores one bad day in the history; ±20% can be read and argued about |
| How a cause is found | Walk the lineage upstream and match change records to nodes, credentials and source systems | Let the model read logs and guess | A cause has to be on the data's path; a change elsewhere at the same time is listed as ruled out, not blamed |
| Confidence | A sum of named points, capped at 0.95; below 0.5 the cause is "not established" | A model-reported score | Anyone can recompute 0.30 + 0.20 + 0.10 + 0.18 = 0.78, and nothing is ever shown as certain |
| Size match | The candidate's share of the source (EU-2 = 37%) within 5 points of the drop (38%) | Ignore the size of the drop | A drop that matches the missing piece is strong evidence that costs nothing to check |
| Reruns | Proposed only for a failed upstream run with an established cause, in lineage order, the first with a precondition from the change | Rerun everything that failed | Rerunning before the credential is fixed fails again; rerunning the report before its extract repeats the bad numbers |
| Who approves | Data platform for notices; the pipeline's owning team for reruns, in order | One approver for both | The data platform answers for the data a report reads; the owning team answers for its own pipeline |
| What the model may write | The summary, unknowns and notice text; validation rejects certainty and "data is fine" | Let the model set the cause | A notice that sounds certain, or reassures report owners, is how wrong numbers reach a decision |

### 6.11 Decisions made while building

| Situation | Decision | Why |
|-----------|----------|-----|
| Windows console could not print "≥" and "✅" (cp1252) | CLI switches stdout and stderr to UTF-8 | Same output on Windows, macOS and Linux |
| Runbook IDs in the prototype and the code disagreed (RB-052) | Renumbered the certificate runbook to RB-055, so RB-052 is "Ledger replay", as in the prototype screens | One consistent story across the prototype, deck and code |
| Data files needed an author and generator note, but JSON has no comments | A `_meta` block in each data file; readers ignore it | Every file is attributed without breaking the schema |
| `setuptools>=68` failed on the local Python (65.5) | Build requirement lowered to `setuptools>=61`, the first version with `pyproject.toml` support | The wheel builds on older toolchains too |
| No linter installed locally | Compile check and a standard-library static import check, rather than installing tools into the user's environment | Keeps the build dependency-free; add `ruff` in CI later |
| An installed wheel doesn't include the sample data | Data paths come from `config/product.toml`, resolved against the repository root | Running from the repository works out of the box; production points the configuration at real sources |
| The first diagram layout (left to right) was too wide to read once scaled into the page | Top-to-bottom layout, a shorter cell title so arrows don't cross it | Found by looking at the rendered screenshot, not the Mermaid text |
| All three use cases lived in one package named after the first (`incident-investigator`) | Split into `core/` and one folder and package per use case, with the product configuration in one file | Each use case can now be maintained, tested and installed on its own |
| Use case 2 imported the runbook loader from use case 1, and the Claude provider had one method per use case | The loader moved to core; core keeps one generic `complete_json`, and each use case owns its prompt, schema and small adapter | Removes every dependency between use cases; a new use case needs no change in core |
| Thresholds were module constants and gates were a separate JSON file | Both moved to `config/product.toml`, passed into the code as small typed values (`Limits`, `Thresholds`, `Rules`) | Configurable without global state; defaults stay documented in code and tested to match the file |
| `tomllib` needs Python 3.11 | Minimum raised from 3.10 to 3.11 | A configuration file people can comment is worth it; 3.10 reaches end of life in 2026 |
| A secret redacted during the ServiceNow pull was counted again by the investigator (`password=[REDACTED]` matched the pattern) | Redaction made idempotent; the pull records its own redactions in the audit log | Each redaction is counted once, where it happened. Found by a test |
| Use case 4 needed the invented-figures check and the page styling that lived in use case 3 | Both moved to core (`figures.py`, `page.py`); use case 3 imports them from there | Use cases never import each other; shared code belongs in core |
| A test drafted "Canary 10%" and it passed the figures check, because "10" appears in the evidence as "10:00" | Kept; documented that the check is per number, not per meaning | It catches invented numbers, not misused ones. Meaning-level checks would need the model or a grammar; a known limit |
| The change-risk backtest reports FAIL (3 of 4) | Left as is, with the miss explained in the report | Tuning the synthetic data or the gate until it passes would make the backtest meaningless |
| Mock results looked perfect (8/8, 9/9, 44/44) | Stated plainly in the README and in every generated report | The synthetic data was written alongside the rules; perfect scores prove the plumbing, not accuracy |
| The FinOps likely cause needed change requests, and the shared ServiceNow fixture had none for cost | Added two change records on new configuration items (`loyalty-ledger-db`, `platform-sandbox-cluster`), then ran every use case's tests | The other use cases read changes by their own change sets or an incident's configuration item, so nothing else moved |
| Validation rejected the FinOps mock's rightsizing note: it quoted the 25% CPU threshold, which no evidence record stated | Each recommendation now cites the rule it applied as evidence | The check was right: a threshold the reader can't trace is an unsupported figure. Found on the first run |
| A z-score alone flagged a $586 (9.7%) bump in data transfer (z = 4.0) | Two floors: at least $1,000 and at least 10% | A flat series has a tiny deviation, so small noise looks extreme; finance doesn't act on a few hundred dollars |
| ServiceNow time parsing, the model's evidence block and the data-file reader were copied in three use cases each | Moved to core (`sn_time`, `render_evidence`, `read_data`); FinOps' 380-line analysis module split into rules, spend, anomalies, causes and evidence | Same outputs, byte for byte, checked against the previous commit; each module now has one job |
| The FinOps evaluation stated that three planted series were "not flagged, on purpose", as text in the code | The series moved into `labels.json` and the evaluation now checks them; a test shows the check fails when the floors are removed | A claim in a report should be measured, not written in |
| The chart palette validator needs Node.js, which isn't installed | Used the reference palette's first four slots, documented as passing in light and dark, with grey for unallocated | Teams keep fixed colours; the table view under the chart carries every number for anyone who can't tell them apart |
| Capacity validation rejected a code-written unknown: "baseline alone would be 789 rps" was in no evidence record | The baseline got its own evidence record; code-written unknowns are kept apart from the model's, which can only add to them | The check was right. Found on the first run, like the FinOps threshold case |
| Capacity needed a line chart with a limit line, which the other Operate modules will need too | One small inline-SVG chart in core (`charts.py`) | Use cases never import each other; shared code belongs in core |
| The first render clipped the y-axis labels ("000 rps") and the "forecast" label | Compact ticks (1k), labels near the right edge anchored to the left, the limit label moved left | Found by looking at the rendered pages, not the SVG text |
| Mock results for use case 6 are perfect | Stated in every evaluation report | The synthetic data and labels were written together; the scores prove the plumbing, not accuracy |
| DR validation rejected the mock's summary: "7 of 12 services have no drill" stated a total no evidence record held | The code-written readiness record now states the untested-or-stale total | The check was right, as in the FinOps and capacity cases. Found on the first run |
| A test found decisions shown as "rejectd by sam.owner" (the past tense was built as decision + "d") | DR uses an explicit approved/rejected map | Found by a test. Capacity planning has the same wording bug and still needs the same fix |
| The DR scenario needed 12 tier-0 and tier-1 services; the shared catalogue has 6 | Recovery targets live in DR's own data, as an extract of the catalogue | Changing the shared catalogue would touch the change-risk and FinOps data for no gain |
| The prototype screen showed `membership-api` as a declared consumer of `PointsAccrued`; the shared catalogue lists `data-warehouse` instead | Kept the catalogue's four declared consumers and made `membership-api` a consumer found only in traces | Change risk's "4 consumers" still holds, and the undeclared consumer shows what traces add |
| Use case 8 needed declared consumers for two more contracts | Added `MemberProfile` and `OrderPlaced` to the shared catalogue | Unlike DR's case the data belongs in the catalogue; change risk looks contracts up by name, and its results and tests did not change |
| The first run crashed in the mock: its notice templates were a dict, so every branch was built and one joined an empty field list | Only the branch that applies is built | Found on the first run |
| Use case 9 needed a Data platform approver, and the shared team directory had none | Added a Data platform engineering lead and engineer to the shared directory | No other use case counts people, and the knowledge use case already names the team |
| The finance notice first quoted a confidence of 0.6, not 0.78: two failing pipelines share one cause, and the mock kept the last one | The notice keeps the most confident trace for each cause | Found by reading the first report, then pinned by a test |
| A test expected 0.48 to be a lead cause once the change record fell outside the window | The code was right: 0.48 is below 0.5, so the cause is "not established"; the test was fixed | The rule behaved as designed; the expectation was wrong |

---

## Files (in `docs/stakeholder/`)

| File | What it is | How to open |
|------|------------|-------------|
| [`problem-statement-and-positioning.html`](docs/stakeholder/problem-statement-and-positioning.html) | Pre-read: problem, positioning, value by stakeholder, decision requested | Open in any browser |
| [`prototype/command-centre-prototype.html`](docs/stakeholder/prototype/command-centre-prototype.html) | Clickable product mockup for the live demo | Open in any browser (no server or install needed) |
| [`presentation/source/`](docs/stakeholder/presentation/source/) | Source of the 15-slide stakeholder deck (`deck.json` + one HTML file per slide, with speaker notes) | Edit as source; present from the online deck |
| [`presentation/`](docs/stakeholder/presentation/) *(add the .pptx here)* | PowerPoint export of the deck | Download from the online deck, see below |
| [`screenshots/`](docs/stakeholder/screenshots/) | Prototype screenshots used in this README | Any image viewer |

### Online versions (private until shared)

- Positioning page: https://claude.ai/artifact/BF2GhjwFngYhd7Ft13Agzg
- Prototype: https://claude.ai/artifact/VyjMUX2orG3Sdo8CpeS5qT
- Deck: https://claude.ai/artifact/7uEePDma7T5Ar4MmG8b912

### Getting the PowerPoint file

The slide files in `docs/stakeholder/presentation/source/` use the online deck viewer's format and are not a
standalone presentation. To get a `.pptx`, open the deck link above, download it as PowerPoint from
the deck's menu, and save it as `docs/stakeholder/presentation/engineering-command-centre-stakeholder-briefing.pptx`.

### Suggested demo path (about 5 minutes)

1. **Overview**: every KPI names the records it was calculated from.
2. **Production support**: INC-1042. Show the evidence panel, hypothesis confidence,
   "could not establish", and the flagged prompt-injection log line.
3. Click **Request approval** on the simulated rollback.
4. **Approvals**: as the SRE you cannot approve your own request. Switch **Viewing as** to
   Platform admin and approve it with a written reason.
5. **Audit log**: the request and the decision are recorded.

Optional extension (about 3 minutes), for engineering and platform leads:

6. **Change risk**: the `loyalty-ledger` release repeats the pool-size change behind INC-1042.
   Show how the score is built from weighted factors, and that 7 or more needs a second approver.
7. **Knowledge & runbooks**: RB-017, the runbook used in INC-1042, is stale, and the same cause has
   recurred three times. Show the draft edit going to the owning team for review.
8. **Service catalogue**: `notification-worker` has no owner and runs on an unsupported runtime.
   Show the blast radius and the "could not establish" note.

Optional platform and people extension (about 4 minutes), for platform, data, security and
engineering-management leads:

9. **API contracts**: the same `loyalty-ledger` release renames an event field. Show the consumer
   that would break silently, and the drafted migration notice.
10. **Capacity planning** and **Resilience & DR**: the ledger is short of capacity for the next
    peak and its DR plan has never been drilled. Request the sandbox drill.
11. **Access review** and **Joiners & leavers**: a leaver still has database access; another leaver's
    services, runbooks and approvals get proposed new owners. Point out that the agent never changes
    access itself.

### Before presenting

Fill in the bracketed placeholders: presenter name and date, pilot services, observability tool,
Jira instance, sponsor and SRE lead names, budget, and success targets.
