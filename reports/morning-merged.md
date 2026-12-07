# Engine build, 8 December 2026

Branch `night/overnight-2026-12-08`, based on `my-copy` main. `origin` is untouched. Not pushed.

## What changed
- `engine/`: any CSV to four tables, 13 small stages, vaccine trial and certificate, rule contests, memory bank.
- `engine_app.py`: Upload, Certificate, Disruptions, Response, Live.
- README and `app.py` state each dataset's origin; `reports/paper-fixes.md` lists affected paper sentences.

## Numbers
- SCMS runs in about 4 s, DataCo in about 14 s. No stage failed. 53 tests pass; ruff passes on the new code.
- Transfer check: PASS on both. Kendall tau 0.52 [0.26, 0.75] on SCMS and 0.39 [0.01, 0.68] on DataCo.
  The DataCo interval barely clears 0, and the interval is optimistic because settings are not independent.
- Four documented SCMS events behaved as expected (three caught, ash cloud missed).
- Cause naming (`naming.md`): large gains on DataCo; on SCMS still only 0.33 to 0.38.

## Caveats
- SCMS false alarm rates are high: up to 0.30 for slice delays and 0.40 for network wide delays.
- SCMS destination naming is 0.38 against 0.42 for the destination only rule. Target not met.
- DataCo demand surge cells have only 4 to 8 trials, and its memory bank is empty (no real alarms to remember).
- The learned router beat greedy on three seeds on SCMS by about 2%. No significance test.
- Inventory transfer suggests where to ask; no dataset holds stock levels.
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
1. Push to `my-copy` (public) as is, or leave out `reports/paper-fixes.md`? Recommended: leave it out.
2. Test on a third real dataset the mapper has never seen? Recommended: yes, before any demo.
