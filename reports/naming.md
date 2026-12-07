# Cause naming on held out seeds (3 and 4), 30% added late rows, 20 trials per seed

## SCMS (contest winner on tuning seed 1: wide, least expected)

| Search | Disruption | Caught | Cause named | False alarm |
|---|---|---|---|---|
| destination only | supplier delays | 0.25 | 0.00 | 0.05 |
| destination only | destination delays | 0.47 | 0.40 | 0.05 |
| destination only | product delays | 0.03 | 0.00 | 0.00 |
| wide, most surplus | supplier delays | 0.57 | 0.35 | 0.15 |
| wide, most surplus | destination delays | 0.70 | 0.28 | 0.30 |
| wide, most surplus | product delays | 0.47 | 0.25 | 0.15 |
| wide, least expected | supplier delays | 0.57 | 0.33 | 0.15 |
| wide, least expected | destination delays | 0.68 | 0.23 | 0.25 |
| wide, least expected | product delays | 0.50 | 0.20 | 0.12 |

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

Result: the window adjustment (fewer false alarms) moved the SCMS contest winner to 'wide, least
expected' and cost naming there: 0.33, 0.23, 0.20 for supplier, destination, product, against 0.35,
0.38, 0.33 before. 'Wide, most surplus' now names as well or better on SCMS. Target not met on SCMS.
Met on DataCo.
