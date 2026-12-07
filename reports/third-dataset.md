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

## Why it raised false alarms, and the fix
A seller with a short clean history was expected to be almost never late (under 2%), so an ordinary bad
month looked impossible. A short history is now blended with 30 rows at the network's usual rate
(chosen on seed 1 from 2, 10, 30, 100).

Shuffled data alarm share on seeds 3 and 4, before to after: Olist 63% to 30%, DataCo 10% to 1%,
SCMS 8% to 5%. Catch and naming rates at 30% added late rows barely moved.

## Engine result now (certificate seed 2)
| Disruption (middle dose) | Caught | False alarm | Cause named |
|---|---|---|---|
| supplier delays | 0.25 | 0.10 | 0.10 |
| destination delays | 0.80 | 0.10 | 0.75 |
| product delays | 0.20 | 0.00 | 0.05 |
| network wide delays | 1.00 | 0.60 | n/a |
| a supplier going quiet | 0.65 | 0.20 | n/a |

## Still open
- Shuffled alarms are lower but not low on Olist (20% to 30%, depending on the seed).
- Every untouched past window raises something. With about 3,000 sellers some may be real; unchecked.
- The network wide alarm itself still fires on 60% of untouched windows. Only its grade was fixed: no
  disruption is graded protected with a false alarm rate above 25%.
- Quantity stages skip because the file has no quantity column (one row per item).
