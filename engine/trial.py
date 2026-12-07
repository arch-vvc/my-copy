"""Prove: plant known disruptions in a copy of the data, try to catch them blind, certify the result."""
from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from .detect import DIMS, Detector, month_index, network_alarm, quiet_alarm, window

LATE_DOSES = (0.15, 0.3, 0.5)
DROP_DOSES = (0.5, 0.8, 1.0)
SURGE_DOSES = (1.0, 2.0, 4.0)
MIN_TRIALS = 15
MAX_FALSE_ALARM = 0.25  # above this, a disruption is never graded protected
NAMES = {"src": "supplier delays", "dst": "destination delays", "product": "product delays",
         "all": "network wide delays", "silent": "a supplier going quiet", "surge": "demand surges"}
CANDIDATES = {
    "destination only": {"dims": ("dst",), "pairs": False, "rank": "excess"},
    "wide, most surplus": {"dims": DIMS, "pairs": True, "rank": "excess"},
    "wide, least expected": {"dims": DIMS, "pairs": True, "rank": "llr"},
    "singles, least expected": {"dims": DIMS, "pairs": False, "rank": "llr"},
}


def _rng(seed: int, *parts) -> np.random.Generator:
    return np.random.default_rng([seed, zlib.crc32("|".join(map(str, parts)).encode())])


class Arena:
    """Row arrays shared by every trial on one dataset."""

    def __init__(self, flows: pd.DataFrame):
        self.flows = flows
        self.months = month_index(flows)
        self.known = flows["late"].notna().to_numpy()
        self.y = flows["late"].fillna(0).to_numpy()
        self.values = {d: flows[d].fillna("(none)").astype(str).to_numpy() for d in DIMS}
        self.qty = flows["qty"].fillna(0).to_numpy()

    def ends(self, mask: np.ndarray) -> np.ndarray:
        """Window end months with at least 12 months of history before them."""
        present = np.unique(self.months[mask])
        return present[present >= present.min() + 14] if len(present) else present


def _summary(rows: list) -> dict:
    if not rows:
        return {"trials": 0}
    frame = pd.DataFrame(rows)
    out = {"trials": len(frame), "caught": round(float(frame.caught.mean()), 2),
           "false_alarm": round(float(frame.false.mean()), 2)}
    if "named" in frame:
        out["cause_named"] = round(float(frame.named.mean()), 2)
    if "days" in frame and frame.days.notna().any():
        out["median_days_to_alarm"] = int(frame.days.median())
    return out


def late_slice_trials(arena: Arena, det: Detector, dim: str, dose: float, n: int, seed: int, width=2) -> list:
    ends = arena.ends(arena.known)
    rng, rows = _rng(seed, dim, dose), []
    if not len(ends) or arena.flows[dim].isna().all():
        return rows
    for _ in range(n * 3):
        if len(rows) >= n:
            break
        end = int(rng.choice(ends))
        win, prior = window(arena.months, arena.known, end, width)
        if len(win) < 20 or len(prior) < 50:
            continue
        names, counts = np.unique(arena.values[dim][win], return_counts=True)
        names = names[(counts >= 10) & (names != "(none)")]
        if not len(names):
            continue
        target = rng.choice(names)
        slice_rows = arena.values[dim] == target
        infected = arena.y.copy()
        hit = win[slice_rows[win] & (arena.y[win] == 0)]
        infected[hit[rng.random(len(hit)) < dose]] = 1

        def covers(alarms, rows_at, mask=slice_rows):
            return any(a["mask"][mask[rows_at]].mean() > 0.5 for a in alarms if mask[rows_at].any())

        alarms = det.search(win, prior, arena.y, extra=infected)
        top = alarms[0] if alarms else None
        early_win, early_prior = window(arena.months, arena.known, end - width + 1, width)
        caught = covers(alarms, win)
        early = covers(det.search(early_win, early_prior, arena.y, extra=infected), early_win)
        rows.append({"caught": caught, "false": covers(det.search(win, prior, arena.y), win),
                     "named": bool(top and top["dims"] == [dim] and top["key"] == [str(target)]),
                     "days": 30 if early else 30 * width if caught else None})
    return rows


def network_trials(arena: Arena, dose: float, n: int, seed: int) -> list:
    ends, rng, rows = arena.ends(arena.known), _rng(seed, "all", dose), []
    for _ in range(n if len(ends) else 0):
        win, prior = window(arena.months, arena.known, int(rng.choice(ends)))
        if len(win) < 20 or len(prior) < 50:
            continue
        base = (arena.y[prior].sum() + 1) / (len(prior) + 2)
        late = int(arena.y[win].sum())
        planted = late + int(rng.binomial(len(win) - late, dose))
        size = len(win)
        alarm = lambda k, size=size, p=base: network_alarm(k, size, p)
        rows.append({"caught": alarm(planted), "false": alarm(late)})
    return rows


def silent_trials(arena: Arena, dose: float, n: int, seed: int) -> list:
    """Remove a share of one supplier's rows; alarm when the count is improbably low for its last year."""
    src = arena.values["src"]
    ends, rng, rows = arena.ends(src != "(none)"), _rng(seed, "silent", dose), []
    for _ in range(n * 3 if len(ends) else 0):
        if len(rows) >= n:
            break
        end = int(rng.choice(ends))
        year = (arena.months > end - 14) & (arena.months <= end - 2)
        names, counts = np.unique(src[year], return_counts=True)
        names = names[(counts >= 36) & (names != "(none)")]
        if not len(names):
            continue
        target = rng.choice(names)
        expected = (src[year] == target).sum() / 6
        seen = int(((src == target) & (arena.months > end - 2) & (arena.months <= end)).sum())
        left = int(rng.binomial(seen, 1 - dose))
        alarm = lambda k, mean=expected: quiet_alarm(k, mean)
        rows.append({"caught": alarm(left), "false": alarm(seen)})
    return rows


def surge_trials(arena: Arena, dose: float, n: int, seed: int) -> list:
    dst = arena.values["dst"]
    ends, rng, rows = arena.ends(dst != "(none)"), _rng(seed, "surge", dose), []
    totals = pd.Series(arena.qty).groupby([dst, arena.months]).sum()
    names = [k for k in totals.index.get_level_values(0).unique() if k != "(none)"]
    for _ in range(n * 3 if len(ends) and names else 0):
        if len(rows) >= n:
            break
        end, target = int(rng.choice(ends)), rng.choice(names)
        series = totals.loc[target]
        past = series[series.index <= end - 2]
        recent = series[(series.index > end - 2) & (series.index <= end)]
        if len(past) < 12 or recent.empty or past.std() == 0:
            continue
        alarm = lambda peak, p=past: bool((peak - p.mean()) / p.std() > 3)
        rows.append({"caught": alarm(recent.max() * (1 + dose)), "false": alarm(recent.max())})
    return rows


def contest(arena: Arena, n: int = 40, seed: int = 1) -> dict:
    """Choose the cause search on tuning seed `seed`; certification uses other seeds."""
    scores = {}
    for label, config in CANDIDATES.items():
        det = Detector(arena.flows, **config)
        parts = [_summary(late_slice_trials(arena, det, d, 0.3, n, seed)) for d in DIMS]
        parts = [p for p in parts if p["trials"]]
        if parts:
            scores[label] = {k: round(float(np.mean([p[k] for p in parts])), 3)
                             for k in ("caught", "cause_named", "false_alarm")}
    if not scores:
        return {"winner": "wide, least expected", "scores": {}}
    value = lambda k: scores[k]["cause_named"] + scores[k]["caught"] - scores[k]["false_alarm"]
    return {"winner": max(scores, key=value), "tuning_seed": seed, "scores": scores,
            "rule": "highest caught + cause named - false alarm at dose 0.3"}


def wilson(rate: float, n: int) -> tuple:
    """95% interval for a proportion."""
    z = 1.96
    centre = (rate + z * z / (2 * n)) / (1 + z * z / n)
    half = z * np.sqrt(rate * (1 - rate) / n + z * z / (4 * n * n)) / (1 + z * z / n)
    return float(centre - half), float(centre + half)


def grade(cell: dict) -> str:
    if cell["trials"] < MIN_TRIALS:
        return "untested"
    low = wilson(cell["caught"], cell["trials"])[0]
    gap = cell["caught"] - cell["false_alarm"]
    if cell["false_alarm"] <= MAX_FALSE_ALARM and low >= 0.5 and low > wilson(cell["false_alarm"], cell["trials"])[1]:
        return "protected"
    return "partial" if gap >= 0.25 and low > cell["false_alarm"] else "unproven"


def clean_alarm_rate(arena: Arena, det: Detector) -> float | None:
    """Share of untouched past windows in which the search raises anything at all."""
    fired = []
    for end in arena.ends(arena.known):
        win, prior = window(arena.months, arena.known, int(end))
        if len(win) >= 20 and len(prior) >= 50:
            fired.append(bool(det.search(win, prior, arena.y, max_alarms=1)))
    return round(float(np.mean(fired)), 2) if fired else None


def chance_alarm_rate(arena: Arena, det: Detector, seed: int = 2, repeats: int = 3) -> float | None:
    """The same share after late flags are shuffled within each month, so every alarm is false."""
    rng, real, rates = _rng(seed, "shuffle"), arena.y, []
    for _ in range(repeats):
        arena.y = real.copy()
        for month in np.unique(arena.months[arena.known]):
            rows = np.flatnonzero(arena.known & (arena.months == month))
            arena.y[rows] = rng.permutation(real[rows])
        rates.append(clean_alarm_rate(arena, det))
    arena.y = real
    return None if None in rates else round(float(np.mean(rates)), 2)


def certify(flows: pd.DataFrame, caps: dict, config: dict, n: int = 20, seed: int = 2,
            strain_dose: float | None = None) -> dict:
    arena = Arena(flows)
    pathogens, skipped = {}, {}
    if caps["HAS_DISRUPTIONS"]:
        det = Detector(flows, **config)
        for dim in DIMS:
            if flows[dim].notna().any():
                pathogens[dim] = {str(d): _summary(late_slice_trials(arena, det, dim, d, n, seed))
                                  for d in LATE_DOSES}
            else:
                skipped[NAMES[dim]] = "no column for it"
        pathogens["all"] = {str(d): _summary(network_trials(arena, d, n, seed)) for d in LATE_DOSES}
    else:
        skipped["delay disruptions"] = "needs both a promised and an actual delivery date"
    if caps["HAS_PARTIES"]:
        pathogens["silent"] = {str(d): _summary(silent_trials(arena, d, n, seed)) for d in DROP_DOSES}
    else:
        skipped[NAMES["silent"]] = "needs supplier and destination columns"
    if caps["HAS_PARTIES"] and caps["HAS_TRANSACTIONS"]:
        pathogens["surge"] = {str(d): _summary(surge_trials(arena, d, n, seed)) for d in SURGE_DOSES}
    else:
        skipped[NAMES["surge"]] = "needs destination and quantity columns"

    grades = {"protected": [], "partial": [], "unproven": [], "untested": []}
    for key, doses in pathogens.items():
        grades[grade(list(doses.values())[1])].append(NAMES[key])
    text = {"protected": "Catches", "partial": "Sometimes catches", "unproven": "Cannot show it catches",
            "untested": "Too few trials to judge"}
    verdict = ". ".join(f"{text[g]} {', '.join(v)}" for g, v in grades.items() if v)
    verdict = verdict + "." if verdict else "Nothing could be tested on this file: " + "; ".join(
        f"{k} {v}" for k, v in skipped.items()) + "."
    noise = chance = None
    if caps["HAS_DISRUPTIONS"]:
        det = Detector(flows, **config)
        noise, chance = clean_alarm_rate(arena, det), chance_alarm_rate(arena, det, seed)
        if noise is not None:
            verdict += (f" With nothing planted, the cause search alarms in {noise:.0%} of past windows; "
                        f"on shuffled data, where every alarm is false, {chance:.0%}.")
    cert = {"seed": seed, "trials_per_cell": n, "grading": "middle dose; protected needs the 95% lower bound of caught to be at least 0.5 and above "
            f"the upper bound of false alarm, with false alarm no more than {MAX_FALSE_ALARM:.0%}",
            "clean_window_alarm_rate": noise, "shuffled_alarm_rate": chance,
            "verdict": verdict, "grades": grades, "pathogens": {NAMES[k]: v for k, v in pathogens.items()},
            "skipped": skipped}
    if strain_dose and caps["HAS_DISRUPTIONS"]:
        det = Detector(flows, **config)
        cert["remembered_strain"] = {"dose": round(strain_dose, 3), **_summary(
            late_slice_trials(arena, det, "src", strain_dose, n, seed))} if flows["src"].notna().any() else None
    return cert
