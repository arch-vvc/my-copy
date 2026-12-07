"""Small stages. Each declares what it needs and reads only the four tables."""
from __future__ import annotations

import numpy as np
import pandas as pd

from .detect import Detector, label, month_index, network_alarm, quiet_alarm, window
from .memory import build_bank, recall
from .spine import stage

Z_SERVICE = 1.645


def _top(frame: pd.DataFrame, n=10) -> list:
    return frame.head(n).to_dict("records")


def supplier_risk(flows: pd.DataFrame) -> pd.DataFrame:
    """Per supplier and product: volume and smoothed late rate."""
    f = flows.dropna(subset=["src"]).copy()
    f["product"] = f["product"].fillna("(all)")
    base = f["late"].mean() if f["late"].notna().any() else 0.0
    g = f.groupby(["product", "src"]).agg(rows=("flow_id", "size"), qty=("qty", "sum"),
                                           known=("late", "count"), late=("late", "sum")).reset_index()
    g["risk"] = (g["late"] + 5 * base) / (g["known"] + 5)
    return g


def rank_backups(candidates: pd.DataFrame, needed: float) -> pd.DataFrame:
    """Suppliers able to cover the volume first, then the safest, then the largest."""
    c = candidates.assign(capable=candidates["capacity"] >= needed)
    return c.sort_values(["capable", "risk", "capacity", "src"], ascending=[False, True, False, True])


# ── Sense ──────────────────────────────────────────────────────────────────

@stage("anomalies", "Sense", ("HAS_TRANSACTIONS",))
def anomalies(ctx):
    f = ctx.flows.dropna(subset=["qty"])
    key = f["dst"].fillna("(all)") + "|" + f["product"].fillna("(all)")
    med = f.groupby(key)["qty"].transform("median")
    mad = (f["qty"] - med).abs().groupby(key).transform("median")
    size = f.groupby(key)["qty"].transform("size")
    z = 0.6745 * (f["qty"] - med) / mad.replace(0, np.nan)
    hits = f[(z.abs() > 3.5) & (size >= 10)].assign(z=z.round(1), usual=med)
    cols = ["flow_id", "date", "src", "dst", "product", "qty", "usual", "z"]
    return {"count": len(hits), "rule": "robust z above 3.5 against the same destination and product",
            "rows": _top(hits.sort_values("z", key=abs, ascending=False)[cols])}


@stage("late_deliveries", "Sense", ("HAS_DISRUPTIONS",))
def late_deliveries(ctx):
    f = ctx.flows.dropna(subset=["late"])
    out = {"late_rate": round(float(f["late"].mean()), 4), "late": int(f["late"].sum()), "of": len(f)}
    for dim in ("src", "dst"):
        g = f.dropna(subset=[dim]).groupby(dim)["late"].agg(["count", "mean"]).reset_index()
        out[f"worst_{dim}"] = _top(g[g["count"] >= 20].sort_values("mean", ascending=False).round(3), 5)
    return out


@stage("demand_surges", "Sense", ("HAS_TRANSACTIONS", "HAS_PARTIES"))
def demand_surges(ctx):
    f = ctx.flows.dropna(subset=["qty", "dst"])
    monthly = f.assign(m=month_index(f)).groupby(["dst", "m"])["qty"].sum()
    last = int(month_index(f).max()) - 1  # the final month is usually incomplete
    found = []
    for dst, series in monthly.groupby(level=0):
        s = series.droplevel(0)
        past = s[s.index < last - 1]
        recent = s[(s.index >= last - 1) & (s.index <= last)]
        if len(past) >= 12 and len(recent) and past.std() > 0:
            z = (recent.max() - past.mean()) / past.std()
            if z > 3:
                found.append({"dst": dst, "peak_month_qty": float(recent.max()),
                              "usual_month_qty": round(float(past.mean())), "z": round(float(z), 1)})
    return {"as_of": label(last), "surges": sorted(found, key=lambda r: -r["z"])[:10]}


@stage("silent_suppliers", "Sense", ("HAS_PARTIES",))
def silent_suppliers(ctx):
    f = ctx.flows.dropna(subset=["src"])
    months = month_index(f)
    end = int(months.max()) - 1  # the final month is usually incomplete
    year = f[(months > end - 14) & (months <= end - 2)]["src"].value_counts()
    recent = f[(months > end - 2) & (months <= end)]["src"].value_counts()
    quiet = [{"supplier": s, "usual_in_2_months": round(n / 6, 1), "seen": int(recent.get(s, 0))}
             for s, n in year[year >= 36].items() if quiet_alarm(int(recent.get(s, 0)), n / 6)]
    return {"rule": f"far fewer shipments in the 2 months to {label(end)} than in the year before",
            "count": len(quiet), "suppliers": quiet[:10]}


# ── Diagnose ───────────────────────────────────────────────────────────────

@stage("network_risk", "Diagnose", ("HAS_TOPOLOGY",))
def network_risk(ctx):
    f = ctx.flows.dropna(subset=["src", "dst"])
    reach = f.groupby("src").agg(destinations=("dst", "nunique"), origins=("origin", "nunique"),
                                 rows=("flow_id", "size")).reset_index()
    reach["share_of_flows"] = (reach["rows"] / len(f)).round(3)
    reach["dependence"] = (reach["share_of_flows"] / reach["origins"].clip(lower=1)).round(3)
    return {"note": "dependence is flow share divided by how many origins feed the supplier",
            "suppliers": _top(reach.sort_values("dependence", ascending=False))}


@stage("single_source", "Diagnose", ("HAS_PARTIES", "HAS_PRODUCT"))
def single_source(ctx):
    f = ctx.flows.dropna(subset=["src", "dst", "product"])
    g = f.groupby(["dst", "product"]).agg(suppliers=("src", "nunique"), only=("src", "first"),
                                          rows=("flow_id", "size")).reset_index()
    one = g[(g["suppliers"] == 1) & (g["rows"] >= 5)].sort_values("rows", ascending=False)
    return {"count": len(one), "of_lanes": len(g), "lanes": _top(one)}


@stage("cascade_impact", "Diagnose", ("HAS_PARTIES",))
def cascade_impact(ctx):
    f = ctx.flows.dropna(subset=["src", "dst"]).assign(product=lambda d: d["product"].fillna("(all)"))
    lanes = f.groupby(["dst", "product"])["src"].nunique()
    out = []
    for src, rows in f.groupby("src"):
        mine = rows.set_index(["dst", "product"]).index.unique()
        stranded = int((lanes.loc[mine] == 1).sum())
        out.append({"supplier": src, "lanes_served": len(mine), "lanes_left_with_none": stranded})
    return {"if_supplier_stops": sorted(out, key=lambda r: -r["lanes_left_with_none"])[:10]}


@stage("root_cause", "Diagnose", ("HAS_DISRUPTIONS",))
def root_cause(ctx):
    f = ctx.flows
    months = month_index(f)
    known = f["late"].notna().to_numpy()
    y = f["late"].fillna(0).to_numpy()
    det = Detector(f, **ctx.config)
    alerts, network = [], []
    for end in range(months[known].max() - 11, months[known].max() + 1):
        win, prior = window(months, known, end)
        if len(win) < 20 or len(prior) < 100:
            continue
        base = (y[prior].sum() + 1) / (len(prior) + 2)
        if network_alarm(int(y[win].sum()), len(win), base):
            network.append({"window_end": label(end), "late_rate": round(float(y[win].mean()), 4),
                            "usual_rate": round(float(base), 4)})
        for a in det.search(win, prior, y):
            rows = win[a.pop("mask")]
            late_rows = f.iloc[rows][f["late"].iloc[rows] == 1]
            a.update(window_end=label(end), cause=" and ".join(f"{d} = {k}" for d, k in zip(a["dims"], a["key"])),
                     evidence=late_rows["flow_id"].head(5).tolist())
            a["excess"] = round(a["late"] / a["n"] - a["usual_rate"], 4)
            alerts.append(a)
    return {"searched": "last 12 months of 2 month windows", "count": len(alerts), "alerts": alerts[::-1][:15],
            "network_wide": network[::-1]}


# ── Respond ────────────────────────────────────────────────────────────────

def _troubled_lanes(ctx, limit=8) -> list:
    """(dst, product, supplier) to protect: named by an alarm first, else the busiest late lanes."""
    f = ctx.flows.dropna(subset=["src", "dst"]).assign(product=lambda d: d["product"].fillna("(all)"))
    picked = pd.DataFrame()
    for a in ctx.results.get("root_cause", {}).get("alerts", []):
        mask = np.ones(len(f), bool)
        for d, k in zip(a["dims"], a["key"]):
            mask &= (f[d] == k).fillna(False).to_numpy()
        picked = pd.concat([picked, f[mask]])
    pool = picked if len(picked) else f[f["late"] == 1]  # no evidence of trouble, no recommendation
    top = pool.groupby(["dst", "product", "src"]).size().sort_values(ascending=False).head(limit)
    return list(top.index)


def _monthly_capacity(f: pd.DataFrame) -> pd.Series:
    """Largest month each supplier has shipped of each product (an observed ceiling, not a stock level)."""
    by_month = f.assign(m=month_index(f)).groupby(["product", "src", "m"])["qty"].sum()
    return by_month.groupby(level=[0, 1]).max()


@stage("backup_supplier", "Respond", ("HAS_PARTIES", "HAS_TRANSACTIONS"))
def backup_supplier(ctx):
    f = ctx.flows.dropna(subset=["src", "dst", "qty"]).assign(product=lambda d: d["product"].fillna("(all)"))
    risk = supplier_risk(f).set_index(["product", "src"])["risk"]
    capacity = _monthly_capacity(f)
    plans = []
    for dst, product, src in _troubled_lanes(ctx):
        lane = f[(f["dst"] == dst) & (f["product"] == product) & (f["src"] == src)]
        if lane.empty:
            continue
        needed = float(lane.groupby(month_index(lane))["qty"].sum().median())
        others = capacity.loc[product].drop(src, errors="ignore")
        cand = pd.DataFrame({"src": others.index, "capacity": others.values,
                             "risk": [risk.loc[(product, s)] for s in others.index]})
        best = rank_backups(cand, needed).head(3)
        plans.append({"dst": dst, "product": product, "troubled_supplier": src, "monthly_need": needed,
                      "troubled_risk": round(float(risk.loc[(product, src)]), 3),
                      "backups": best.round(3).to_dict("records"),
                      "note": None if len(best) else "no other supplier of this product in the data"})
    return {"rule": "able to cover the monthly need, then lowest late rate, then largest", "plans": plans}


@stage("reroute", "Respond", ("HAS_TOPOLOGY",))
def reroute(ctx):
    f = ctx.flows.dropna(subset=["origin", "src", "dst"]).assign(product=lambda d: d["product"].fillna("(all)"))
    routes = []
    for dst, product, src in _troubled_lanes(ctx):
        alt = f[(f["product"] == product) & (f["src"] != src)]
        proven = alt[alt["dst"] == dst]
        use = proven if len(proven) else alt
        g = use.groupby(["origin", "src"]).agg(shipments=("flow_id", "size"), late_rate=("late", "mean"))
        best = g.sort_values(["late_rate", "shipments"], ascending=[True, False]).head(1).reset_index()
        routes.append({"dst": dst, "product": product, "avoid": src,
                       "route": None if best.empty else f"{best.origin[0]} > {best.src[0]} > {dst}",
                       "proven_to_this_destination": bool(len(proven))})
    return {"routes": routes}


@stage("inventory_transfer", "Respond", ("HAS_PARTIES", "HAS_TRANSACTIONS", "HAS_PRODUCT"))
def inventory_transfer(ctx):
    f = ctx.flows.dropna(subset=["dst", "qty", "product"])
    last = int(month_index(f).max())
    recent = f[month_index(f) > last - 6].groupby(["product", "dst"])["qty"].sum()
    moves = []
    for dst, product, _ in _troubled_lanes(ctx):
        if product not in recent.index.get_level_values(0):
            continue
        donors = recent.loc[product].drop(dst, errors="ignore").sort_values(ascending=False).head(2)
        moves.append({"to": dst, "product": product,
                      "ask": [{"from": d, "received_last_6_months": float(q)} for d, q in donors.items()]})
    return {"caveat": "the data holds no stock levels, so these are places to ask, not confirmed stock",
            "moves": moves}


@stage("safety_stock", "Respond", ("HAS_LEAD_TIMES", "HAS_TRANSACTIONS", "HAS_PARTIES"))
def safety_stock(ctx):
    f = ctx.flows.dropna(subset=["dst", "qty"]).assign(product=lambda d: d["product"].fillna("(all)"))
    lead = (f["actual_date"] - f["po_date"]).dt.days / 30.44
    f = f.assign(lead=lead.where(lead >= 0), m=month_index(f))
    out = []
    for dst, product, _ in _troubled_lanes(ctx):
        lane = f[(f["dst"] == dst) & (f["product"] == product)]
        times = lane["lead"].dropna()
        if len(times) < 5 or lane["m"].nunique() < 6:
            continue
        demand = lane.groupby("m")["qty"].sum().reindex(range(lane["m"].min(), lane["m"].max() + 1), fill_value=0)
        ss = Z_SERVICE * np.sqrt(times.mean() * demand.std() ** 2 + demand.mean() ** 2 * times.std() ** 2)
        out.append({"dst": dst, "product": product, "safety_stock_units": round(float(ss)),
                    "lead_time_months": round(float(times.mean()), 2), "monthly_demand": int(demand.mean())})
    return {"service_level": 0.95, "lanes": out}


# ── Remember ───────────────────────────────────────────────────────────────

@stage("memory_bank", "Remember", ("HAS_DISRUPTIONS",))
def memory_bank(ctx):
    ctx.bank.extend(build_bank(ctx.flows, ctx.config))
    recalled = [{"alert": a["cause"], "window_end": a["window_end"],
                 "memory": recall(ctx.bank, a["excess"], a["window_end"])}
                for a in ctx.results.get("root_cause", {}).get("alerts", [])[:5]]
    return {"episodes_stored": len(ctx.bank), "rule": "only outcomes observed in the following 2 months",
            "recalled": recalled}
