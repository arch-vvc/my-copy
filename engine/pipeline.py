"""One call from a table to report.json."""
from __future__ import annotations

import json
from pathlib import Path

from . import adapter, spine


def _plain(value):
    if hasattr(value, "item"):
        return value.item()
    if hasattr(value, "isoformat"):
        return value.isoformat()
    return str(value)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, default=_plain, ensure_ascii=False) + "\n")


def run(df, mapping, out: Path, source: str, trial=True, trials_per_cell=20) -> dict:
    tables = adapter.build(df, mapping)
    report = {"source": source, "rows": len(tables.flows), "mapping": adapter.columns_of(mapping)}
    report.update(spine.run_stages(tables))
    write_json(Path(out) / "report.json", report)
    return report
