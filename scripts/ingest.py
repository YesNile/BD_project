"""
scripts/ingest.py
Сбор данных из всех источников и сохранение в raw/.
"""

import json
import sqlite3
from datetime import datetime
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).parent.parent / "raw"
TODAY = datetime.today().strftime("%Y-%m-%d")


def ingest_json() -> pd.DataFrame:
    """Читает JSON-файл заказов из raw/."""
    files = sorted(RAW_DIR.glob("api_orders_*.json"))
    if not files:
        raise FileNotFoundError("Нет файлов api_orders_*.json в raw/. Запустите generate_data.py")

    path = files[-1]  # берём последний по дате
    with open(path, encoding="utf-8") as f:
        data = json.load(f)

    df = pd.DataFrame(data)
    print(f"[ingest] JSON  → {len(df)} записей из {path.name}")
    return df


def ingest_sqlite() -> dict[str, pd.DataFrame]:
    """Читает таблицы customers и transactions из SQLite."""
    db_path = RAW_DIR / "store.db"
    if not db_path.exists():
        raise FileNotFoundError(f"База данных не найдена: {db_path}. Запустите generate_data.py")

    conn = sqlite3.connect(db_path)
    customers = pd.read_sql("SELECT * FROM customers", conn)
    transactions = pd.read_sql("SELECT * FROM transactions", conn)
    conn.close()

    print(f"[ingest] SQLite → customers: {len(customers)}, transactions: {len(transactions)}")
    return {"customers": customers, "transactions": transactions}


def ingest_csv() -> pd.DataFrame:
    """Читает CSV-файл веб-сессий из raw/."""
    files = sorted(RAW_DIR.glob("web_sessions_*.csv"))
    if not files:
        raise FileNotFoundError("Нет файлов web_sessions_*.csv в raw/. Запустите generate_data.py")

    path = files[-1]
    df = pd.read_csv(path)
    print(f"[ingest] CSV   → {len(df)} строк из {path.name}")
    return df


def run() -> None:
    """Полный цикл ingestion: читаем все источники, сохраняем сырые копии."""
    print("=== INGESTION ===")
    RAW_DIR.mkdir(parents=True, exist_ok=True)

    # JSON → сохраняем как есть (уже в raw/)
    orders_df = ingest_json()

    # SQLite → экспортируем в CSV для трассируемости
    sqlite_data = ingest_sqlite()
    for name, df in sqlite_data.items():
        out = RAW_DIR / f"sqlite_{name}_{TODAY}.csv"
        df.to_csv(out, index=False)
        print(f"[ingest] Экспорт {name} → {out.name}")

    # CSV → читаем напрямую
    sessions_df = ingest_csv()

    print(f"=== INGESTION завершён: {TODAY} ===")
    return {
        "orders": orders_df,
        "customers": sqlite_data["customers"],
        "transactions": sqlite_data["transactions"],
        "sessions": sessions_df,
    }


if __name__ == "__main__":
    run()
