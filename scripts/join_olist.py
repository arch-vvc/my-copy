"""Join the Olist tables into one row per order item, keeping their own column names.

    python scripts/join_olist.py <folder with the Olist CSVs> <out.csv>
"""
import sys
from pathlib import Path

import pandas as pd


def main(folder: str, out: str) -> None:
    def read(name):
        return pd.read_csv(Path(folder) / f"olist_{name}_dataset.csv")

    rows = (read("order_items")
            .merge(read("orders"), on="order_id", validate="many_to_one")
            .merge(read("customers")[["customer_id", "customer_state"]], on="customer_id", validate="many_to_one")
            .merge(read("products")[["product_id", "product_category_name"]], on="product_id",
                   how="left", validate="many_to_one"))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    rows.to_csv(out, index=False)
    print(f"{len(rows):,} rows, {rows.shape[1]} columns -> {out}")


if __name__ == "__main__":
    main(*sys.argv[1:3])
