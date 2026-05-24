"""
scripts/transform.py
Очистка данных: типы, пропуски, дедупликация, сохранение в Parquet.
"""

from datetime import datetime
from pathlib import Path

import pandas as pd
import pyarrow as pa
import pyarrow.parquet as pq

RAW_DIR = Path(__file__).parent.parent / "raw"
PROCESSED_DIR = Path(__file__).parent.parent / "processed"
TODAY = datetime.today().strftime("%Y-%m-%d")


# ── Вспомогательные функции ───────────────────────────────────────────────


def save_parquet(df: pd.DataFrame, name: str) -> Path:
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    path = PROCESSED_DIR / f"{name}_clean_{TODAY}.parquet"
    table = pa.Table.from_pandas(df)
    pq.write_table(table, path, compression="snappy")
    print(f"[transform] Сохранено → {path.name}  ({len(df)} строк)")
    return path


def log_quality(df_before: pd.DataFrame, df_after: pd.DataFrame, name: str) -> None:
    removed = len(df_before) - len(df_after)
    pct = removed / max(len(df_before), 1) * 100
    print(f"[transform] {name}: {len(df_before)} → {len(df_after)} строк  (удалено {removed}, {pct:.1f}%)")


# ── Трансформации по источнику ────────────────────────────────────────────


def transform_orders() -> pd.DataFrame:
    """Очищает данные заказов из JSON."""
    files = sorted(RAW_DIR.glob("api_orders_*.json"))
    df = pd.read_json(files[-1])

    before = df.copy()

    # Типы
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")
    df["created_at"] = pd.to_datetime(df["created_at"], errors="coerce")
    df["quantity"] = pd.to_numeric(df["quantity"], errors="coerce").astype("Int64")
    df["unit_price"] = pd.to_numeric(df["unit_price"], errors="coerce")

    # Расчётное поле
    df["total_price"] = df["quantity"] * df["unit_price"]

    # Пропуски: статус → "unknown"
    df["status"] = df["status"].fillna("unknown")

    # Дедупликация по order_id
    df = df.drop_duplicates(subset=["order_id"])

    # Фильтр некорректных цен
    df = df[df["unit_price"] > 0]

    log_quality(before, df, "orders")
    return save_parquet(df, "orders"), df


def transform_customers() -> pd.DataFrame:
    """Очищает данные клиентов из SQLite."""
    files = sorted(RAW_DIR.glob("sqlite_customers_*.csv"))
    df = pd.read_csv(files[-1])

    before = df.copy()

    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")
    df = df.drop_duplicates(subset=["customer_id"])
    df["email"] = df["email"].str.lower().str.strip()

    log_quality(before, df, "customers")
    return save_parquet(df, "customers"), df


def transform_transactions() -> pd.DataFrame:
    """Очищает транзакции из SQLite."""
    files = sorted(RAW_DIR.glob("sqlite_transactions_*.csv"))
    df = pd.read_csv(files[-1])

    before = df.copy()

    df["txn_date"] = pd.to_datetime(df["txn_date"], errors="coerce")
    df["amount"] = pd.to_numeric(df["amount"], errors="coerce")
    df["is_refund"] = df["is_refund"].astype(bool)

    # Убираем строки с нулевой или отрицательной суммой
    df = df[df["amount"] > 0]
    df = df.drop_duplicates(subset=["txn_id"])

    log_quality(before, df, "transactions")
    return save_parquet(df, "transactions"), df


def transform_sessions() -> pd.DataFrame:
    """Очищает веб-сессии из CSV."""
    files = sorted(RAW_DIR.glob("web_sessions_*.csv"))
    df = pd.read_csv(files[-1])

    before = df.copy()

    df["timestamp"] = pd.to_datetime(df["timestamp"], errors="coerce")
    df["duration_sec"] = pd.to_numeric(df["duration_sec"], errors="coerce")
    df["bounced"] = df["bounced"].astype(bool)

    # Пропуски: source → "unknown", duration → медиана
    df["source"] = df["source"].fillna("unknown")
    median_dur = df["duration_sec"].median()
    df["duration_sec"] = df["duration_sec"].fillna(median_dur)

    # Дедупликация по session_id
    df = df.drop_duplicates(subset=["session_id"])

    # Выбросы: duration > 99-й перцентиль → cap
    cap = df["duration_sec"].quantile(0.99)
    df["duration_sec"] = df["duration_sec"].clip(upper=cap)

    log_quality(before, df, "sessions")
    return save_parquet(df, "sessions"), df


# ── Точка входа ──────────────────────────────────────────────────────────


def run() -> dict:
    print("=== TRANSFORM ===")
    _, orders = transform_orders()
    _, customers = transform_customers()
    _, transactions = transform_transactions()
    _, sessions = transform_sessions()
    print(f"=== TRANSFORM завершён: {TODAY} ===")
    return {
        "orders": orders,
        "customers": customers,
        "transactions": transactions,
        "sessions": sessions,
    }


if __name__ == "__main__":
    run()
