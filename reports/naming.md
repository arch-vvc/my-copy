# Cause naming on held out seeds (3 and 4), 30% added late rows, 20 trials per seed

## SCMS (contest winner on tuning seed 1: singles, least expected)

| Search | Disruption | Caught | Cause named | False alarm |
|---|---|---|---|---|
| destination only | supplier delays | 0.30 | 0.00 | 0.12 |
| destination only | destination delays | 0.60 | 0.42 | 0.07 |
| destination only | product delays | 0.05 | 0.00 | 0.03 |
| wide, most surplus | supplier delays | 0.65 | 0.35 | 0.20 |
| wide, most surplus | destination delays | 0.80 | 0.25 | 0.35 |
| wide, most surplus | product delays | 0.60 | 0.23 | 0.28 |
| singles, least expected | supplier delays | 0.65 | 0.35 | 0.15 |
| singles, least expected | destination delays | 0.75 | 0.38 | 0.30 |
| singles, least expected | product delays | 0.60 | 0.33 | 0.23 |

## DataCo (contest winner on tuning seed 1: singles, least expected)

| Search | Disruption | Caught | Cause named | False alarm |
|---|---|---|---|---|
| destination only | supplier delays | 0.42 | 0.00 | 0.00 |
| destination only | destination delays | 0.97 | 0.95 | 0.03 |
| destination only | product delays | 0.05 | 0.00 | 0.03 |
| wide, most surplus | supplier delays | 0.88 | 0.65 | 0.00 |
| wide, most surplus | destination delays | 0.97 | 0.95 | 0.03 |
| wide, most surplus | product delays | 0.30 | 0.03 | 0.03 |
| singles, least expected | supplier delays | 0.85 | 0.82 | 0.00 |
| singles, least expected | destination delays | 0.97 | 0.97 | 0.03 |
| singles, least expected | product delays | 0.30 | 0.23 | 0.03 |

Target from the queue: match or beat both other searches on every disruption type.
Read the tables above row by row; where the winner is behind, the target is not met.

Result: met everywhere except SCMS destination delays, where the winner names 0.38 against 0.42 for
destination only (while catching 0.75 against 0.60, with more false alarms: 0.30 against 0.07).
