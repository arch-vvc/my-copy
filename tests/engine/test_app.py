from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest
from test_spine import tiny

ROOT = Path(__file__).resolve().parents[2]
PAGES = ["Certificate", "Disruptions", "Response", "Live"]


def upload_and_visit(path):
    app = AppTest.from_file(str(ROOT / "engine_app.py"), default_timeout=240).run()
    app.text_input(key="path").input(str(path)).run()
    app.slider(key="trials").set_value(5)
    next(b for b in app.button if b.label == "Confirm and run").click().run()
    assert not app.exception, app.exception
    verdict = app.success[0].value
    for page in PAGES:
        app.sidebar.radio(key="page").set_value(page).run()
        assert not app.exception, (page, app.exception)
    return verdict


def test_unseen_file_goes_from_upload_to_verdict(tmp_path):
    odd = tiny(1500).rename(columns={"Seller": "supplier_name", "Ship To": "Consignee", "SKU": "Part Number",
                                     "Order Qty": "units", "Promised Date": "Due Date",
                                     "Actual Delivery Date": "Arrival Date"})
    path = tmp_path / "never_seen_widgets.csv"
    odd.to_csv(path, index=False)
    assert upload_and_visit(path)


def test_scms_pages_load():
    path = ROOT / "data" / "raw" / "SCMS_Delivery_History_Dataset.csv"
    if not path.exists():
        pytest.skip("SCMS file absent")
    assert upload_and_visit(path)


def test_pages_before_upload():
    app = AppTest.from_file(str(ROOT / "engine_app.py")).run()
    for page in PAGES:
        app.sidebar.radio(key="page").set_value(page).run()
        assert not app.exception
