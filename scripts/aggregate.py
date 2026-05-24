"""
scripts/aggregate.py
Агрегация данных с DuckDB, создание витрин в curated/.
"""

from datetime import datetime
from pathlib import Path

import duckdb
import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

PROCESSED_DIR = Path(__file__).parent.parent / "processed"
CURATED_DIR = Path(__file__).parent.parent / "curated"
TODAY = datetime.today().strftime("%Y-%m-%d")


def get_latest(pattern: str) -> Path:
    files = sorted(PROCESSED_DIR.glob(pattern))
    if not files:
        raise FileNotFoundError(f"Нет файлов по маске {pattern}. Запустите transform.py")
    return files[-1]


def save_parquet(df: pd.DataFrame, name: str) -> Path:
    CURATED_DIR.mkdir(parents=True, exist_ok=True)
    path = CURATED_DIR / f"{name}_{TODAY}.parquet"
    pq.write_table(pa.Table.from_pandas(df), path, compression="snappy")
    print(f"[aggregate] Витрина → {path.name}  ({len(df)} строк)")
    return path


def build_marts() -> dict:
    """Строит витрины данных через DuckDB."""
    con = duckdb.connect()

    # Регистрируем источники
    orders_path = str(get_latest("orders_clean_*.parquet"))
    customers_path = str(get_latest("customers_clean_*.parquet"))
    transactions_path = str(get_latest("transactions_clean_*.parquet"))
    sessions_path = str(get_latest("sessions_clean_*.parquet"))

    con.execute(f"CREATE VIEW orders      AS SELECT * FROM read_parquet('{orders_path}')")
    con.execute(f"CREATE VIEW customers   AS SELECT * FROM read_parquet('{customers_path}')")
    con.execute(f"CREATE VIEW transactions AS SELECT * FROM read_parquet('{transactions_path}')")
    con.execute(f"CREATE VIEW sessions    AS SELECT * FROM read_parquet('{sessions_path}')")

    # ── Витрина 1: Продажи по категориям ─────────────────────────────────
    sales_by_category = con.execute("""
        SELECT
            category,
            COUNT(*)                          AS order_count,
            SUM(quantity)                     AS total_quantity,
            ROUND(SUM(total_price), 2)        AS total_revenue,
            ROUND(AVG(unit_price), 2)         AS avg_unit_price,
            ROUND(AVG(quantity), 2)           AS avg_quantity
        FROM orders
        WHERE status NOT IN ('cancelled', 'unknown')
        GROUP BY category
        ORDER BY total_revenue DESC
    """).df()

    # ── Витрина 2: Активность клиентов ───────────────────────────────────
    customer_activity = con.execute("""
        SELECT
            c.customer_id,
            c.name,
            c.city,
            COUNT(DISTINCT t.txn_id)              AS txn_count,
            ROUND(SUM(CASE WHEN NOT t.is_refund THEN t.amount ELSE 0 END), 2) AS total_spent,
            ROUND(AVG(t.amount), 2)               AS avg_txn_amount,
            MIN(t.txn_date)                       AS first_txn_date,
            MAX(t.txn_date)                       AS last_txn_date
        FROM customers c
        LEFT JOIN transactions t USING (customer_id)
        GROUP BY c.customer_id, c.name, c.city
        ORDER BY total_spent DESC NULLS LAST
    """).df()

    # ── Витрина 3: Динамика продаж по месяцам ────────────────────────────
    monthly_sales = con.execute("""
        SELECT
            DATE_TRUNC('month', order_date)       AS month,
            COUNT(*)                              AS order_count,
            ROUND(SUM(total_price), 2)            AS revenue,
            COUNT(DISTINCT customer_id)           AS unique_customers
        FROM orders
        WHERE status NOT IN ('cancelled', 'unknown')
          AND order_date IS NOT NULL
        GROUP BY 1
        ORDER BY 1
    """).df()

    # ── Витрина 4: Качество веб-трафика ──────────────────────────────────
    traffic_quality = con.execute("""
        SELECT
            source,
            COUNT(*)                                  AS sessions,
            ROUND(AVG(duration_sec), 1)               AS avg_duration_sec,
            ROUND(100.0 * SUM(bounced::INT) / COUNT(*), 1) AS bounce_rate_pct,
            COUNT(DISTINCT user_id)                   AS unique_users
        FROM sessions
        GROUP BY source
        ORDER BY sessions DESC
    """).df()

    con.close()

    # Сохраняем витрины
    results = {}
    results["sales_by_category"] = save_parquet(sales_by_category, "mart_sales_by_category")
    results["customer_activity"] = save_parquet(customer_activity, "mart_customer_activity")
    results["monthly_sales"] = save_parquet(monthly_sales, "mart_monthly_sales")
    results["traffic_quality"] = save_parquet(traffic_quality, "mart_traffic_quality")

    return results


def run() -> None:
    print("=== AGGREGATE ===")
    build_marts()
    print(f"=== AGGREGATE завершён: {TODAY} ===")


if __name__ == "__main__":
    run()
