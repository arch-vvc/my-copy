"""Cause search: which supplier, destination, product (or pair) explains a rise in late deliveries?"""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy.stats import binom, poisson

DIMS = ("src", "dst", "product")
ALPHA = 1e-3
PRIOR_ROWS = 30  # a short history is blended with this many rows at the network's usual rate
FREE_TESTS = 20  # beyond this many slices in a window, each one has to clear a stricter bar


def network_alarm(late: int, rows: int, usual_rate: float) -> bool:
    """Is the whole window later than history allows?"""
    return bool(rows and binom.sf(late - 1, rows, usual_rate) < ALPHA)


def quiet_alarm(seen: int, expected: float) -> bool:
    """Are a supplier's last 2 months improbably empty?"""
    return bool(poisson.cdf(seen, expected) < ALPHA)


class Detector:
    """Slice codes are computed once, so one search is a few bincounts.

    rank="excess" takes the slice with the most surplus late rows.
    rank="llr" takes the slice whose late rate is hardest to explain by its own history.
    A slice is judged against its own history, raised when everything outside the slice is
    later than usual too: a bad two months for the whole network is not that slice's fault.
    """

    def __init__(self, flows: pd.DataFrame, dims=DIMS, pairs=True, alpha=1e-3, min_n=8, rank="llr"):
        self.alpha, self.min_n, self.rank = alpha, min_n, rank
        usable = [d for d in dims if flows[d].notna().any()]
        self.slices = [(d,) for d in usable] + (list(combinations(usable, 2)) if pairs else [])
        filled = {d: flows[d].fillna("(none)").astype(str).to_numpy() for d in usable}
        self.codes, self.keys = [], []
        for s in self.slices:
            index = pd.MultiIndex.from_arrays([filled[d] for d in s])
            codes, keys = pd.factorize(index)
            self.codes.append(codes)
            self.keys.append(list(keys))

    def search(self, win: np.ndarray, prior: np.ndarray, y: np.ndarray, max_alarms=3, extra=None) -> list:
        """win and prior are row positions; y is the late flag for every row.
        extra, if given, is a second late array used for the window only (planted trials)."""
        y_win = (y if extra is None else extra)[win]
        base = (y[prior].sum() + 1) / (len(prior) + 2)
        stats, tests = [], 0
        for codes, keys in zip(self.codes, self.keys):
            size = len(keys)
            past_n = np.bincount(codes[prior], minlength=size)
            past_late = np.bincount(codes[prior], weights=y[prior], minlength=size)
            win_n = np.bincount(codes[win], minlength=size)
            win_late = np.bincount(codes[win], weights=y_win, minlength=size)
            rest = (y_win.sum() - win_late + 1) / (len(win) - win_n + 2)
            lift = np.maximum(1.0, rest / (1 - rest) * (1 - base) / base)  # odds ratio, never below 1
            p = (past_late + PRIOR_ROWS * base) / (past_n + PRIOR_ROWS)
            stats.append(np.clip(p * lift / (1 - p + p * lift), 1e-4, 1 - 1e-4))
            tests += int((win_n >= self.min_n).sum())
        cut = self.alpha * FREE_TESTS / max(tests, FREE_TESTS)
        left = np.ones(len(win), bool)
        alarms = []
        while len(alarms) < max_alarms:
            best = None
            for i, (codes, keys) in enumerate(zip(self.codes, self.keys)):
                c = codes[win][left]
                n = np.bincount(c, minlength=len(keys))
                late = np.bincount(c, weights=y_win[left], minlength=len(keys))
                p0 = stats[i]
                idx = np.flatnonzero((n >= self.min_n) & (late > n * p0))
                if not len(idx):
                    continue
                idx = idx[binom.sf(late[idx] - 1, n[idx], p0[idx]) < cut]
                if not len(idx):
                    continue
                if self.rank == "llr":
                    r = np.clip(late[idx] / n[idx], 1e-4, 1 - 1e-4)
                    score = n[idx] * (r * np.log(r / p0[idx]) + (1 - r) * np.log((1 - r) / (1 - p0[idx])))
                else:
                    score = late[idx] - n[idx] * p0[idx]
                j = int(np.argmax(score))
                if best is None or score[j] > best[0]:
                    k = int(idx[j])
                    best = (float(score[j]), i, k, int(n[k]), int(late[k]), float(p0[k]))
            if best is None:
                break
            _, i, k, n, late, p0 = best
            mask = self.codes[i][win] == k
            alarms.append({"dims": list(self.slices[i]), "key": [str(v) for v in self.keys[i][k]],
                           "n": n, "late": late, "usual_rate": round(p0, 4), "mask": mask})
            left &= ~mask
        return alarms


def month_index(flows: pd.DataFrame) -> np.ndarray:
    return (flows["date"].dt.year * 12 + flows["date"].dt.month - 1).to_numpy()


def window(months: np.ndarray, known: np.ndarray, end: int, width=2):
    """Row positions in the `width` months ending at `end`, and everything before them."""
    win = np.flatnonzero(known & (months > end - width) & (months <= end))
    prior = np.flatnonzero(known & (months <= end - width))
    return win, prior


def label(month: int) -> str:
    return f"{month // 12}-{month % 12 + 1:02d}"
