# Data quality and freshness

As of 2026-11-17T07:15:00Z · check `DPC-3d809220b4` · provider `mock`. Statuses, causes, confidence, affected reports, reruns and notices are computed in code from the pipeline catalogue, run records, lineage and change records. The agent explains them and words the notices; it runs and sends nothing.

**3** of 37 pipelines are late or failed and 1 more fail a check. **5 of 412** checks fail. **3** reports are affected.

| Pipeline | Owner | Due | Check failed | Feeds | Status |
|---|---|---|---|---|---|
| points_liability_daily | Data platform | 06:00 | row count −38% vs 28-day median (617,589 against 993,611; limit ±20%) | finance_points_liability | failed |
| ledger_extract_eu2 | Data platform | 03:00 | no successful run by 03:00 | 1 pipeline | failed |
| campaign_attribution | Loyalty analytics | hourly | last success 3 h 3 min ago (limit 120 min) | campaign_dashboard | late |
| member_profile_snapshot | Membership & Identity | 04:00 | null country 12% (limit 1%) | segmentation | failing |

33 pipelines pass every check.

## Traced upstream

- **points_liability_daily** → likely **ledger_extract_eu2** after CHG-2233 · medium-high, 0.78. ledger_extract_eu2 skipped at 02:10: source connection failed: credentials rejected for ledger-eu2-reader; CHG-2233 (credential rotation on ledger-eu2-reader) at 23:40 UTC; EU-2 is 37% of rows against a 38% drop. Lineage: loyalty-ledger → ledger_extract_eu2 → points_liability_daily.
- **ledger_extract_eu2** → likely **ledger_extract_eu2** after CHG-2233 · medium-high, 0.6. ledger_extract_eu2 skipped at 02:10: source connection failed: credentials rejected for ledger-eu2-reader; CHG-2233 (credential rotation on ledger-eu2-reader) at 23:40 UTC. Lineage: loyalty-ledger → ledger_extract_eu2.
- **campaign_attribution** → cause not established.
- **member_profile_snapshot** → likely **membership-api** after CHG-2228 · medium, 0.5. membership-api (source system); CHG-2228 (deploy on membership-api) at 15:05 UTC. Lineage: membership-api → member_profile_snapshot.

## Affected reports

- **Campaign dashboard** (Loyalty, due hourly): marked “data late”; reads campaign_attribution.
- **Finance points-liability report** (Finance, due 08:00): marked “data incomplete”; reads points_liability_daily, ledger_extract_eu2.
- **Segmentation** (Marketing, due 09:00): marked “data quality issue”; reads member_profile_snapshot.

## Summary

3 pipelines are late or failed and 5 of 412 checks fail. points_liability_daily (row count −38% vs 28-day median) likely traces to ledger_extract_eu2 after CHG-2233, with medium-high confidence (0.78). The cause of campaign_attribution being late is not established. member_profile_snapshot (null country 12%) likely traces to membership-api after CHG-2228, with medium confidence (0.5). 3 reports are affected: Campaign dashboard, Finance points-liability report, Segmentation.

## Could not establish

- Why campaign_attribution is late: its latest run is still running since 05:00, no upstream run failed, and no change in the last 24 hours touched its lineage or its credential (campaign-reader); CHG-2228 (membership-api), CHG-2231 (search-service), CHG-2233 (ledger-eu2-reader) in the window touched other systems.
- Whether CHG-2228 explains all of member_profile_snapshot's failure: the change is on the source system membership-api, whose own data this check cannot see.
- How many rows of Segmentation are wrong: the null-rate check counts empty values, not wrong ones.
- Only change records from the last 24 hours are matched; an older change or one never recorded would not be found.

## Rerun requests

| ID | Pipeline | After | Precondition | Approver |
|---|---|---|---|---|
| RERUN-ledger_extract_eu2 | ledger_extract_eu2 | — | ledger_extract_eu2's credential ledger-eu2-reader holds the secret rotated by CHG-2233 | Data platform |
| RERUN-points_liability_daily | points_liability_daily | RERUN-ledger_extract_eu2 | RERUN-ledger_extract_eu2 succeeded | Data platform |

## Notices to report owners

### NOTICE-campaign_dashboard → Loyalty

**Campaign dashboard: data late today** · until the cause of campaign_attribution is found · approver: Data platform

Campaign dashboard is marked “data late” today. In today's data, campaign_attribution is late (last success 3 h 3 min ago). The cause is not established yet. Please treat today's figures with caution: the report stays marked until the cause of campaign_attribution is found.

### NOTICE-finance_points_liability → Finance

**Finance points-liability report: data incomplete today** · until RERUN-ledger_extract_eu2 and RERUN-points_liability_daily succeed · approver: Data platform

Finance points-liability report is marked “data incomplete” today. In today's data, points_liability_daily failed (row count −38% vs 28-day median); ledger_extract_eu2 failed (no successful run by 03:00). The likely cause is ledger_extract_eu2 after CHG-2233 (medium-high confidence, 0.78). Please treat today's figures with caution: the report stays marked until RERUN-ledger_extract_eu2 and RERUN-points_liability_daily succeed.

### NOTICE-segmentation → Marketing

**Segmentation: data quality issue today** · until membership-api is fixed and member_profile_snapshot runs again · approver: Data platform

Segmentation is marked “data quality issue” today. In today's data, member_profile_snapshot fails a quality check (null country 12%). The likely cause is membership-api after CHG-2228 (medium confidence, 0.5). Please treat today's figures with caution: the report stays marked until membership-api is fixed and member_profile_snapshot runs again.

## Evidence

- **D1** Checks run in code on each pipeline's latest run: freshness against its schedule, row count within ±20% of the history median, expected partitions, null-rate limits and schema. Causes are traced upstream through lineage and change records from the last 24 hours; a cause below 0.5 confidence is not established, and no cause is ever above 0.95
- **D2** ledger_extract_eu2 (Data platform, extract, due 03:00): latest run skipped at 02:10: source connection failed: credentials rejected for ledger-eu2-reader; failing: ledger_extract_eu2.freshness no successful run by 03:00; status failed
- **D3** points_liability_daily (Data platform, transform, due 06:00): latest run succeeded 05:00–05:22, 617,589 rows; failing: points_liability_daily.volume row count −38% vs 28-day median (617,589 against 993,611; limit ±20%); points_liability_daily.completeness.region region EU-2 missing (has EU-1, EU-3); status failed
- **D4** campaign_attribution (Loyalty analytics, transform, due hourly): latest run still running since 05:00; failing: campaign_attribution.freshness last success 3 h 3 min ago (limit 120 min); status late
- **D5** member_profile_snapshot (Membership & Identity, extract, due 04:00): latest run succeeded 03:00–03:40, 2,419,760 rows; failing: member_profile_snapshot.nulls.country null country 12% (limit 1%); status failing
- **D6** 37 pipelines with 412 quality checks; 5 checks fail; 33 pipelines pass every check
- **D7** CHG-2228 at 2026-11-16 15:05 UTC, deploy on membership-api: membership-api v2.15: country made optional on the sign-up form (touches country)
- **D8** CHG-2231 at 2026-11-16 19:20 UTC, config on search-service: search-service index refresh interval
- **D9** CHG-2233 at 2026-11-16 23:40 UTC, credential rotation on ledger-eu2-reader: Rotate the ledger EU-2 read credential
- **D10** Candidate cause of points_liability_daily: ledger_extract_eu2 skipped at 02:10: source connection failed: credentials rejected for ledger-eu2-reader; CHG-2233 (credential rotation on ledger-eu2-reader) at 23:40 UTC; EU-2 is 37% of rows against a 38% drop. Points: its run failed or was skipped today +0.3, a recent change touched it +0.2, the error matches the change +0.1, its share of rows matches the drop +0.18 = 0.78 (medium-high)
- **D11** Candidate cause of ledger_extract_eu2: ledger_extract_eu2 skipped at 02:10: source connection failed: credentials rejected for ledger-eu2-reader; CHG-2233 (credential rotation on ledger-eu2-reader) at 23:40 UTC. Points: its run failed or was skipped today +0.3, a recent change touched it +0.2, the error matches the change +0.1 = 0.6 (medium-high)
- **D12** Candidate cause of member_profile_snapshot: membership-api (source system); CHG-2228 (deploy on membership-api) at 15:05 UTC. Points: a recent change touched it +0.2, the change names the failing column +0.3 = 0.5 (medium)
- **D13** Campaign dashboard (Loyalty, due hourly) reads campaign_attribution; marked “data late” until fixed
- **D14** Finance points-liability report (Finance, due 08:00) reads points_liability_daily, ledger_extract_eu2; marked “data incomplete” until fixed
- **D15** Segmentation (Marketing, due 09:00) reads member_profile_snapshot; marked “data quality issue” until fixed
- **D16** RERUN-ledger_extract_eu2: rerun ledger_extract_eu2 (Data platform) once ledger_extract_eu2's credential ledger-eu2-reader holds the secret rotated by CHG-2233; step 1 in lineage order
- **D17** RERUN-points_liability_daily: rerun points_liability_daily (Data platform) once RERUN-ledger_extract_eu2 succeeded; step 2 in lineage order
- **D18** NOTICE-campaign_dashboard: to Loyalty about Campaign dashboard, marked “data late”; campaign_attribution: cause not established; until the cause of campaign_attribution is found; approved by Data platform before it is sent
- **D19** NOTICE-finance_points_liability: to Finance about Finance points-liability report, marked “data incomplete”; points_liability_daily: likely ledger_extract_eu2 after CHG-2233 (medium-high, 0.78); until RERUN-ledger_extract_eu2 and RERUN-points_liability_daily succeed; approved by Data platform before it is sent
- **D20** NOTICE-segmentation: to Marketing about Segmentation, marked “data quality issue”; member_profile_snapshot: likely membership-api after CHG-2228 (medium, 0.5); until membership-api is fixed and member_profile_snapshot runs again; approved by Data platform before it is sent
- **D21** 3 pipelines late or failed and 1 failing a check; 5 of 412 checks fail; cause traced for 3 of 4, not established for 1; 3 reports affected; 2 reruns and 3 notices proposed

_Each notice waits for the Data platform team and each rerun for the pipeline's owning team. No notice has been sent and no pipeline has been rerun. Generated by Engineering Command Centre · use case 9 · synthetic data · Author: Pradeep Sahoo_
