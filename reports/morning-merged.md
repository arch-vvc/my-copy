# Engine build, 8 December 2026

Branch `night/overnight-2026-12-08`, based on `my-copy` main. `origin` is untouched. Pushed to `my-copy`.

## What changed
- `engine/`: any CSV to four tables, 13 small stages, vaccine trial and certificate, rule contests, memory bank.
- `engine_app.py`: Upload, Certificate, Disruptions, Response, Live.
- README and `app.py` state each dataset's origin.

## Numbers
- SCMS runs in about 4 s, DataCo in about 14 s. No stage failed. 58 tests pass; ruff passes on the new code.
- Transfer check: PASS on both. Kendall tau 0.52 [0.26, 0.75] on SCMS and 0.39 [0.01, 0.68] on DataCo.
  The DataCo interval barely clears 0, and the interval is optimistic because settings are not independent.
- Four documented SCMS events behaved as expected, but a random country and span counts as caught 52% of
  the time, so this is weak evidence.
- With nothing planted, the cause search alarms in 61% of SCMS windows and 26% of DataCo windows.
  This is the biggest open weakness.
- On the superstore file, which has no supplier or promised date, nothing can be certified.
- Cause naming (`naming.md`): large gains on DataCo; on SCMS still only 0.33 to 0.38.

## Caveats
- SCMS slice level false alarm rates are high: up to 0.30 for slice delays and 0.40 for network wide delays.
- SCMS destination naming is 0.38 against 0.42 for the destination only rule. Target not met.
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
