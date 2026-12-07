"""The spine: capabilities, the stage registry and the runner."""
from __future__ import annotations

from dataclasses import dataclass, field

from .adapter import Tables

COVERAGE = 0.30
PHASES = ["Sense", "Diagnose", "Respond", "Remember", "Prove"]
NEEDS_TEXT = {
    "HAS_TRANSACTIONS": "quantities",
    "HAS_PARTIES": "both a supplier and a destination column",
    "HAS_PRODUCT": "a product column",
    "HAS_TOPOLOGY": "three tiers: origin, supplier and destination",
    "HAS_DISRUPTIONS": "both a promised and an actual delivery date",
    "HAS_LEAD_TIMES": "both an order date and an actual delivery date",
    "HAS_VALUE": "a money value",
}
REGISTRY: list = []


def capabilities(tables: Tables) -> dict:
    f = tables.flows
    cover = lambda mask: bool(len(f)) and float(mask.mean()) >= COVERAGE
    parties = cover(f["src"].notna() & f["dst"].notna())
    return {
        "HAS_TRANSACTIONS": cover(f["qty"].notna()),
        "HAS_PARTIES": parties,
        "HAS_PRODUCT": cover(f["product"].notna()),
        "HAS_TOPOLOGY": parties and cover(f["origin"].notna()),
        "HAS_DISRUPTIONS": cover(f["late"].notna()),
        "HAS_LEAD_TIMES": cover(f["po_date"].notna() & f["actual_date"].notna()),
        "HAS_VALUE": cover(f["value"] > 0),
    }


@dataclass
class Context:
    tables: Tables
    caps: dict
    results: dict = field(default_factory=dict)
    config: dict = field(default_factory=dict)  # cause search chosen by the contest
    bank: list = field(default_factory=list)

    @property
    def flows(self):
        return self.tables.flows


def stage(name: str, phase: str, needs: tuple = ()):
    def register(fn):
        REGISTRY.append((name, phase, tuple(needs), fn))
        return fn
    return register


def run_stages(tables: Tables, config: dict | None = None) -> dict:
    from . import stages  # noqa: F401  (registers the stages)

    ctx = Context(tables, capabilities(tables), config=config or {})
    for name, phase, needs, fn in sorted(REGISTRY, key=lambda s: PHASES.index(s[1])):
        missing = [n for n in needs if not ctx.caps[n]]
        if missing:
            why = "needs " + " and ".join(NEEDS_TEXT[m] for m in missing)
            ctx.results[name] = {"phase": phase, "status": "skipped", "reason": why}
            continue
        try:
            out = fn(ctx)
        except Exception as exc:  # noqa: BLE001  (one broken stage must not hide the others)
            ctx.results[name] = {"phase": phase, "status": "failed", "reason": f"{type(exc).__name__}: {exc}"}
            continue
        status = "skipped" if "reason" in out else "ran"
        ctx.results[name] = {"phase": phase, "status": status, **out}
    return {"capabilities": ctx.caps, "stages": ctx.results, "memory": ctx.bank}
