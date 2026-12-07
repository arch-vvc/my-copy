# Cause naming on held out seeds (3 and 4), 30% added late rows, 20 trials per seed

## SCMS (contest winner on tuning seed 1: singles, least expected)

| Search | Disruption | Caught | Cause named | False alarm |
|---|---|---|---|---|
| destination only | supplier delays | 0.25 | 0.00 | 0.05 |
| destination only | destination delays | 0.47 | 0.40 | 0.05 |
| destination only | product delays | 0.03 | 0.00 | 0.00 |
| wide, most surplus | supplier delays | 0.57 | 0.35 | 0.15 |
| wide, most surplus | destination delays | 0.70 | 0.28 | 0.30 |
| wide, most surplus | product delays | 0.47 | 0.25 | 0.15 |
| singles, least expected | supplier delays | 0.55 | 0.33 | 0.12 |
| singles, least expected | destination delays | 0.65 | 0.38 | 0.25 |
| singles, least expected | product delays | 0.55 | 0.33 | 0.20 |

## DataCo (contest winner on tuning seed 1: singles, least expected)

| Search | Disruption | Caught | Cause named | False alarm |
|---|---|---|---|---|
| destination only | supplier delays | 0.20 | 0.00 | 0.00 |
| destination only | destination delays | 0.97 | 0.97 | 0.03 |
| destination only | product delays | 0.05 | 0.00 | 0.03 |
| wide, most surplus | supplier delays | 0.82 | 0.65 | 0.00 |
| wide, most surplus | destination delays | 0.97 | 0.97 | 0.03 |
| wide, most surplus | product delays | 0.28 | 0.03 | 0.03 |
| singles, least expected | supplier delays | 0.85 | 0.82 | 0.00 |
| singles, least expected | destination delays | 0.97 | 0.97 | 0.03 |
| singles, least expected | product delays | 0.30 | 0.23 | 0.03 |

Target from the queue: match or beat both other searches on every disruption type.
Read the tables above row by row; where the winner is behind, the target is not met.

Result: SCMS naming is back (0.33, 0.38, 0.33) once the contest used 40 trials, not 10, which had
left a tie. Still just short on SCMS: supplier 0.33 against 0.35 (most surplus), destination 0.38
against 0.40 (destination only). Met on DataCo.
