import io

import numpy as np
import pandas as pd
import pytest

from engine import adapter, spine, stages


def tiny(n=600, seed=0):
    """A made up table with column names the engine was not written for."""
    rng = np.random.default_rng(seed)
    due = pd.Timestamp("2020-01-01") + pd.to_timedelta(np.sort(rng.integers(0, 900, n)), unit="D")
    late = rng.random(n) < 0.1
    return pd.DataFrame({
        "Seller": rng.choice(["Asha Ltd", "Bolt", "Cedar", "Delta"], n),
        "Ship To": rng.choice(["North", "South", "East"], n),
        "SKU": rng.choice(["nut", "bolt", "washer"], n),
        "Order Qty": rng.integers(10, 100, n),
        "Promised Date": due.strftime("%Y-%m-%d"),
        "Actual Delivery Date": (due + pd.to_timedelta(np.where(late, 5, 0), unit="D")).strftime("%Y-%m-%d"),
    })


def test_tiny_table_maps_and_runs():
    df = tiny()
    mapping = adapter.columns_of(adapter.propose(df))
    assert mapping["src"] == "Seller" and mapping["dst"] == "Ship To" and mapping["product"] == "SKU"
    report = spine.run_stages(adapter.build(df, mapping))
    statuses = {k: v["status"] for k, v in report["stages"].items()}
    assert "failed" not in statuses.values(), report["stages"]
    assert statuses["network_risk"] == "skipped"
    assert report["stages"]["network_risk"]["reason"]


def test_missing_columns_skip_with_reason():
    df = tiny()[["Seller", "Ship To", "Promised Date"]]
    report = spine.run_stages(adapter.build(df, adapter.propose(df)))
    assert report["stages"]["late_deliveries"]["status"] == "skipped"
    assert "delivery date" in report["stages"]["late_deliveries"]["reason"]


@pytest.mark.parametrize("text", ["", "only one column\n1\n2\n"])
def test_bad_file_gives_a_message(text):
    with pytest.raises(adapter.AdapterError):
        adapter.read_csv(io.StringIO(text))


def test_no_date_and_unknown_role():
    df = tiny()[["Seller", "Order Qty"]]
    with pytest.raises(adapter.AdapterError, match="date"):
        adapter.build(df, adapter.propose(df))
    with pytest.raises(adapter.AdapterError, match="Unknown role"):
        adapter.build(df, {"colour": "Seller"})
    with pytest.raises(adapter.AdapterError, match="not in the file"):
        adapter.build(df, {"src": "Nope"})


def test_safer_capable_supplier_beats_a_bigger_riskier_one():
    cand = pd.DataFrame({"src": ["huge_risky", "safe", "tiny_safe"],
                         "capacity": [10_000, 500, 10], "risk": [0.9, 0.05, 0.01]})
    assert stages.rank_backups(cand, needed=400).src.tolist() == ["safe", "huge_risky", "tiny_safe"]


def test_day_first_dates_and_currency():
    dates = adapter.parse_dates(pd.Series(["05/03/2019", "25/03/2019"]))
    assert dates.dt.month.tolist() == [3, 3]
    assert adapter.parse_dates(pd.Series(["2019-03-05", "11/8/2016"])).notna().all()
    assert adapter.parse_numbers(pd.Series(["£1,234.50", "USD 7", "See DN-304"])).tolist()[:2] == [1234.5, 7.0]


def test_constant_column_is_not_a_destination():
    df = tiny().assign(Country="India").drop(columns="Ship To")
    assert "dst" not in adapter.propose(df)


def test_nothing_late_means_no_recommendation():
    df = tiny()
    df["Actual Delivery Date"] = df["Promised Date"]
    report = spine.run_stages(adapter.build(df, adapter.propose(df)))
    assert report["stages"]["backup_supplier"]["plans"] == []


def test_estimated_date_is_a_plan_and_a_per_row_id_is_not_a_party():
    df = tiny().rename(columns={"Promised Date": "estimated_delivery_date",
                                "Actual Delivery Date": "delivered_customer_date", "Ship To": "customer_state"})
    df["customer_id"] = [f"c{i}" for i in range(len(df))]
    mapping = adapter.columns_of(adapter.propose(df))
    assert mapping["scheduled_date"] == "estimated_delivery_date"
    assert mapping["actual_date"] == "delivered_customer_date"
    assert mapping["dst"] == "customer_state"
