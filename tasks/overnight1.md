# Overnight queue, phase 1: one engine for any dataset

<!-- First queue for this project. Standing rules are in docs/OVERNIGHT_PROMPT.md. -->

Overrides to docs/OVERNIGHT_PROMPT.md for this phase:
- Step 0 only confirms the datasets exist and tests pass, then writes a fresh `reports/overnight-state.md` with the start date and clock time. There is no database.
- Skip the council stage.
- End with ALL_DONE when every task is done or parked.
- Keep ONE merged report: `reports/morning-merged.md`.
- No new packages. Never send email or run `--send`. Never read or touch `.env`.
- Never push or merge to main.
- Tests: `myenv/bin/python -m pytest tests/ -q`. Lint (new code only): `ruff check engine tests/engine`.

Decisions by Bob (2026-12-08), do not re ask:
- Stay dataset independent. Drug shortage prediction is not the core.
- Keep many small stages, grouped as Understand, Sense, Diagnose, Respond, Remember, Prove.
- Build on the my-copy repo (`mine` remote). `origin` stays untouched as the comparison.
- The headline feature is the vaccine trial and protection certificate.
- PPO and LSTM stay as challengers; they are used only where they beat a simple rule.

New code lives in `engine/` with tests in `tests/engine/`. The four tables are those in `src/ir_schema.py` (nodes, edges, flows, events).

Real datasets for testing: `data/raw/SCMS_Delivery_History_Dataset.csv` and `data/raw/DataCoSupplyChainDataset.csv`.

Order: T0, T1, T2, T3, T4, T5, T6, T7. Start no new task more than 30 hours after the first session started; then go to T7.

## T0: Describe the data correctly
Goal: README.md and the app state each dataset's origin. `data/raw/arcos_sampled_50k.csv` is produced by `src/generate_arcos.py` in ARCOS format, not DEA records. `data/supplementary/disruption_processed.csv` is not observed data from a known source. Remove or reword every claim that either is real. Do not edit the PDF; list its affected sentences in `reports/paper-fixes.md`.
Done when: `grep -rniE "real ARCOS|real NETWORK|DEA .*records" README.md app.py` returns nothing false; paper-fixes.md exists; pytest passes.
Files: README.md, app.py, reports/paper-fixes.md

## T1: Spine with a universal adapter
Goal: `engine/` loads any CSV, proposes a column mapping to the four tables (reuse the ideas in `src/auto_onboard.py`, extended to scheduled date, actual date, order date, value, product), takes confirmation from a mapping file or a flag `--yes`, builds the tables and lists which stages can run and why others cannot. Stages are small functions that declare required capabilities and read only the four tables. Command: `myenv/bin/python -m engine run <csv> [--map file] [--yes]`, writing `output/engine/<name>/report.json`. Unreadable file, no date column and unknown columns give a clear message, not a traceback.
Done when: SCMS and DataCo both load with no dataset specific code; their capabilities match `output/ir/*/manifest.json` or each difference is explained in the state file; tests cover a tiny CSV, missing columns and a bad file; pytest and ruff pass.
Files: engine/, tests/engine/

## T2: Move the stages onto the spine
Goal: Port Sense (anomalies, late deliveries, demand surges, silent suppliers), Diagnose (network risk, single supplier dependence, cascade impact) and Respond (reroute, backup supplier, inventory transfer, safety stock) as stages. Backup supplier scoring must not rank a riskier supplier above a safer one with equal or better capacity, and volume alone must not outweigh high risk.
Done when: on SCMS and DataCo every stage is either run or skipped with a reason in report.json; a test shows the riskiest candidate is not chosen when a safer capable one exists; pytest and ruff pass.
Files: engine/, tests/engine/

## T3: Vaccine trial and protection certificate
Goal: Plant known disruptions into a copy of the tables (extra lateness on a supplier, destination, product or everything; silent drop; volume surge) at several doses, each with an unplanted placebo window. Run Sense and Diagnose blind. Score detected, days to alarm, cause named correctly, false alarms. Write `certificate.json` and a one line verdict. Capability gating decides which trials run. Also run the transfer check: the trial ranking of detector settings against their ranking on real late deliveries, walk forward, with a bootstrap interval for Kendall tau; and the four documented SCMS events (Haiti, Cote d'Ivoire and South Africa expected caught, Eyjafjallajokull expected missed).
Done when: the same input and seed give an identical certificate; placebo false alarm rates are reported; `reports/transfer-check.md` holds both checks with the real outcome, pass or fail; pytest and ruff pass.
Files: engine/, tests/engine/, reports/transfer-check.md

## T4: Better cause naming, rule contest, memory bank
Goal: (a) Root cause search over supplier, destination, product and pairs. Tune on one set of seeds and report on different seeds. Today SCMS destination shocks at dose 0.3 are named 0.25 by the wide search against 0.53 by the destination only detector; the target is to match or beat both per type. (b) Each stage runs against a simple baseline and the report marks the winner, which is the one used; include PPO against greedy. (c) Memory bank storing real past disruptions with their observed outcome only. Never store the system's own estimate as an outcome.
Done when: held out table of naming rates before and after in `reports/naming.md`; a test shows an event with no observed outcome is not stored as one; contest results appear in report.json; pytest and ruff pass.
Files: engine/, tests/engine/, reports/naming.md

## T5: The app and live view
Goal: `engine_app.py` (Streamlit) with pages Upload, Certificate, Disruptions, Response and Live. Upload shows the proposed mapping for confirmation. Every warning shows the rows and numbers behind it and the dataset's name and source. Live replays the dataset's flows in date order through the same stages. Leave `app.py` in place.
Done when: a Streamlit AppTest loads every page for a small fixture and for SCMS without exceptions; a CSV not used anywhere in development (make one in tests with unusual column names) goes from upload to verdict in a test; pytest and ruff pass.
Files: engine_app.py, engine/, tests/engine/, README.md

## T6: Check and tidy
Goal: Run the whole engine on SCMS and DataCo from a clean output folder, fix what breaks, document the commands in README.md.
Done when: both runs finish, timings are recorded, pytest and ruff pass.
Files: engine/, tests/engine/, README.md

## T7: Merged report and pull request
Goal: `reports/morning-merged.md`: what changed, numbers with caveats, parked tasks and why, commands for Bob, at most 7 decisions, none already answered above. Then scan for secrets with `git grep`, commit, run `git push mine night/overnight-2026-12-08`, and open or update a PR with `gh pr create --repo arch-vvc/my-copy --base main --head night/overnight-2026-12-08`. If blocked, put the commands in the report.
Done when: report exists and is committed; the PR link or the blocked command is in it.
Files: reports/
