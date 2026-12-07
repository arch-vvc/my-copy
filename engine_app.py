"""streamlit run engine_app.py"""
from __future__ import annotations

import time
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

from engine import adapter, pipeline
from engine.detect import Detector, label, month_index, window
from engine.trial import CANDIDATES

ROOT = Path(__file__).resolve().parent
BUNDLED = {
    "SCMS_Delivery_History_Dataset.csv": "USAID procurement and delivery records",
    "DataCoSupplyChainDataset.csv": "public Kaggle supply chain dataset",
    "arcos_sampled_50k.csv": "synthetic table in ARCOS format, not observed transactions",
}
NONE = "(not in this file)"

st.set_page_config(page_title="Supply chain immune check", layout="wide")
state = st.session_state
page = st.sidebar.radio("Page", ["Upload", "Certificate", "Disruptions", "Response", "Live"], key="page")


def upload_page():
    st.title("Upload")
    upload = st.file_uploader("Any supply chain CSV", type="csv")
    present = [n for n in BUNDLED if (ROOT / "data" / "raw" / n).exists()]
    bundled = st.selectbox("or a bundled file", [NONE, *present], key="bundled")
    path = st.text_input("or a path on this computer", key="path")
    chosen = upload or (ROOT / "data" / "raw" / bundled if bundled != NONE else path or None)
    if not chosen:
        return
    name = upload.name if upload else Path(chosen).name
    try:
        df = adapter.read_csv(chosen)
    except adapter.AdapterError as exc:
        st.error(str(exc))
        return
    guess = adapter.columns_of(adapter.propose(df))
    st.subheader("Check the column mapping")
    with st.form("mapping"):
        options = [NONE, *map(str, df.columns)]
        boxes = st.columns(3)
        mapping = {role: boxes[i % 3].selectbox(role, options, index=options.index(str(guess.get(role, NONE))),
                                                key=f"map_{name}_{role}")
                   for i, role in enumerate(adapter.SYNONYMS)}
        trials = st.slider("Trials per disruption and dose", 5, 40, 20, key="trials")
        confirmed = st.form_submit_button("Confirm and run")
    if not confirmed:
        return
    mapping = {r: c for r, c in mapping.items() if c != NONE}
    source = BUNDLED.get(name, "uploaded by you, origin not checked")
    try:
        with st.spinner("Running stages and vaccine trial"):
            out = ROOT / "output" / "engine" / Path(name).stem
            report = pipeline.run(df, mapping, out, source=name, trials_per_cell=trials)
            state.update(report=report, flows=adapter.build(df, mapping).flows, name=name, source=source)
    except adapter.AdapterError as exc:
        st.error(str(exc))
        return
    st.success(report["certificate"]["verdict"])


def header(title):
    st.title(title)
    st.caption(f"Dataset: {state.name}. Source: {state.source}. {state.report['rows']:,} rows.")


def rows_behind(ids):
    flows = state.flows
    st.dataframe(flows[flows.flow_id.isin(ids)], hide_index=True)


GRADES = {"protected": "🟢 Catches", "partial": "🟡 Sometimes", "unproven": "🔴 Not shown", "untested": "⚪ Too few trials"}


def scorecard(cert):
    """One row per disruption, at the middle dose, which is the one the grade is based on."""
    graded = {name: grade for grade, names in cert["grades"].items() for name in names}
    if not graded:
        st.warning(cert["verdict"])
        return
    boxes = st.columns(3)
    boxes[0].metric("Disruption types caught", f"{len(cert['grades']['protected'])} of {len(graded)}")
    if cert["clean_window_alarm_rate"] is not None:
        boxes[1].metric("Past windows with an alarm", f"{cert['clean_window_alarm_rate']:.0%}")
        boxes[2].metric("Alarms by chance alone", f"{cert['shuffled_alarm_rate']:.0%}",
                        help="The same search on shuffled data, where every alarm is false.")
    rows = []
    for name, doses in cert["pathogens"].items():
        dose, cell = list(doses.items())[1]
        rows.append({"Disruption": name.capitalize(), "Grade": GRADES[graded[name]], "Planted at": f"{float(dose):.0%}",
                     "Caught": percent(cell.get("caught")), "False alarm": percent(cell.get("false_alarm")),
                     "Right cause named": percent(cell.get("cause_named")), "Trials": cell["trials"]})
    st.dataframe(pd.DataFrame(rows), hide_index=True)


def percent(value):
    return "n/a" if value is None else f"{value:.0%}"


def certificate_page():
    header("Protection certificate")
    cert = state.report["certificate"]
    st.caption("Known disruptions were planted in a copy of your data and searched for blind.")
    scorecard(cert)
    with st.expander("In words, and every dose"):
        st.write(cert["verdict"])
        for name, doses in cert["pathogens"].items():
            st.markdown(f"**{name.capitalize()}**")
            st.dataframe(pd.DataFrame(doses).T.rename_axis("dose"))
    for name, why in cert["skipped"].items():
        st.info(f"Not tested, {name}: {why}")
    st.subheader("Which stages ran")
    st.dataframe(pd.DataFrame([{"phase": r["phase"], "stage": n, "status": r["status"],
                                "reason": r.get("reason", "")} for n, r in state.report["stages"].items()]),
                 hide_index=True)
    st.subheader("Method contests")
    st.json(state.report.get("contests", {}), expanded=False)


def disruptions_page():
    header("Disruptions")
    stages = state.report["stages"]
    cause = stages["root_cause"]
    if cause["status"] != "ran":
        st.info(f"Cause search skipped: {cause['reason']}")
    elif not cause["alerts"]:
        st.info("No unusual rise in late deliveries in the last 12 months.")
    for wide in cause.get("network_wide", [])[:3]:
        st.warning(f"{wide['window_end']}: deliveries late across the board, {wide['late_rate']:.0%} "
                   f"against a usual {wide['usual_rate']:.0%}.")
    for alert in cause.get("alerts", []):
        with st.expander(f"{alert['window_end']}: {alert['cause']}"):
            st.write(f"{alert['late']} of {alert['n']} deliveries were late in the 2 months to "
                     f"{alert['window_end']}. Expected for this slice, given how late everything else was: "
                     f"{alert['usual_rate']:.0%}.")
            rows_behind(alert["evidence"])
    for entry in stages["memory_bank"].get("recalled", []):
        if entry["memory"]:
            st.write(f"Memory for {entry['alert']}: after {entry['memory']['similar_episodes']} similar past "
                     f"episodes, {entry['memory']['late_rate_that_followed']:.0%} of the next deliveries were late.")
    for name in ("anomalies", "demand_surges", "silent_suppliers", "single_source", "cascade_impact"):
        result = stages[name]
        st.subheader(name.replace("_", " ").capitalize())
        table = next((v for v in result.values() if isinstance(v, list)), None)
        if result["status"] != "ran":
            st.info(result["reason"])
        elif table:
            st.caption(str(result.get("rule", "")))
            st.dataframe(pd.DataFrame(table), hide_index=True)
        else:
            st.write("Nothing found.")


def response_page():
    header("Response")
    stages = state.report["stages"]
    backup = stages["backup_supplier"]
    if backup["status"] != "ran":
        st.info(backup["reason"])
    if backup["status"] == "ran" and not backup["plans"]:
        st.info("No alarm and no late deliveries, so there is nothing to recommend.")
    for plan in backup.get("plans", []):
        with st.expander(f"{plan['dst']}, {plan['product']}: replace {plan['troubled_supplier']}"):
            st.write(f"Monthly need about {plan['monthly_need']:,.0f}. Current supplier late risk "
                     f"{plan['troubled_risk']:.0%}. Ranking: {backup['rule']}.")
            if plan["backups"]:
                st.dataframe(pd.DataFrame(plan["backups"]), hide_index=True)
            else:
                st.warning(plan["note"])
    for name, key in (("reroute", "routes"), ("inventory_transfer", "moves"), ("safety_stock", "lanes")):
        result = stages[name]
        st.subheader(name.replace("_", " ").capitalize())
        if result["status"] != "ran":
            st.info(result["reason"])
            continue
        if result.get("caveat"):
            st.caption(result["caveat"])
        if result[key]:
            st.dataframe(pd.DataFrame(result[key]), hide_index=True)
        else:
            st.write("Not enough history on the troubled lanes.")


def live_page():
    header("Live replay")
    flows = state.flows
    known = flows.late.notna().to_numpy()
    if not known.any() or "cause_search" not in state.report["contests"]:
        st.info("Replay needs both a promised and an actual delivery date.")
        return
    months = month_index(flows)
    ends = [int(m) for m in np.unique(months[known])[12:]]
    if len(ends) < 2:
        st.info("Replay needs more than a year of history.")
        return
    winner = state.report["contests"]["cause_search"]["winner"]
    det = Detector(flows, **CANDIDATES[winner])
    y = flows.late.fillna(0).to_numpy()
    box = st.empty()

    def show(end):
        win, prior = window(months, known, end)
        with box.container():
            st.metric(f"Late rate, 2 months to {label(end)}", f"{y[win].mean():.0%}" if len(win) else "no data")
            alarms = det.search(win, prior, y) if len(win) >= 20 else []
            if not alarms:
                st.write("No alarm. Only data up to this month was used.")
            for a in alarms:
                st.error(f"{' and '.join(a['key'])}: {a['late']} of {a['n']} late, expected {a['usual_rate']:.0%}")

    chosen = st.select_slider("Month", ends, value=ends[-1], format_func=label, key="month")
    if st.button("Play from here"):
        for end in ends[ends.index(chosen):]:
            show(end)
            time.sleep(0.4)
    else:
        show(chosen)


if page == "Upload":
    upload_page()
elif "report" not in state:
    st.title(page)
    st.info("Load a dataset on the Upload page first.")
else:
    {"Certificate": certificate_page, "Disruptions": disruptions_page, "Response": response_page,
     "Live": live_page}[page]()
