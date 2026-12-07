# Third dataset: Olist Brazilian e-commerce (unseen), 8 December 2026

Source: kaggle.com/datasets/olistbr/brazilian-ecommerce, joined by `scripts/join_olist.py`.
112,650 order items.

## The mapper, before any change
Right: purchase date, seller, product. Wrong: read the estimated delivery date as the actual one, chose
`customer_id` (one per order) as destination and freight as value. Missed the promised date.
So the "any dataset" claim failed on the first unseen file.

## After two general rules and a few synonyms
A column named estimated, expected or similar is never an actual date; a column with an id per row is
never a party or product. The mapping is then correct, and the SCMS, DataCo, superstore and ARCOS
mappings are unchanged. Olist is no longer unseen for the mapper.

## Engine result
| Disruption (middle dose) | Caught | False alarm | Cause named |
|---|---|---|---|
| supplier delays | 0.3 | 0.1 | 0.1 |
| destination delays | 0.8 | 0.05 | 0.75 |
| product delays | 0.2 | 0.0 | 0.1 |
| network wide delays | 1.0 | 0.6 | n/a |
| a supplier going quiet | 0.65 | 0.2 | n/a |

Catches destination delays, network wide delays. Sometimes catches a supplier going quiet. Cannot show it catches supplier delays, product delays. With nothing planted, the cause search alarms in 90% of past windows; on shuffled data, where every alarm is false, 63%.

## What this shows
The false alarm fix does not generalise: on shuffled data the search still alarms in
63% of windows, against about 10% on SCMS and DataCo. Cause not yet known.
Untested guess: late rates swing between the two months of a window.
Quantity stages skip because the file has no quantity column (one row per item).
