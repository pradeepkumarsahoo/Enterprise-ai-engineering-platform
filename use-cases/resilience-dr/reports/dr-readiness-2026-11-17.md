# Disaster recovery readiness

As of 2026-11-17 · review `DRR-c8db365edd` · provider `mock`. Statuses, plan findings and drill settings are computed in code from recovery targets, drill records, DR plans and the platform inventory. The agent explains them; it runs nothing.

**5 of 12** tier-0 and tier-1 services drilled in the review window (2 never, 5 stale). **3 of 5** met the recovery-time target. **2** plans have broken steps; 1 service has no plan.

| Service | Tier | RTO target | Last drill | Measured | RPO target / actual (min) | Status |
|---|---|---|---|---|---|---|
| api-gateway | 0 | 15 min | 2025-10-01 | 9 min | 0 / 0 | stale |
| identity-provider | 0 | 15 min | 2025-09-30 | 12 min | 0 / 0 | stale |
| loyalty-ledger | 0 | 15 min | never | — | 0 / — | untested |
| membership-api | 0 | 15 min | 2026-08-14 | 22 min | 0 / 0 | missed RTO |
| order-service | 0 | 30 min | 2026-05-20 | 24 min | 1 / 0 | meets targets |
| payment-service | 0 | 15 min | 2026-10-06 | 31 min | 0 / 0 | missed RTO |
| inventory-service | 1 | 60 min | 2026-06-11 | 41 min | 15 / — | not established |
| notification-worker | 1 | 240 min | 2025-08-20 | 190 min | 60 / 40 | stale |
| partner-gateway | 1 | 60 min | never | — | 15 / — | untested |
| promotion-engine | 1 | 60 min | 2026-03-02 | 38 min | 5 / 3 | meets targets |
| rewards-catalogue | 1 | 60 min | 2025-11-02 | 44 min | 15 / 5 | stale |
| search-service | 1 | 120 min | 2025-06-03 | 95 min | 60 / 30 | stale |

## Plan steps that would fail

- **DR-LED-01 step 4** (broken, retired resource): “Restore the ledger snapshot from backup-vault-eu1”. Backup-vault-eu1 was retired on 2026-07-14 by CHG-2091; use backup-vault-eu2. Corrected: “Restore the ledger snapshot from backup-vault-eu2”.
- **DR-PAY-01 step 3** (broken, retired resource): “Switch payment traffic with dns-failover-legacy”. Dns-failover-legacy was retired on 2026-09-03 by CHG-2140; use traffic-manager-global. Corrected: “Switch payment traffic with traffic-manager-global”.
- **DR-PAY-01 step 3** (broken, failed in drill): “Switch payment traffic with dns-failover-legacy”. Failed in drill DRL-1014 on 2026-10-06; plan not updated since 2026-04-02.
- **DR-SRC-01 step 2** (unverified, unknown resource): “Restore the index from search-snapshots-s3”. Search-snapshots-s3 is not in the platform inventory.

## Summary

7 of 12 services have no drill in the review window: 2 were never drilled and 5 are stale. In their last drill membership-api recovered in 22 min against 15 min and payment-service recovered in 31 min against 15 min. DR-LED-01 step 4 uses backup-vault-eu1, retired by CHG-2091, so it would fail in a real recovery. DR-PAY-01 step 3 uses dns-failover-legacy, retired by CHG-2140, so it would fail in a real recovery.

## Could not establish

- inventory-service: drill DRL-1008 recorded no data loss, so compliance with its targets is not established.
- partner-gateway has no DR plan, so no drill can be proposed until its owner writes one.
- DR-SRC-01 step 2 uses search-snapshots-s3, which is not in the platform inventory; whether it exists is not established.
- Every recorded drill ran in staging; how closely those recovery times match a real production recovery is not established.

## Drill requests

| ID | Target | Scenario | Window | Abort if | Approver | Rationale |
|---|---|---|---|---|---|---|
| DRILL-loyalty-ledger | loyalty-ledger · sandbox replica | Primary region lost; fail over to secondary | 30 min, hard stop 45 min | replication lag > 60 s, or kill switch | Loyalty | loyalty-ledger is tier 0 and untested. The drill runs in the sandbox for 30 min with a hard stop at 45 min. Step 4 uses the current infrastructure, not the retired one. |
| DRILL-payment-service | payment-service · sandbox replica | Primary region lost; fail over to secondary | 30 min, hard stop 45 min | payment authorisation errors > 2%, or kill switch | Commerce | payment-service is tier 0 and missed RTO: it recovered in 31 min against an RTO of 15 min. The drill runs in the sandbox for 30 min with a hard stop at 45 min. Step 3 uses the current infrastructure, not the retired one. |
| DRILL-membership-api | membership-api · sandbox replica | Primary region lost; fail over to secondary | 30 min, hard stop 45 min | replication lag > 30 s, or kill switch | Membership & Identity | membership-api is tier 0 and missed RTO: it recovered in 22 min against an RTO of 15 min. The drill runs in the sandbox for 30 min with a hard stop at 45 min. |

Due but blocked, no DR plan: partner-gateway.

## Evidence

- **R1** Tier-0 to tier-1 services need a drill at least every 365 days; a missing measurement is not established, never met. Drills run in a sandbox only, for 2× the RTO with a hard stop at 3×; at most 3 drills are proposed per review
- **R2** api-gateway (tier 0, Platform): RTO 15 min, RPO 0 min; DR plan DR-GW-01
- **R3** DRL-0918 api-gateway 2025-10-01 in staging (Primary region lost), 412 days ago: recovered in 9 min against an RTO of 15 min; data loss 0 min against an RPO of 0 min
- **R4** identity-provider (tier 0, Membership & Identity): RTO 15 min, RPO 0 min; DR plan DR-IDP-01
- **R5** DRL-0915 identity-provider 2025-09-30 in staging (Primary region lost), 413 days ago: recovered in 12 min against an RTO of 15 min; data loss 0 min against an RPO of 0 min
- **R6** loyalty-ledger (tier 0, Loyalty): RTO 15 min, RPO 0 min; DR plan DR-LED-01
- **R7** loyalty-ledger: no drill on record
- **R8** membership-api (tier 0, Membership & Identity): RTO 15 min, RPO 0 min; DR plan DR-MEM-01
- **R9** DRL-1011 membership-api 2026-08-14 in staging (Primary region lost), 95 days ago: recovered in 22 min against an RTO of 15 min; data loss 0 min against an RPO of 0 min. Notes: Connection pool warm-up on the secondary took longer than planned.
- **R10** order-service (tier 0, Commerce): RTO 30 min, RPO 1 min; DR plan DR-ORD-01
- **R11** DRL-1005 order-service 2026-05-20 in staging (Primary region lost), 181 days ago: recovered in 24 min against an RTO of 30 min; data loss 0 min against an RPO of 1 min
- **R12** payment-service (tier 0, Commerce): RTO 15 min, RPO 0 min; DR plan DR-PAY-01
- **R13** DRL-1014 payment-service 2026-10-06 in staging (Primary region lost), 42 days ago: recovered in 31 min against an RTO of 15 min; data loss 0 min against an RPO of 0 min; step 3 failed. Notes: Step 3 failed: dns-failover-legacy no longer exists; traffic was moved by hand.
- **R14** inventory-service (tier 1, Commerce): RTO 60 min, RPO 15 min; DR plan DR-INV-01
- **R15** DRL-1008 inventory-service 2026-06-11 in staging (Primary database lost), 159 days ago: recovered in 41 min against an RTO of 60 min; data loss not recorded against an RPO of 15 min. Notes: Data-loss check skipped: the reconciliation job was not scheduled in staging.
- **R16** notification-worker (tier 1, Platform): RTO 240 min, RPO 60 min; DR plan DR-NOT-01
- **R17** DRL-0907 notification-worker 2025-08-20 in staging (Queue cluster lost), 454 days ago: recovered in 190 min against an RTO of 240 min; data loss 40 min against an RPO of 60 min
- **R18** partner-gateway (tier 1, Commerce): RTO 60 min, RPO 15 min; no DR plan
- **R19** partner-gateway: no drill on record
- **R20** promotion-engine (tier 1, Loyalty): RTO 60 min, RPO 5 min; DR plan DR-PRO-01
- **R21** DRL-1002 promotion-engine 2026-03-02 in staging (Primary region lost), 260 days ago: recovered in 38 min against an RTO of 60 min; data loss 3 min against an RPO of 5 min
- **R22** rewards-catalogue (tier 1, Loyalty): RTO 60 min, RPO 15 min; DR plan DR-RWD-01
- **R23** DRL-0921 rewards-catalogue 2025-11-02 in staging (Primary database lost), 380 days ago: recovered in 44 min against an RTO of 60 min; data loss 5 min against an RPO of 15 min
- **R24** search-service (tier 1, Commerce): RTO 120 min, RPO 60 min; DR plan DR-SRC-01
- **R25** DRL-0911 search-service 2025-06-03 in staging (Index cluster lost), 532 days ago: recovered in 95 min against an RTO of 120 min; data loss 30 min against an RPO of 60 min
- **R26** DR-LED-01 step 4 “Restore the ledger snapshot from backup-vault-eu1” uses backup-vault-eu1, retired on 2026-07-14 by CHG-2091 and replaced by backup-vault-eu2; the step would fail in a real recovery
- **R27** DR-PAY-01 step 3 “Switch payment traffic with dns-failover-legacy” uses dns-failover-legacy, retired on 2026-09-03 by CHG-2140 and replaced by traffic-manager-global; the step would fail in a real recovery
- **R28** DR-PAY-01 step 3 “Switch payment traffic with dns-failover-legacy” failed in drill DRL-1014 on 2026-10-06; the plan was last updated on 2026-04-02
- **R29** DR-SRC-01 step 2 “Restore the index from search-snapshots-s3” uses search-snapshots-s3, which is not in the platform inventory
- **R30** DRILL-loyalty-ledger: sandbox replica of loyalty-ledger, scenario “Primary region lost; fail over to secondary” from DR-LED-01; window 30 min, hard stop 45 min (RTO 15 min × 2 and × 3); abort if replication lag > 60 s, or kill switch; step 4 corrected to backup-vault-eu2
- **R31** DRILL-payment-service: sandbox replica of payment-service, scenario “Primary region lost; fail over to secondary” from DR-PAY-01; window 30 min, hard stop 45 min (RTO 15 min × 2 and × 3); abort if payment authorisation errors > 2%, or kill switch; step 3 corrected to traffic-manager-global
- **R32** DRILL-membership-api: sandbox replica of membership-api, scenario “Primary region lost; fail over to secondary” from DR-MEM-01; window 30 min, hard stop 45 min (RTO 15 min × 2 and × 3); abort if replication lag > 30 s, or kill switch
- **R33** 12 tier-0 to tier-1 services in scope; 5 drilled in the last 365 days and 7 not: 2 never drilled, 5 stale; 3 of 5 met the RTO target and 2 met both targets; 2 plans with broken steps; 1 service without a DR plan

_Each drill waits for approval by the owning team and runs in the sandbox only, through Chaos engineering. No drill has been run and no plan has been changed. Generated by Engineering Command Centre · use case 7 · synthetic data · Author: Pradeep Sahoo_
