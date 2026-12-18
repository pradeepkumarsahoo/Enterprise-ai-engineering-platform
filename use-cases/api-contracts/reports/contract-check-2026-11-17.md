# Contract breaking-change check

As of 2026-11-17 · check `APC-5e24e34acb` · provider `mock`. Classifications, consumer impacts, the migration plan and who gets a notice are computed in code from the schema registry, proposed schemas, 7 days of traces, CI contract tests and the service catalogue. The agent explains them and words the notices; it sends nothing.

Breaking: **1 of 3** proposed contract changes. Their **5** consumers include **3** affected (1 breaking silently, 1 with unknown usage). **24 of 58** published contracts (41%) have a consumer contract test in CI.

## Proposed changes

| ID | Contract | Versions | Release | Pull request | Field changes | Result |
|---|---|---|---|---|---|---|
| CC-101 | PointsAccrued (event) | v2 → v3 | loyalty-ledger v3.8 · CHG0030601 | PR #334 | pts: renamed; expiry_at: added optional | **breaking** |
| CC-102 | MemberProfile (api) | v1.4 → v1.5 | membership-api v2.15 | PR #512 | preferred_language: added optional | not breaking |
| CC-103 | OrderPlaced (event) | v4 → v5 | order-service v5.2 | PR #208 | channel: added optional | not breaking |

## PointsAccrued v3: renames pts to points

- Renamed: pts (field 3) is renamed to points (field 6); readers of pts get the default value, 0, with no error.

| Consumer | Owner | Declared | Reads | Contract test | Impact |
|---|---|---|---|---|---|
| notification-worker | Platform | yes | pts | none (catalogue says yes) | breaks silently |
| partner-gateway | Commerce | yes | unknown | none | unknown usage |
| promotion-engine | Loyalty | yes | pts | CT-001 | contract test fails |
| data-warehouse | no owner | yes | none affected | CT-002 | safe |
| membership-api | Membership & Identity | **no** | none affected | none | safe |

### Migration plan (draft)

1. Publish PointsAccrued v3 alongside v2; loyalty-ledger writes both versions, so loyalty-ledger v3.8 ships without removing v2 · _Loyalty_
2. Move notification-worker to v3 and read points instead of pts · _Platform_
3. Confirm whether partner-gateway uses pts; if it does, move it to v3 and read points instead of pts · _Commerce_
4. Move promotion-engine to v3 and read points instead of pts, and update contract test CT-001 · _Loyalty_
5. Add a consumer contract test for notification-worker on v3 covering points (the catalogue says it has one; CI has none) · _Platform_
6. Add a consumer contract test for partner-gateway on v3 covering points · _Commerce_
7. Register membership-api as a consumer of PointsAccrued in the service catalogue · _Membership & Identity_
8. Retire v2 no earlier than 30 days after v3 is published, and only when traces show zero v2 reads and every step above is done · _Loyalty_

## Findings

- **no owner** · PointsAccrued · data-warehouse is not a service in the catalogue, so it has no owner to notify.
- **undeclared consumer** · PointsAccrued · membership-api reads PointsAccrued in traces but is not a declared consumer in the service catalogue.
- **catalogue disagrees with CI** · PointsAccrued · the catalogue says notification-worker has contract tests for PointsAccrued; CI has none.

## Summary

1 of 3 proposed contract changes is breaking. PointsAccrued v3 in loyalty-ledger v3.8 renames pts to points. Of its 5 consumers, notification-worker would break silently, partner-gateway's usage is unknown and promotion-engine's contract test would fail in CI. membership-api reads PointsAccrued but is not declared in the service catalogue. The catalogue says notification-worker has contract tests for PointsAccrued; CI has none.

## Could not establish

- Whether partner-gateway reads pts of PointsAccrued: it sent no traces in the last 7 days and has no contract test.
- data-warehouse is not a service in the catalogue, so no owner can be notified when a contract it reads changes.
- membership-api reads PointsAccrued but is not declared in the service catalogue; a consumer that is neither declared nor seen in traces cannot be found.
- Traces cover the last 7 days, so a consumer that reads a contract less often, such as a monthly batch job, would not appear.
- A contract test shows which fields a consumer asserts on, not every field its code reads.

## Notices to consumer teams

### NOTICE-PointsAccrued-notification-worker → Platform

**PointsAccrued v3 renames pts to points: action needed by notification-worker** · impact: breaks silently · approver: Loyalty (producer team)

PointsAccrued v3, shipping in loyalty-ledger v3.8, renames pts to points. notification-worker reads pts and no contract test covers it, so after the change it would get the default value, 0, with no error. Please move notification-worker to v3 and read points instead of pts. v2 stays published alongside v3 and is retired only when traces show zero v2 reads.

### NOTICE-PointsAccrued-partner-gateway → Commerce

**PointsAccrued v3 renames pts to points: action needed by partner-gateway** · impact: unknown usage · approver: Loyalty (producer team)

PointsAccrued v3, shipping in loyalty-ledger v3.8, renames pts to points. partner-gateway sent no traces in the last 7 days, so whether it is affected is not known. Please confirm whether partner-gateway uses pts; if it does, move it to v3 and read points instead of pts. v2 stays published alongside v3 and is retired only when traces show zero v2 reads.

### NOTICE-PointsAccrued-promotion-engine → Loyalty

**PointsAccrued v3 renames pts to points: action needed by promotion-engine** · impact: contract test fails · approver: Loyalty (producer team)

PointsAccrued v3, shipping in loyalty-ledger v3.8, renames pts to points. promotion-engine reads pts; contract test CT-001 will fail in CI, so the change cannot ship unnoticed, but the code still has to move. Please move promotion-engine to v3 and read points instead of pts, and update contract test CT-001. v2 stays published alongside v3 and is retired only when traces show zero v2 reads.

## Evidence

- **P1** A change is breaking when it removes, renames or retypes a field consumers read, moves a protobuf field number, or adds or tightens a required request field. Consumers come from the service catalogue and the last 7 days of traces. An old version stays published alongside the new one and is retired no earlier than 30 days later, and only when traces show zero reads of it
- **P2** 58 published contracts (32 events, 26 APIs); 24 have at least one consumer contract test in CI (41%)
- **P3** PointsAccrued v2 → v3: pts (field 3) is renamed to points (field 6); readers of pts get the default value, 0, with no error (breaking, silent)
- **P4** PointsAccrued v2 → v3: new optional field expiry_at (field 7); old readers ignore it (not breaking)
- **P5** data-warehouse (no owner in the catalogue) on PointsAccrued: declared in the catalogue (contract tests: yes); traces: 415,002 PointsAccrued v2 messages in the last 7 days, reads member_id, accrual_id, reason, occurred_at; CI contract test CT-002 asserts on member_id, accrual_id, occurred_at. Impact: safe (reads none of the affected fields)
- **P6** membership-api (Membership & Identity) on PointsAccrued: not declared in the catalogue; traces: 9,840 PointsAccrued v2 messages in the last 7 days, reads member_id, occurred_at; no contract test in CI. Impact: safe (reads none of the affected fields)
- **P7** notification-worker (Platform) on PointsAccrued: declared in the catalogue (contract tests: yes); traces: 398,120 PointsAccrued v2 messages in the last 7 days, reads member_id, pts; no contract test in CI. Impact: breaks silently (no contract test covers it; the failure is silent)
- **P8** partner-gateway (Commerce) on PointsAccrued: declared in the catalogue (contract tests: no); no traces in the last 7 days; no contract test in CI. Impact: unknown usage (no traces in the last 7 days)
- **P9** promotion-engine (Loyalty) on PointsAccrued: declared in the catalogue (contract tests: yes); traces: 412,880 PointsAccrued v2 messages in the last 7 days, reads member_id, pts, reason, occurred_at; CI contract test CT-001 asserts on member_id, pts. Impact: contract test fails (contract test CT-001 asserts on pts and fails in CI)
- **P10** CC-101 PointsAccrued v2 → v3 (event, protobuf, producer loyalty-ledger, Loyalty) in loyalty-ledger v3.8, CHG0030601, PR #334 “PointsAccrued v3: points, expiry”: 1 breaking and 1 non-breaking field changes; 5 consumers, 3 affected, 1 with unknown usage
- **P11** MemberProfile v1.4 → v1.5: new optional field preferred_language (response); old readers ignore it (not breaking)
- **P12** loyalty-ledger (Loyalty) on MemberProfile: declared in the catalogue (contract tests: yes); traces: 1,204,330 MemberProfile v1.4 calls in the last 7 days, reads member_id, tier, status; CI contract test CT-003 asserts on member_id, tier
- **P13** partner-gateway (Commerce) on MemberProfile: declared in the catalogue (contract tests: no); traces: 88,410 MemberProfile v1.4 calls in the last 7 days, reads member_id, tier; no contract test in CI
- **P14** CC-102 MemberProfile v1.4 → v1.5 (api, openapi, producer membership-api, Membership & Identity) in membership-api v2.15, PR #512 “MemberProfile: preferred language”: 0 breaking and 1 non-breaking field changes; 2 consumers
- **P15** OrderPlaced v4 → v5: new optional field channel (field 6); old readers ignore it (not breaking)
- **P16** data-warehouse (no owner in the catalogue) on OrderPlaced: declared in the catalogue (contract tests: yes); traces: 233,502 OrderPlaced v4 messages in the last 7 days, reads order_id, member_id, total, currency, placed_at; CI contract test CT-005 asserts on order_id, placed_at
- **P17** loyalty-ledger (Loyalty) on OrderPlaced: declared in the catalogue (contract tests: yes); traces: 233,410 OrderPlaced v4 messages in the last 7 days, reads order_id, member_id, total, currency; CI contract test CT-004 asserts on order_id, total
- **P18** notification-worker (Platform) on OrderPlaced: declared in the catalogue (contract tests: no); traces: 231,977 OrderPlaced v4 messages in the last 7 days, reads order_id, member_id; no contract test in CI
- **P19** CC-103 OrderPlaced v4 → v5 (event, protobuf, producer order-service, Commerce) in order-service v5.2, PR #208 “OrderPlaced v5: sales channel”: 0 breaking and 1 non-breaking field changes; 3 consumers
- **P20** NOTICE-PointsAccrued-notification-worker: to Platform about PointsAccrued v3 in loyalty-ledger v3.8; impact breaks silently; action: move notification-worker to v3 and read points instead of pts; approved by Loyalty before it is sent
- **P21** NOTICE-PointsAccrued-partner-gateway: to Commerce about PointsAccrued v3 in loyalty-ledger v3.8; impact unknown usage; action: confirm whether partner-gateway uses pts; if it does, move it to v3 and read points instead of pts; approved by Loyalty before it is sent
- **P22** NOTICE-PointsAccrued-promotion-engine: to Loyalty about PointsAccrued v3 in loyalty-ledger v3.8; impact contract test fails; action: move promotion-engine to v3 and read points instead of pts, and update contract test CT-001; approved by Loyalty before it is sent
- **P23** 3 proposed contract changes, 1 breaking; the breaking changes have 5 consumers, 3 affected (1 breaking silently, 1 with unknown usage); 1 undeclared consumer; 1 catalogue entry that disagrees with CI; 3 notices drafted

_Each notice waits for approval by the producer team and is then handed to the messaging module. No notice has been sent and no schema has been changed; consumers own their migration. Generated by Engineering Command Centre · use case 8 · synthetic data · Author: Pradeep Sahoo_
