"""Understand: any CSV -> proposed column mapping -> the four tables."""
from __future__ import annotations

import re
import warnings
from dataclasses import dataclass
from difflib import SequenceMatcher
from pathlib import Path

import pandas as pd

SYNONYMS = {
    "date": ["order date", "transaction date", "date", "invoice date", "purchase date", "timestamp",
             "txn date", "order date dateorders", "scheduled delivery date"],
    "origin": ["manufacturing site", "factory", "plant", "origin", "production site", "mill"],
    "src": ["vendor", "supplier", "distributor", "reporter name", "wholesaler", "seller", "vendor name",
            "supplier name", "department name", "source", "warehouse"],
    "dst": ["country", "destination", "customer", "buyer", "retailer", "market", "buyer name", "store",
            "ship to", "consignee", "client"],
    "product": ["molecule test type", "product", "item", "sku", "product name", "material", "drug name",
                "category name", "commodity", "part number"],
    "qty": ["line item quantity", "order item quantity", "quantity", "qty", "units", "volume", "order qty"],
    "value": ["line item value", "order item total", "sales", "value", "amount", "revenue", "total price", "price"],
    "scheduled_date": ["scheduled delivery date", "scheduled date", "promised date", "due date",
                       "expected delivery date", "eta", "required date",
                       "estimated delivery date", "committed date", "planned delivery date"],
    "actual_date": ["delivered to client date", "actual delivery date", "delivery date", "received date",
                    "arrival date", "shipping date dateorders", "delivered date", "ship date",
                    "delivered customer date"],
    "po_date": ["po sent to vendor date", "po date", "purchase order date", "order placed date"],
    "scheduled_days": ["days for shipment scheduled", "scheduled days", "promised lead time"],
    "actual_days": ["days for shipping real", "actual days", "actual lead time"],
}
DATE_ROLES = {"date", "scheduled_date", "actual_date", "po_date"}
NUMBER_ROLES = {"qty", "value", "scheduled_days", "actual_days"}
PLAN_WORDS = {"estimated", "expected", "scheduled", "promised", "planned", "committed", "due", "eta", "required"}


class AdapterError(ValueError):
    """A problem with the user's file, worded for the user."""


@dataclass
class Tables:
    nodes: pd.DataFrame
    edges: pd.DataFrame
    flows: pd.DataFrame
    events: pd.DataFrame


def read_csv(path) -> pd.DataFrame:
    if not (hasattr(path, "read") or Path(path).is_file()):
        raise AdapterError(f"No file at {path}")
    for encoding in ("utf-8", "latin-1"):
        try:
            if hasattr(path, "seek"):
                path.seek(0)
            df = pd.read_csv(path, encoding=encoding, low_memory=False)
            if df.shape[1] == 1 and re.search(r"[;|\t]", str(df.columns[0])):
                if hasattr(path, "seek"):
                    path.seek(0)
                df = pd.read_csv(path, sep=None, engine="python", encoding=encoding)
            break
        except UnicodeDecodeError:
            continue
        except Exception as exc:
            raise AdapterError(f"Could not read this as a table: {exc}") from exc
    else:
        raise AdapterError("Could not decode this file as text")
    if df.shape[1] < 2 or df.empty:
        raise AdapterError("This file needs a header row, at least two columns and some rows")
    return df


def parse_dates(series: pd.Series) -> pd.Series:
    if pd.api.types.is_numeric_dtype(series):
        return pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    unique = pd.Series(series.dropna().unique())
    text = unique.astype(str)
    # Decide day or month first once per column, never row by row.
    parts = text.str.extract(r"^\s*(\d{1,2})[/.\-](\d{1,2})[/.\-]\d{2,4}").astype(float)
    day_first = bool((parts[0] > 12).sum() > (parts[1] > 12).sum())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        parsed = pd.to_datetime(text, format="mixed", dayfirst=day_first, errors="coerce")
    if parts.notna().all(axis=1).any():
        wrong = parts[1 if day_first else 0] > 12  # contradicts the chosen order
        parsed = parsed.mask(wrong)
    parsed = parsed.where(parsed.dt.year.between(1970, 2100))
    return pd.to_datetime(series.map(dict(zip(unique, parsed))), errors="coerce")


def parse_numbers(series: pd.Series) -> pd.Series:
    text = series.astype(str).str.replace(r"(?i)^\s*(?:[£$€₹¥]|usd|gbp|eur|inr|rs\.?)\s*|[,\s]", "", regex=True)
    return pd.to_numeric(text, errors="coerce")


def _clean(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", str(name).lower()).strip()


def _name_score(column: str, role: str) -> float:
    col, best = _clean(column), 0.0
    for rank, synonym in enumerate(SYNONYMS[role]):
        if col == synonym:
            score = 1.0 - rank * 0.005
        elif synonym != "date" and f" {synonym} " in f" {col} ":
            score = 0.80 - rank * 0.005
        else:
            score = 0.0 if synonym == "date" else SequenceMatcher(None, col, synonym).ratio() * 0.75
        best = max(best, score)
    return best


def _fits(series: pd.Series, role: str) -> bool:
    sample = series.dropna().head(500)
    if sample.empty:
        return False
    if role == "actual_date" and PLAN_WORDS & set(_clean(series.name).split()):  # a plan is not an outcome
        return False
    if role in DATE_ROLES:
        return parse_dates(sample).notna().mean() >= 0.2
    if role in NUMBER_ROLES:
        return parse_numbers(sample).notna().mean() >= 0.5
    if series.nunique() < 2:  # a constant column cannot tell parties or products apart
        return False
    if len(series) >= 100 and series.nunique() > len(series) / 2:  # an id per row names nobody twice
        return False
    return not pd.api.types.is_float_dtype(sample) and parse_dates(sample).notna().mean() < 0.5


def propose(df: pd.DataFrame) -> dict:
    """{role: {"column": name, "confidence": 0..1}}. A column is used once."""
    scored = sorted(((_name_score(c, r), r, c) for r in SYNONYMS for c in df.columns), key=lambda t: -t[0])
    mapping, used, fits = {}, set(), {}
    for score, role, column in scored:
        if score < 0.62 or role in mapping or column in used:
            continue
        if fits.setdefault((role, column), _fits(df[column], role)):
            mapping[role] = {"column": column, "confidence": round(score, 2)}
            used.add(column)
    return mapping


def columns_of(mapping: dict) -> dict:
    return {role: (v["column"] if isinstance(v, dict) else v) for role, v in mapping.items() if v}


def build(df: pd.DataFrame, mapping: dict) -> Tables:
    cols = columns_of(mapping)
    unknown = sorted(set(cols) - set(SYNONYMS))
    if unknown:
        raise AdapterError(f"Unknown role(s) in mapping: {', '.join(unknown)}")
    absent = sorted(c for c in cols.values() if c not in df.columns)
    if absent:
        raise AdapterError(f"Mapped column(s) not in the file: {', '.join(absent)}")

    flows = pd.DataFrame(index=df.index)
    for role in ("origin", "src", "dst", "product"):
        flows[role] = df[cols[role]].astype("string").str.strip() if role in cols else pd.NA
    for role in ("qty", "value", "scheduled_days", "actual_days"):
        flows[role] = parse_numbers(df[cols[role]]) if role in cols else float("nan")
    for role in ("date", "scheduled_date", "actual_date", "po_date"):
        flows[role] = parse_dates(df[cols[role]]) if role in cols else pd.NaT

    # Durations count from the order date, which then also serves as the PO date.
    for days, target in (("scheduled_days", "scheduled_date"), ("actual_days", "actual_date")):
        if target not in cols and days in cols:
            flows[target] = flows["date"] + pd.to_timedelta(flows[days], unit="D")
    if "po_date" not in cols and ("actual_days" in cols or "order" in cols.get("date", "").lower()):
        flows["po_date"] = flows["date"]
    for fallback in ("scheduled_date", "actual_date", "po_date"):
        # the anchor date: the mapped one, else the promised date, else what exists
        flows["date"] = flows["date"].fillna(flows[fallback])
    if flows["date"].notna().sum() == 0:
        raise AdapterError("No usable date column. Map one of date, scheduled_date or actual_date")

    flows = flows.drop(columns=["scheduled_days", "actual_days"])
    flows = flows[flows["date"].notna()].sort_values("date", kind="stable").reset_index(drop=True)
    both = flows["scheduled_date"].notna() & flows["actual_date"].notna()
    flows["delay_days"] = (flows["actual_date"] - flows["scheduled_date"]).dt.days.where(both)
    flows["late"] = (flows["delay_days"] > 0).astype(float).where(both)
    flows.insert(0, "flow_id", [f"f{i}" for i in range(len(flows))])

    nodes, edges = [], []
    for role in ("origin", "src", "dst"):
        names = flows[role].dropna().unique()
        nodes.append(pd.DataFrame({"node_id": names, "role": role}))
    for a, b in (("origin", "src"), ("src", "dst")):
        pairs = flows[[a, b, "product"]].dropna(subset=[a, b]).drop_duplicates()
        edges.append(pairs.rename(columns={a: "src", b: "dst"}))
    events = pd.DataFrame(columns=["time", "location", "etype", "magnitude"])
    return Tables(pd.concat(nodes, ignore_index=True), pd.concat(edges, ignore_index=True), flows, events)
