"""Held out evidence: naming table, trial-to-reality transfer check and documented events.

    python -m engine.evaluate
"""
from __future__ import annotations

from itertools import product
from pathlib import Path

import numpy as np
from scipy.stats import kendalltau

from . import adapter, trial
from .detect import DIMS, Detector, network_alarm, window

ROOT = Path(__file__).resolve().parent.parent
DATASETS = {"SCMS": "SCMS_Delivery_History_Dataset.csv", "DataCo": "DataCoSupplyChainDataset.csv"}
EVENTS = [  # label, country, first and last window end, expected
    ("Haiti earthquake", "Haiti", "2010-01", "2010-12", "caught"),
    ("Cote d'Ivoire crisis", "Côte d'Ivoire", "2010-12", "2011-08", "caught"),
    ("South Africa strikes", "South Africa", "2010-05", "2011-02", "caught"),
    ("Eyjafjallajokull ash cloud", None, "2010-04", "2010-05", "missed"),
]


def load(name):
    df = adapter.read_csv(ROOT / "data" / "raw" / DATASETS[name])
    return adapter.build(df, adapter.propose(df)).flows


def naming(arena, config, seeds=(3, 4), n=20):
    det = Detector(arena.flows, **config)
    out = {}
    for dim in DIMS:
        rows = [r for s in seeds for r in trial.late_slice_trials(arena, det, dim, 0.3, n, s)]
        out[dim] = {k: float(np.mean([r[k] for r in rows])) for k in ("caught", "named", "false")}
    return out


def real_lift(arena, det, width):
    """Late rate next month in the slices alarmed now, over the month's average. Real labels only."""
    months, hits, expected = arena.months, 0.0, 0.0
    for end in np.unique(months[arena.known])[12:-1]:
        win, prior = window(months, arena.known, int(end), width)
        nxt = np.flatnonzero(arena.known & (months == end + 1))
        if len(win) < 20 or len(nxt) < 20 or len(prior) < 50:
            continue
        target = np.zeros(len(nxt), bool)
        for a in det.search(win, prior, arena.y):
            mask = np.ones(len(nxt), bool)
            for d, k in zip(a["dims"], a["key"]):
                mask &= arena.values[d][nxt] == k
            target |= mask
        hits += arena.y[nxt][target].sum()
        expected += arena.y[nxt].mean() * target.sum()
    return hits / expected if expected else float("nan")


def transfer(arena, n=25, boots=2000):
    rows = []
    for alpha, width, dims in product((1e-2, 1e-3, 1e-5), (1, 2, 3), (("dst",), DIMS)):
        det = Detector(arena.flows, dims=dims, pairs=len(dims) > 1, alpha=alpha)
        gain = []
        for d in DIMS:
            t = trial.late_slice_trials(arena, det, d, 0.3, n, 7, width)
            gain.append(np.mean([r["caught"] for r in t]) - np.mean([r["false"] for r in t]))
        rows.append((float(np.mean(gain)), float(real_lift(arena, det, width))))
    data = np.array([r for r in rows if np.isfinite(r).all()])
    tau = kendalltau(data[:, 0], data[:, 1]).statistic
    rng = np.random.default_rng(0)
    samples = [kendalltau(*data[rng.integers(0, len(data), len(data))].T).statistic for _ in range(boots)]
    low, high = np.nanpercentile(samples, [2.5, 97.5])
    return len(data), float(tau), float(low), float(high)


def events(arena, config):
    det, out = Detector(arena.flows, **config), []
    index = lambda text: int(text[:4]) * 12 + int(text[5:]) - 1
    for name, country, first, last, expected in EVENTS:
        caught = False
        for end in range(index(first), index(last) + 1):
            win, prior = window(arena.months, arena.known, end)
            if len(win) < 20:
                continue
            if country is None:
                base = arena.y[prior].mean()
                caught |= network_alarm(int(arena.y[win].sum()), len(win), base)
            else:
                hit = arena.values["dst"][win] == country
                caught |= any(a["mask"][hit].mean() > 0.5 for a in det.search(win, prior, arena.y) if hit.any())
        out.append((name, expected, "caught" if caught else "missed"))
    return out


def chance(arena, config, draws=200):
    """How often a random country and random 9 month span counts as caught."""
    det, rng = Detector(arena.flows, **config), np.random.default_rng(0)
    names, counts = np.unique(arena.values["dst"], return_counts=True)
    names, ends, hits = names[counts >= 300], arena.ends(arena.known), 0
    for _ in range(draws):
        country, first = rng.choice(names), int(rng.choice(ends[:-8]))
        for end in range(first, first + 9):
            win, prior = window(arena.months, arena.known, end)
            hit = arena.values["dst"][win] == country
            if len(win) >= 20 and hit.any() and any(
                    a["mask"][hit].mean() > 0.5 for a in det.search(win, prior, arena.y)):
                hits += 1
                break
    return hits / draws


def main():
    names = ["# Cause naming on held out seeds (3 and 4), 30% added late rows, 20 trials per seed", ""]
    check = ["# Does the vaccine trial predict real performance?", ""]
    for name in DATASETS:
        arena = trial.Arena(load(name))
        chosen = trial.contest(arena, n=10)["winner"]
        names += [f"## {name} (contest winner on tuning seed 1: {chosen})", "",
                  "| Search | Disruption | Caught | Cause named | False alarm |", "|---|---|---|---|---|"]
        for label in ("destination only", "wide, most surplus", chosen):
            for dim, s in naming(arena, trial.CANDIDATES[label]).items():
                names.append(f"| {label} | {trial.NAMES[dim]} | {s['caught']:.2f} | {s['named']:.2f} "
                             f"| {s['false']:.2f} |")
        names.append("")
        count, tau, low, high = transfer(arena)
        verdict = "PASS" if low > 0 else "FAIL"
        check += [f"## {name}: {verdict}", "",
                  (f"Kendall tau between trial score and real next month lift over {count} detector settings: "
                  f"{tau:.2f}, bootstrap 95% interval [{low:.2f}, {high:.2f}]. Pass needs the interval above 0."),
                  ""]
        if name == "SCMS":
            check += ["### Documented events", "", "| Event | Expected | Got |", "|---|---|---|"]
            check += [f"| {a} | {b} | {c} |" for a, b, c in events(arena, trial.CANDIDATES[chosen])]
            rate = chance(arena, trial.CANDIDATES[chosen])
            check += ["", (f"By chance, a random large country over a random 9 months counts as caught {rate:.0%} of the "
                      "time, so these three hits are weak evidence."), ""]
    names += ["Target from the queue: match or beat both other searches on every disruption type.",
              "Read the tables above row by row; where the winner is behind, the target is not met."]
    check += ["Caveats: the settings are not independent, so the bootstrap interval is optimistic. The event",
              "windows come from the old pipeline's documented list. With four events this is an illustration."]
    (ROOT / "reports" / "naming.md").write_text("\n".join(names) + "\n")
    (ROOT / "reports" / "transfer-check.md").write_text("\n".join(check) + "\n")
    print("\n".join(names + check))


if __name__ == "__main__":
    main()
