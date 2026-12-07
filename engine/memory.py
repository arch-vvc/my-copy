"""Remember: past alarms together with what was later observed. Never the system's own estimate."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .detect import Detector, label, month_index, window

MIN_OUTCOME_ROWS = 3


def remember(bank: list, episode: dict, outcome_late: int, outcome_rows: int) -> bool:
    """Store an episode only with an observed outcome."""
    if outcome_rows < MIN_OUTCOME_ROWS:
        return False
    bank.append({**episode, "outcome_rate": round(outcome_late / outcome_rows, 4),
                 "outcome_rows": int(outcome_rows)})
    return True


def build_bank(flows: pd.DataFrame, config: dict, step: int = 2) -> list:
    months = month_index(flows)
    known = flows["late"].notna().to_numpy()
    y = flows["late"].fillna(0).to_numpy()
    det = Detector(flows, **config)
    bank: list = []
    if not known.any():
        return bank
    first, last = months[known].min() + 14, months[known].max()
    for end in range(first, last - step + 1, step):
        win, prior = window(months, known, end)
        if len(win) < 20 or len(prior) < 100:
            continue
        after = np.flatnonzero(known & (months > end) & (months <= end + step))
        for alarm in det.search(win, prior, y):
            mask = np.ones(len(after), bool)
            for dim, key in zip(alarm["dims"], alarm["key"]):
                mask &= flows[dim].iloc[after].fillna("(none)").to_numpy() == key
            rate = alarm["late"] / alarm["n"]
            episode = {"window_end": label(end), "dims": alarm["dims"], "key": alarm["key"],
                       "rate": round(rate, 4), "excess": round(rate - alarm["usual_rate"], 4)}
            remember(bank, episode, int(y[after[mask]].sum()), int(mask.sum()))
    return bank


def recall(bank: list, excess: float, before: str, k: int = 5) -> dict | None:
    past = [e for e in bank if e["window_end"] < before]
    if not past:
        return None
    near = sorted(past, key=lambda e: abs(e["excess"] - excess))[:k]
    return {"similar_episodes": len(near),
            "late_rate_that_followed": round(float(np.mean([e["outcome_rate"] for e in near])), 3),
            "examples": [f"{' and '.join(e['key'])} ({e['window_end']})" for e in near[:3]]}
