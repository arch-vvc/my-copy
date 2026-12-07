"""One call from a table to report.json, certificate.json and memory.json."""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np

from . import adapter, spine, trial


def _plain(value):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=_plain, ensure_ascii=False) + "\n")


def routing_contest(tables) -> dict:
    """Learned routing against the greedy rule, reusing the Stage 26 implementation."""
    import ir_stages

    nodes = tables.nodes.to_dict("records")
    edges = tables.edges.astype(object).where(tables.edges.notna(), "").to_dict("records")
    margins = []
    for seed in (42, 43, 44):
        result = ir_stages.policy_gradient_routing([], nodes, edges, seed=seed)
        if "avg_total_reward" not in result:
            return {"winner": "greedy rule", "reason": result.get("note")}
        reward = result["avg_total_reward"]
        margins.append(round(reward["pg"] - reward["risk_greedy"], 3))
    learned = min(margins) > 0
    return {"winner": "learned policy" if learned else "greedy rule", "reward_margin_over_greedy": margins,
            "rule": "the learned policy must beat greedy on all three seeds"}


def run(df, mapping, out: Path, source: str, trial_on=True, trials_per_cell=20, bank_from=None) -> dict:
    out = Path(out)
    tables = adapter.build(df, mapping)
    caps = spine.capabilities(tables)
    contests, config = {}, {}
    if trial_on and caps["HAS_DISRUPTIONS"]:
        contests["cause_search"] = trial.contest(trial.Arena(tables.flows), n=max(4, trials_per_cell // 2))
        config = trial.CANDIDATES[contests["cause_search"]["winner"]]
    report = {"source": source, "rows": len(tables.flows), "mapping": adapter.columns_of(mapping)}
    report.update(spine.run_stages(tables, config))
    bank = report.pop("memory")
    if trial_on:
        if caps["HAS_TOPOLOGY"]:
            contests["routing"] = routing_contest(tables)
        strains = json.loads(Path(bank_from).read_text()) if bank_from else bank
        dose = float(np.median([e["excess"] for e in strains])) if strains else None
        cert = trial.certify(tables.flows, caps, config, n=trials_per_cell, strain_dose=dose)
        report["contests"] = contests
        report["certificate"] = cert
        write_json(out / "certificate.json", cert)
    write_json(out / "memory.json", bank)
    write_json(out / "report.json", report)
    return report
