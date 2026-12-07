import json

import numpy as np
import pandas as pd
from test_spine import tiny

from engine import adapter, memory, pipeline, spine, trial
from engine.detect import Detector


def test_same_input_gives_same_certificate():
    tables = adapter.build(tiny(1500), adapter.propose(tiny(1500)))
    caps = spine.capabilities(tables)
    first = trial.certify(tables.flows, caps, {}, n=6)
    second = trial.certify(tables.flows, caps, {}, n=6)
    assert json.dumps(first, sort_keys=True) == json.dumps(second, sort_keys=True)
    assert first["verdict"]
    assert all("false_alarm" in cell for doses in first["pathogens"].values()
               for cell in doses.values() if cell["trials"])


def test_trials_are_gated():
    df = tiny()[["Seller", "Ship To", "Promised Date"]]
    tables = adapter.build(df, adapter.propose(df))
    cert = trial.certify(tables.flows, spine.capabilities(tables), {}, n=5)
    assert "delay disruptions" in cert["skipped"] and "demand surges" in cert["skipped"]


def test_no_observed_outcome_is_not_stored():
    bank: list = []
    assert not memory.remember(bank, {"window_end": "2020-01"}, 0, 0)
    assert bank == []
    assert memory.remember(bank, {"window_end": "2020-01", "excess": 0.2, "key": ["x"]}, 1, 4)
    assert bank[0]["outcome_rate"] == 0.25
    assert memory.recall(bank, 0.2, before="2019-01") is None


def test_pipeline_writes_contests(tmp_path):
    df = tiny(1500)
    report = pipeline.run(df, adapter.propose(df), tmp_path, "tiny", trials_per_cell=6)
    assert report["contests"]["cause_search"]["winner"] in trial.CANDIDATES
    assert (tmp_path / "certificate.json").exists()


def test_grades_need_enough_trials_and_a_clear_gap():
    assert trial.grade({"trials": 6, "caught": 1.0, "false_alarm": 0.0}) == "untested"
    assert trial.grade({"trials": 20, "caught": 0.9, "false_alarm": 0.05}) == "protected"
    assert trial.grade({"trials": 20, "caught": 0.55, "false_alarm": 0.05}) != "protected"
    assert trial.grade({"trials": 20, "caught": 0.3, "false_alarm": 0.2}) == "unproven"


def test_untestable_file_says_so():
    df = tiny()[["Ship To", "Promised Date"]]
    tables = adapter.build(df, adapter.propose(df))
    cert = trial.certify(tables.flows, spine.capabilities(tables), {}, n=5)
    assert cert["verdict"].startswith("Nothing could be tested")


def test_network_wide_rise_is_not_blamed_on_one_supplier():
    n = 2000
    flows = pd.DataFrame({"src": np.resize(["a", "b", "c", "d"], n), "dst": None, "product": None})
    prior, win = np.arange(1600), np.arange(1600, n)
    rng = np.random.default_rng(0)
    y = (rng.random(n) < 0.1).astype(float)
    det = Detector(flows)
    everywhere = y.copy()
    everywhere[win] = rng.random(len(win)) < 0.4  # every supplier alike
    assert det.search(win, prior, y, extra=everywhere) == []
    one = y.copy()
    one[win[flows.src.to_numpy()[win] == "b"]] = 1
    assert det.search(win, prior, y, extra=one)[0]["key"] == ["b"]


def test_noisy_detector_is_never_graded_protected():
    assert trial.grade({"trials": 20, "caught": 1.0, "false_alarm": 0.6}) == "partial"
    assert trial.grade({"trials": 20, "caught": 1.0, "false_alarm": 0.25}) == "protected"
