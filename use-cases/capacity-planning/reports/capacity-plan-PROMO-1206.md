# Capacity plan · Double-points weekend (2026-12-06 to 2026-12-07)

As of 2026-11-17 · plan `CAP-27ea231d4c` · provider `mock`. Forecasts are computed in code from 13 weeks of weekly peaks and the promotions calendar. The agent explains them; it changes nothing.

**3 of 7** services short of capacity or under the headroom minimum; 1 over-provisioned; 1 without a forecast. First constraint: **loyalty-ledger**.

| Service | Tier | Capacity | Forecast peak | Headroom | Band | Constraint |
|---|---|---|---|---|---|---|
| loyalty-ledger | 0 | 2600 rps | 3403 rps | -31% | short | DB write IOPS |
| membership-api | 0 | 3000 rps | 1661 rps | 45% | ok | DB connection pool |
| notification-worker | 1 | 1500 rps | 1345 rps | 10% | tight | Queue consumers |
| order-service | 1 | 2500 rps | 968 rps | 61% | ok | Node CPU |
| partner-gateway | 1 | 1800 rps | unknown | — | unknown | Upstream partner rate limit |
| promotion-engine | 1 | 4000 rps | 3528 rps | 12% | tight | Autoscaler max pods |
| inventory-service | 2 | 2000 rps | 567 rps | 72% | over-provisioned | Node CPU |

`forecast = trend baseline × promotion uplift (last event, scaled by share of traffic)` · `headroom = (capacity − forecast) ÷ capacity`

## Summary

The last promotion (PROMO-1010) covered EU only; PROMO-1206 covers EU, US, APAC, so the uplift measured then is scaled by share of traffic. loyalty-ledger runs out first, on DB write IOPS: forecast 3403 rps against 2600 rps. notification-worker and promotion-engine stay under capacity but with too little headroom.

## Could not establish

- US, APAC have no promotion history; their uplift is assumed to match EU per share of traffic.
- partner-gateway has no metrics for 2026-W41 (PROMO-1010), so its promotion uplift cannot be measured; baseline alone would be 789 rps.
- Promotion notes for PROMO-1206: whether the mobile push is staggered by region is not decided; an unstaggered push could raise the peak.

## Proposals

| ID | Change | Monthly cost | Apply by | Rationale |
|---|---|---|---|---|
| PROP-loyalty-ledger | 3 → 6 write replica | +$2100 | 2026-12-04 | At the forecast peak of 3403 rps, loyalty-ledger is short on DB write IOPS. 3 → 6 write replica gives 5200 rps; apply by 2026-12-04. |
| PROP-notification-worker | 6 → 8 consumer | +$120 | 2026-12-05 | At the forecast peak of 1345 rps, notification-worker is tight on Queue consumers. 6 → 8 consumer gives 2000 rps; apply by 2026-12-05. |
| PROP-promotion-engine | 12 → 15 pod | +$270 | 2026-12-05 | At the forecast peak of 3528 rps, promotion-engine is tight on Autoscaler max pods. 12 → 15 pod gives 5000 rps; apply by 2026-12-05. |
| PROP-inventory-service | 4 → 2 node | −$900 | — | inventory-service peaks at 567 rps against 2000 rps with CPU p95 of 18%; 2 node still keeps the target headroom. |

## Evidence

- **P1** Headroom under 15% is tight and under 0% is short; proposals size capacity for 25% headroom; over 60% headroom with CPU p95 under 25% is over-provisioned
- **P2** PROMO-1206 “Double-points weekend” 2026-12-06 to 2026-12-07 (2026-W49), regions EU, US, APAC = 100% of traffic
- **P3** PROMO-1010 “Double-points weekend (EU only)” 2026-10-10 to 2026-10-11 (2026-W41), regions EU = 55% of traffic
- **P4** PROMO-1206 notes: Mobile push at 09:00 local time; whether it is staggered by region is not decided.
- **P5** loyalty-ledger (tier 0, Loyalty): capacity 2600 rps, first constraint DB write IOPS, 3 × write replica (max 8), $700 per write replica a month, lead time 2 days
- **P6** loyalty-ledger weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 1378 rps; CPU p95 over 30 days 62%; 2026-W41 peak 2300 rps
- **P7** loyalty-ledger forecast for 2026-W49: baseline 1425 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 1.76x over a baseline of 1304 rps; scaled uplift 2.39x; forecast 3403 rps against 2600 rps = headroom -31% (short)
- **P8** membership-api (tier 0, Membership & Identity): capacity 3000 rps, first constraint DB connection pool, 5 × pool slot block (max 8), $0 per pool slot block a month, lead time 1 day
- **P9** membership-api weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 1050 rps; CPU p95 over 30 days 41%; 2026-W41 peak 1350 rps
- **P10** membership-api forecast for 2026-W49: baseline 1065 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 1.31x over a baseline of 1032 rps; scaled uplift 1.56x; forecast 1661 rps against 3000 rps = headroom 45% (ok)
- **P11** notification-worker (tier 1, Platform): capacity 1500 rps, first constraint Queue consumers, 6 × consumer (max 12), $60 per consumer a month, lead time 1 day
- **P12** notification-worker weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 426 rps; CPU p95 over 30 days 37%; 2026-W41 peak 900 rps
- **P13** notification-worker forecast for 2026-W49: baseline 429 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 2.17x over a baseline of 414 rps; scaled uplift 3.13x; forecast 1345 rps against 1500 rps = headroom 10% (tight)
- **P14** order-service (tier 1, Commerce): capacity 2500 rps, first constraint Node CPU, 5 × node (max 10), $420 per node a month, lead time 1 day
- **P15** order-service weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 939 rps; CPU p95 over 30 days 48%; 2026-W41 peak 935 rps
- **P16** order-service forecast for 2026-W49: baseline 957 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 1.01x over a baseline of 929 rps; scaled uplift 1.01x; forecast 968 rps against 2500 rps = headroom 61% (ok)
- **P17** partner-gateway (tier 1, Commerce): capacity 1800 rps, first constraint Upstream partner rate limit, 3 × gateway instance (max 6), $300 per gateway instance a month, lead time 3 days
- **P18** partner-gateway weekly peaks 2026-W34 to 2026-W46: 10 weeks, missing 2026-W40, 2026-W41, 2026-W42; latest 775 rps; CPU p95 over 30 days 44%
- **P19** partner-gateway baseline for 2026-W49: 789 rps (trend over 10 weeks); no 2026-W41 peak, so no promotion uplift and no forecast
- **P20** promotion-engine (tier 1, Loyalty): capacity 4000 rps, first constraint Autoscaler max pods, 12 × pod (max 24), $90 per pod a month, lead time 1 day
- **P21** promotion-engine weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 1614 rps; CPU p95 over 30 days 55%; 2026-W41 peak 2550 rps
- **P22** promotion-engine forecast for 2026-W49: baseline 1649 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 1.63x over a baseline of 1568 rps; scaled uplift 2.14x; forecast 3528 rps against 4000 rps = headroom 12% (tight)
- **P23** inventory-service (tier 2, Commerce): capacity 2000 rps, first constraint Node CPU, 4 × node (max 8), $450 per node a month, lead time 1 day
- **P24** inventory-service weekly peaks 2026-W34 to 2026-W46: 13 weeks; latest 551 rps; CPU p95 over 30 days 18%; 2026-W41 peak 560 rps
- **P25** inventory-service forecast for 2026-W49: baseline 548 rps (trend over 12 weeks without a promotion); 2026-W41 uplift 1.02x over a baseline of 550 rps; scaled uplift 1.03x; forecast 567 rps against 2000 rps = headroom 72% (over-provisioned)
- **P26** loyalty-ledger: write replica 3 → 6 gives 5200 rps, headroom 35% at the forecast peak; $2100 a month more; apply by 2026-12-04
- **P27** notification-worker: consumer 6 → 8 gives 2000 rps, headroom 33% at the forecast peak; $120 a month more; apply by 2026-12-05
- **P28** promotion-engine: pod 12 → 15 gives 5000 rps, headroom 29% at the forecast peak; $270 a month more; apply by 2026-12-05
- **P29** inventory-service: node 4 → 2 gives 1000 rps, headroom 43% at the forecast peak; $900 a month less

_Each proposal waits for approval by the platform team. Nothing has been scaled. Generated by Engineering Command Centre · use case 6 · synthetic data · Author: Pradeep Sahoo_
