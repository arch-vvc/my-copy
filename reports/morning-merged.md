# Engine build, 8 December 2026

Branch `night/overnight-2026-12-08`, based on `my-copy` main. `origin` is untouched. Pushed to `my-copy`.

## What changed
- `engine/`: any CSV to four tables, 13 small stages, vaccine trial and certificate, rule contests, memory bank.
- `engine_app.py`: Upload, Certificate, Disruptions, Response, Live.
- README and `app.py` state each dataset's origin.

## Numbers
- SCMS runs in about 4 s, DataCo in about 14 s. No stage failed. 59 tests pass; ruff passes on the new code.
- Transfer check: PASS on both. Kendall tau 0.55 [0.33, 0.75] on SCMS and 0.45 [0.13, 0.75] on DataCo.
  The interval is optimistic because settings are not independent.
- Four documented SCMS events behaved as expected, but a random country and span counts as caught 48% of
  the time, so this is weak evidence.
- False alarms cut. A slice is now judged against its history raised by how late everything else is,
  with a stricter bar when many slices are tested. On shuffled data, where every alarm is false
  (seeds 3 and 4, 'singles' rule): SCMS 38% to 11%, DataCo 16% to 7%. Cost: SCMS catch rate at 30%
  added late rows 0.67 to 0.58; DataCo unchanged at 0.71.
- Untouched past windows still alarm in 55% (SCMS) and 22% (DataCo); only 11% and 10% would by chance.
- SCMS destination delays dropped from 'Catches' to 'Sometimes catches'.
- On the superstore file, which has no supplier or promised date, nothing can be certified.
- Cause naming (`naming.md`): large gains on DataCo; on SCMS 0.33 to 0.38.

## Latest (later on 8 December)
These replace the false alarm and naming figures above.
- Third dataset tested, see `third-dataset.md`. Short histories now blended with 30 rows of the usual rate.
- Windows alarming: SCMS 49% (6% by chance), DataCo 13% (6%), Olist 100% (20%).
- Transfer check still passes: SCMS 0.60 [0.36, 0.79]; DataCo 0.36 [0.04, 0.68], weaker than before.
- SCMS cause naming 0.35. 61 tests pass.

## Caveats
- SCMS slice level false alarm rates remain high: up to 0.25 for slice delays on seeds 3 and 4.
- The certificate page now opens with a one table scorecard.
- SCMS destination naming is 0.38 against 0.40 for the destination only rule. Target not met.
- DataCo demand surges have too few trials to grade, and its memory bank is empty (no real alarms to remember).
- The learned router beat greedy on three seeds on SCMS by about 2%. No significance test.
- Inventory transfer suggests where to ask; no dataset holds stock levels.
- On DataCo, 'supplier' is the Department Name column and 'destination' is one of five markets.
- The column mapper was written while looking at SCMS and DataCo. The only unseen file tested is a made up one.
- The LSTM was not ported into the engine as a challenger. It remains only in the old pipeline.
- Anomaly detection has no rule contest yet.

## Commands
```bash
streamlit run engine_app.py
```
```bash
myenv/bin/python -m engine.evaluate
```

## Decisions
1. Paper changes are parked (Bob, 8 December).
2. Test on a third real dataset the mapper has never seen? Recommended: yes, before any demo.
