"""
Build a retail star schema + KPI outputs from synthetic transactions.

Portfolio project — synthetic data only. Not employer data.

Pipeline:
  1. generate_data.generate_transactions()  -> synthetic line items
  2. Build dim_date / dim_store / dim_product / dim_customer / fact_sales
  3. Write star-schema CSVs to data/model/
  4. Load them into SQLite (data/retail.db) and run sql/kpi_queries.sql
  5. Write outputs/kpi_summary.csv and outputs/monthly_sales.png

Run:  python3 build_model.py
"""
from __future__ import annotations

import re
import sqlite3
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from generate_data import generate_transactions

BASE = Path(__file__).resolve().parent
MODEL_DIR = BASE / "data" / "model"
OUTPUTS_DIR = BASE / "outputs"
DB_PATH = BASE / "data" / "retail.db"
SQL_PATH = BASE / "sql" / "kpi_queries.sql"


def build_dim_date(start: str = "2024-01-01", end: str = "2025-12-31") -> pd.DataFrame:
    dates = pd.date_range(start, end, freq="D")
    return pd.DataFrame(
        {
            "date_key": dates.strftime("%Y%m%d").astype(int),
            "date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": dates.quarter,
            "month": dates.month,
            "month_name": dates.strftime("%B"),
            "year_month": dates.strftime("%Y-%m"),
            "day": dates.day,
            "day_of_week": dates.dayofweek,  # Monday=0
            "day_name": dates.strftime("%A"),
            "is_weekend": (dates.dayofweek >= 5).astype(int),
            "week_of_year": dates.isocalendar().week.astype(int).to_numpy(),
        }
    )


def build_star_schema() -> dict[str, pd.DataFrame]:
    tx, stores, products, customers = generate_transactions()

    dim_date = build_dim_date()
    dim_store = stores.copy()
    dim_product = products.copy()
    dim_customer = customers.copy()

    fact = tx.copy()
    fact["date_key"] = fact["order_date"].dt.strftime("%Y%m%d").astype(int)
    fact["net_sales"] = fact["gross_sales"]  # gross_sales here is already after discount; see data dictionary
    fact["gross_profit"] = (fact["gross_sales"] - fact["cost_amount"]).round(2)
    fact_sales = fact[
        [
            "order_id", "date_key", "store_id", "product_id", "customer_id",
            "channel", "quantity", "unit_price", "discount_pct",
            "gross_sales", "discount_amount", "cost_amount", "net_sales", "gross_profit",
        ]
    ].reset_index(drop=True)
    fact_sales.insert(0, "sales_line_id", range(1, len(fact_sales) + 1))

    return {
        "dim_date": dim_date,
        "dim_store": dim_store,
        "dim_product": dim_product,
        "dim_customer": dim_customer,
        "fact_sales": fact_sales,
    }


def load_sqlite(tables: dict[str, pd.DataFrame]) -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    for name, df in tables.items():
        df.to_sql(name, conn, index=False)
    conn.commit()
    return conn


def run_kpi_queries(conn: sqlite3.Connection) -> dict[str, pd.DataFrame]:
    sql_text = SQL_PATH.read_text(encoding="utf-8")
    # Split on "-- name: <kpi>" markers.
    parts = re.split(r"--\s*name:\s*(\w+)\s*\n", sql_text)
    # parts = [preamble, name1, sql1, name2, sql2, ...]
    results: dict[str, pd.DataFrame] = {}
    for i in range(1, len(parts), 2):
        name, query = parts[i], parts[i + 1].strip().rstrip(";")
        results[name] = pd.read_sql_query(query, conn)
    return results


def write_kpi_summary(results: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Flatten headline KPIs into a tidy metric/value table."""
    headline = results["total_sales_and_orders"].iloc[0]
    repeat = results["repeat_customer_rate"].iloc[0]
    yoy = results["yoy_by_year"]
    sales_2024 = float(yoy.loc[yoy["year"] == 2024, "sales"].iloc[0])
    sales_2025 = float(yoy.loc[yoy["year"] == 2025, "sales"].iloc[0])
    yoy_pct = 100.0 * (sales_2025 - sales_2024) / sales_2024

    top_category = results["sales_by_category"].iloc[0]
    top_channel = results["sales_by_channel"].iloc[0]

    rows = [
        ("total_sales_usd", headline["total_sales"]),
        ("total_orders", headline["total_orders"]),
        ("units_sold", headline["units_sold"]),
        ("avg_order_value_usd", headline["avg_order_value"]),
        ("gross_profit_usd", headline["gross_profit"]),
        ("gross_margin_pct", headline["gross_margin_pct"]),
        ("total_discounts_usd", headline["total_discounts"]),
        ("sales_2024_usd", sales_2024),
        ("sales_2025_usd", sales_2025),
        ("yoy_sales_growth_pct", round(yoy_pct, 2)),
        ("repeat_customer_rate_pct", repeat["repeat_customer_rate_pct"]),
        ("avg_orders_per_customer", repeat["avg_orders_per_customer"]),
        ("top_category", top_category["category"]),
        ("top_category_sales_share_pct", top_category["sales_share_pct"]),
        ("top_channel", top_channel["channel"]),
        ("top_channel_sales_share_pct", top_channel["sales_share_pct"]),
    ]
    summary = pd.DataFrame(rows, columns=["metric", "value"])
    summary.to_csv(OUTPUTS_DIR / "kpi_summary.csv", index=False)
    return summary


def write_chart(results: dict[str, pd.DataFrame]) -> Path:
    monthly = results["monthly_sales_trend"]
    fig, ax1 = plt.subplots(figsize=(11, 4.8))
    ax1.plot(monthly["year_month"], monthly["sales"], marker="o", linewidth=2, color="#1f6f5b", label="Sales ($)")
    ax1.fill_between(range(len(monthly)), monthly["sales"], alpha=0.12, color="#1f6f5b")
    ax1.set_ylabel("Monthly sales ($)")
    ax1.set_xlabel("Month")
    ax1.set_title("Synthetic retail sales by month (2024-2025)\nPortfolio project — synthetic data, not employer data", fontsize=11)
    ax1.tick_params(axis="x", rotation=45)
    for label in ax1.get_xticklabels():
        label.set_ha("right")
    ax2 = ax1.twinx()
    ax2.bar(range(len(monthly)), monthly["orders"], alpha=0.18, color="#355c96", label="Orders")
    ax2.set_ylabel("Orders")
    ax1.grid(axis="y", alpha=0.25)
    fig.tight_layout()
    path = OUTPUTS_DIR / "monthly_sales.png"
    fig.savefig(path, dpi=160)
    plt.close(fig)
    return path


def main() -> None:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    tables = build_star_schema()
    for name, df in tables.items():
        out = MODEL_DIR / f"{name}.csv"
        df.to_csv(out, index=False)
        print(f"wrote {out.relative_to(BASE)}  rows={len(df):,} cols={list(df.columns)}")

    conn = load_sqlite(tables)
    try:
        results = run_kpi_queries(conn)
    finally:
        conn.close()
    print(f"loaded SQLite db: {DB_PATH.relative_to(BASE)}")

    for name, df in results.items():
        print(f"\n=== {name} ===")
        print(df.to_string(index=False))

    summary = write_kpi_summary(results)
    chart = write_chart(results)
    print("\n=== kpi_summary (outputs/kpi_summary.csv) ===")
    print(summary.to_string(index=False))
    print(f"\nwrote {chart.relative_to(BASE)}")


if __name__ == "__main__":
    main()
