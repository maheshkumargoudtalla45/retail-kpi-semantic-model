"""
Generate seeded synthetic retail transactions.

Portfolio project — synthetic data only. Not employer data.
This module is imported by build_model.py, and can also be run standalone
to inspect the raw synthetic transactions.
"""
from __future__ import annotations

import numpy as np
import pandas as pd

SEED = 42

STORES = [
    # store_id, store_name, city, state, region, store_format
    (1, "Store 001 - Irving", "Irving", "TX", "South", "Convenience"),
    (2, "Store 002 - Dallas", "Dallas", "TX", "South", "Convenience"),
    (3, "Store 003 - Fort Worth", "Fort Worth", "TX", "South", "Grocery"),
    (4, "Store 004 - Austin", "Austin", "TX", "South", "Grocery"),
    (5, "Store 005 - Houston", "Houston", "TX", "South", "Superstore"),
    (6, "Store 006 - Phoenix", "Phoenix", "AZ", "West", "Convenience"),
    (7, "Store 007 - Denver", "Denver", "CO", "West", "Grocery"),
    (8, "Store 008 - Chicago", "Chicago", "IL", "Midwest", "Superstore"),
    (9, "Store 009 - Columbus", "Columbus", "OH", "Midwest", "Convenience"),
    (10, "Store 010 - Atlanta", "Atlanta", "GA", "Southeast", "Grocery"),
    (11, "Store 011 - Charlotte", "Charlotte", "NC", "Southeast", "Convenience"),
    (12, "Store 012 - Seattle", "Seattle", "WA", "West", "Superstore"),
]

PRODUCTS = [
    # product_id, product_name, category, subcategory, brand, unit_cost, list_price
    (101, "Cold Brew Coffee 11oz", "Beverages", "Coffee", "House Brand", 1.10, 2.99),
    (102, "Energy Drink 16oz", "Beverages", "Energy", "Volt", 1.45, 3.49),
    (103, "Sparkling Water 12pk", "Beverages", "Water", "ClearSpring", 2.80, 6.99),
    (104, "Orange Juice 52oz", "Beverages", "Juice", "Sun Grove", 1.90, 4.29),
    (201, "Sea Salt Chips", "Snacks", "Chips", "Crunch Co", 0.65, 1.99),
    (202, "Protein Bar Chocolate", "Snacks", "Bars", "FuelBar", 0.95, 2.79),
    (203, "Mixed Nuts 10oz", "Snacks", "Nuts", "TrailMix", 2.60, 6.49),
    (204, "Granola Bites", "Snacks", "Bars", "Oat & Co", 1.20, 3.29),
    (301, "Greek Yogurt Plain", "Dairy", "Yogurt", "FarmFresh", 0.70, 1.79),
    (302, "Whole Milk 1gal", "Dairy", "Milk", "FarmFresh", 2.10, 4.19),
    (303, "Cheddar Slices 12ct", "Dairy", "Cheese", "DairyGold", 1.55, 3.89),
    (401, "Chicken Sandwich", "Prepared Foods", "Sandwiches", "Deli Fresh", 2.40, 6.49),
    (402, "Caesar Salad Kit", "Prepared Foods", "Salads", "Deli Fresh", 2.05, 5.49),
    (403, "Breakfast Burrito", "Prepared Foods", "Breakfast", "Morning Co", 1.85, 4.99),
    (501, "Paper Towels 6pk", "Household", "Paper", "HomeBasics", 3.20, 7.99),
    (502, "Dish Soap 19oz", "Household", "Cleaning", "CleanLine", 1.40, 3.99),
    (503, "AA Batteries 8pk", "Household", "Batteries", "PowerCell", 3.90, 9.49),
    (601, "Shampoo 12oz", "Personal Care", "Hair", "PureCare", 2.30, 6.29),
    (602, "Toothpaste Mint", "Personal Care", "Oral", "BrightSmile", 1.25, 3.79),
    (603, "Hand Sanitizer 8oz", "Personal Care", "Hygiene", "PureCare", 1.05, 3.29),
]


def generate_transactions(n_orders: int = 18000, seed: int = SEED) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return (transactions, stores, products, customers) synthetic DataFrames."""
    rng = np.random.default_rng(seed)

    stores = pd.DataFrame(STORES, columns=["store_id", "store_name", "city", "state", "region", "store_format"])
    products = pd.DataFrame(
        PRODUCTS,
        columns=["product_id", "product_name", "category", "subcategory", "brand", "unit_cost", "list_price"],
    )

    # Customers: 4,000 synthetic customers with a segment and home region.
    n_customers = 4000
    customers = pd.DataFrame(
        {
            "customer_id": np.arange(1, n_customers + 1),
            "customer_segment": rng.choice(
                ["Frequent", "Regular", "Occasional", "New"], size=n_customers, p=[0.18, 0.42, 0.28, 0.12]
            ),
            "home_region": rng.choice(["South", "West", "Midwest", "Southeast"], size=n_customers, p=[0.45, 0.25, 0.15, 0.15]),
            "loyalty_member": rng.choice([1, 0], size=n_customers, p=[0.62, 0.38]),
        }
    )
    # Frequent customers are more likely to appear in transactions.
    cust_weights = customers["customer_segment"].map(
        {"Frequent": 5.0, "Regular": 2.5, "Occasional": 1.0, "New": 0.5}
    ).to_numpy()
    cust_weights = cust_weights / cust_weights.sum()

    # Order dates: 2024-01-01 .. 2025-12-31 (2 years) with growth + seasonality.
    start = pd.Timestamp("2024-01-01")
    n_days = 731  # 2024 is a leap year
    days = pd.date_range(start, periods=n_days, freq="D")
    t = np.arange(n_days)
    dow_factor = np.array([0.92, 0.90, 0.94, 0.98, 1.10, 1.22, 1.08])  # Mon..Sun
    day_weights = (
        (1.0 + 0.00035 * t)  # slow growth
        * (1.0 + 0.16 * np.sin(2 * np.pi * (t - 30) / 365.25))  # yearly seasonality, summer peak
        * dow_factor[days.dayofweek.to_numpy()]
    )
    day_weights = day_weights / day_weights.sum()
    order_day_idx = rng.choice(n_days, size=n_orders, p=day_weights)
    order_dates = days[order_day_idx]

    # Store weights: Superstore > Grocery > Convenience (illustrative).
    format_weight = stores["store_format"].map({"Superstore": 2.2, "Grocery": 1.5, "Convenience": 1.0}).to_numpy()
    store_weights = format_weight / format_weight.sum()
    order_store = rng.choice(stores["store_id"].to_numpy(), size=n_orders, p=store_weights)
    order_customer = rng.choice(customers["customer_id"].to_numpy(), size=n_orders, p=cust_weights)
    channel = rng.choice(["In-Store", "Online Pickup", "Delivery"], size=n_orders, p=[0.72, 0.18, 0.10])

    orders = pd.DataFrame(
        {
            "order_id": np.arange(100001, 100001 + n_orders),
            "order_date": order_dates,
            "store_id": order_store,
            "customer_id": order_customer,
            "channel": channel,
        }
    )

    # Line items: 1-5 lines per order, weighted toward small baskets.
    lines_per_order = rng.choice([1, 2, 3, 4, 5], size=n_orders, p=[0.34, 0.30, 0.20, 0.10, 0.06])
    order_idx = np.repeat(np.arange(n_orders), lines_per_order)
    n_lines = len(order_idx)

    # Product popularity: beverages/snacks/prepared foods sell more often.
    cat_weight = products["category"].map(
        {"Beverages": 2.4, "Snacks": 2.0, "Prepared Foods": 1.7, "Dairy": 1.4, "Household": 0.8, "Personal Care": 0.7}
    ).to_numpy()
    prod_weights = cat_weight / cat_weight.sum()
    line_product = rng.choice(products["product_id"].to_numpy(), size=n_lines, p=prod_weights)
    quantity = rng.choice([1, 2, 3, 4], size=n_lines, p=[0.62, 0.25, 0.09, 0.04])

    prod_lookup = products.set_index("product_id")
    list_price = prod_lookup.loc[line_product, "list_price"].to_numpy()
    unit_cost = prod_lookup.loc[line_product, "unit_cost"].to_numpy()

    # Promotions: ~22% of lines discounted 5-30%.
    is_promo = rng.random(n_lines) < 0.22
    discount_pct = np.where(is_promo, rng.choice([0.05, 0.10, 0.15, 0.20, 0.30], size=n_lines), 0.0)
    unit_price = np.round(list_price * (1 - discount_pct), 2)
    gross_sales = np.round(unit_price * quantity, 2)
    discount_amount = np.round((list_price - unit_price) * quantity, 2)
    cost_amount = np.round(unit_cost * quantity, 2)

    transactions = pd.DataFrame(
        {
            "order_id": orders["order_id"].to_numpy()[order_idx],
            "order_date": orders["order_date"].to_numpy()[order_idx],
            "store_id": orders["store_id"].to_numpy()[order_idx],
            "customer_id": orders["customer_id"].to_numpy()[order_idx],
            "channel": orders["channel"].to_numpy()[order_idx],
            "product_id": line_product,
            "quantity": quantity,
            "unit_price": unit_price,
            "discount_pct": discount_pct,
            "gross_sales": gross_sales,
            "discount_amount": discount_amount,
            "cost_amount": cost_amount,
        }
    )
    transactions["order_date"] = pd.to_datetime(transactions["order_date"])
    transactions = transactions.sort_values(["order_date", "order_id"]).reset_index(drop=True)
    return transactions, stores, products, customers


if __name__ == "__main__":
    tx, stores, products, customers = generate_transactions()
    print(f"transactions (line items): {len(tx):,}")
    print(f"orders: {tx['order_id'].nunique():,}")
    print(f"date range: {tx['order_date'].min().date()} to {tx['order_date'].max().date()}")
    print(f"stores: {len(stores)}  products: {len(products)}  customers: {len(customers):,}")
    print(tx.head(10).to_string(index=False))
