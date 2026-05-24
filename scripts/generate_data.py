"""
scripts/generate_data.py
Генерация синтетических тестовых данных для трёх источников:
  - REST API (JSON)
  - SQLite (реляционные данные)
  - CSV (плоские файлы)
"""

import json
import random
import sqlite3
import string
from datetime import datetime, timedelta
from pathlib import Path

import pandas as pd

RAW_DIR = Path(__file__).parent.parent / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

SEED = 42
random.seed(SEED)

# ── Вспомогательные генераторы ─────────────────────────────────────────────


def random_date(start: datetime, end: datetime) -> datetime:
    delta = end - start
    return start + timedelta(seconds=random.randint(0, int(delta.total_seconds())))


def random_string(length: int = 8) -> str:
    return "".join(random.choices(string.ascii_lowercase, k=length))


# ── 1. JSON (имитация REST API) ────────────────────────────────────────────


def generate_api_json(n: int = 200) -> None:
    """Генерирует файл с заказами, как будто пришедшими из REST API."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 12, 31)

    statuses = ["pending", "confirmed", "shipped", "delivered", "cancelled"]
    categories = ["electronics", "clothing", "food", "books", "sports"]

    records = []
    for i in range(1, n + 1):
        order_date = random_date(start, end)
        records.append(
            {
                "order_id": f"ORD-{i:05d}",
                "customer_id": f"CUST-{random.randint(1, 50):04d}",
                "product": random_string(6).upper(),
                "category": random.choice(categories),
                "quantity": random.randint(1, 10),
                "unit_price": round(random.uniform(5.0, 500.0), 2),
                # намеренные дубли для проверки дедупликации
                "status": random.choice(statuses) if i % 15 != 0 else None,
                "order_date": order_date.isoformat(),
                "created_at": datetime.utcnow().isoformat(),
            }
        )

    path = RAW_DIR / f"api_orders_{datetime.today().strftime('%Y-%m-%d')}.json"
    with open(path, "w", encoding="utf-8") as f:
        json.dump(records, f, ensure_ascii=False, indent=2)

    print(f"[generate] JSON  → {path}  ({n} записей)")


# ── 2. SQLite (реляционная БД) ────────────────────────────────────────────


def generate_sqlite(n: int = 150) -> None:
    """Создаёт SQLite-базу с таблицами customers и transactions."""
    db_path = RAW_DIR / "store.db"
    conn = sqlite3.connect(db_path)
    cur = conn.cursor()

    # customers
    cur.execute("DROP TABLE IF EXISTS customers")
    cur.execute(
        """
        CREATE TABLE customers (
            customer_id TEXT PRIMARY KEY,
            name        TEXT,
            email       TEXT,
            city        TEXT,
            signup_date TEXT
        )
        """
    )
    cities = ["Moscow", "Saint Petersburg", "Novosibirsk", "Yekaterinburg", "Kazan"]
    customers = [
        (
            f"CUST-{i:04d}",
            f"User {random_string(5)}",
            f"user{i}@example.com",
            random.choice(cities),
            random_date(datetime(2022, 1, 1), datetime(2024, 1, 1)).strftime("%Y-%m-%d"),
        )
        for i in range(1, 51)
    ]
    cur.executemany("INSERT INTO customers VALUES (?,?,?,?,?)", customers)

    # transactions
    cur.execute("DROP TABLE IF EXISTS transactions")
    cur.execute(
        """
        CREATE TABLE transactions (
            txn_id      TEXT PRIMARY KEY,
            customer_id TEXT,
            amount      REAL,
            currency    TEXT,
            txn_date    TEXT,
            is_refund   INTEGER
        )
        """
    )
    txns = []
    for i in range(1, n + 1):
        txns.append(
            (
                f"TXN-{i:06d}",
                f"CUST-{random.randint(1, 50):04d}",
                round(random.uniform(10.0, 2000.0), 2),
                random.choice(["RUB", "USD", "EUR"]),
                random_date(datetime(2024, 1, 1), datetime(2024, 12, 31)).strftime("%Y-%m-%d"),
                random.choice([0, 0, 0, 1]),  # ~25% возвратов
            )
        )
    cur.executemany("INSERT INTO transactions VALUES (?,?,?,?,?,?)", txns)

    conn.commit()
    conn.close()
    print(f"[generate] SQLite → {db_path}  (customers: 50, transactions: {n})")


# ── 3. CSV (плоские файлы) ────────────────────────────────────────────────


def generate_csv(n: int = 300) -> None:
    """Генерирует CSV с данными о посещаемости сайта."""
    start = datetime(2024, 1, 1)
    end = datetime(2024, 12, 31)

    pages = ["/", "/catalog", "/product", "/cart", "/checkout", "/account"]
    sources = ["organic", "cpc", "email", "referral", "direct", None]  # None → пропуск

    rows = {
        "session_id": [f"SES-{i:07d}" for i in range(1, n + 1)],
        "user_id": [f"USR-{random.randint(1, 200):05d}" for _ in range(n)],
        "page": [random.choice(pages) for _ in range(n)],
        "source": [random.choice(sources) for _ in range(n)],
        "duration_sec": [
            random.randint(5, 600) if random.random() > 0.05 else None for _ in range(n)
        ],
        "timestamp": [
            random_date(start, end).strftime("%Y-%m-%d %H:%M:%S") for _ in range(n)
        ],
        "bounced": [random.choice([True, False]) for _ in range(n)],
    }

    df = pd.DataFrame(rows)

    # Добавляем намеренные дубликаты (первые 10 строк повторяем)
    df = pd.concat([df, df.head(10)], ignore_index=True)

    path = RAW_DIR / f"web_sessions_{datetime.today().strftime('%Y-%m-%d')}.csv"
    df.to_csv(path, index=False)
    print(f"[generate] CSV   → {path}  ({len(df)} строк, включая 10 дублей)")


# ── Точка входа ──────────────────────────────────────────────────────────


if __name__ == "__main__":
    print("=== Генерация тестовых данных ===")
    generate_api_json()
    generate_sqlite()
    generate_csv()
    print("=== Готово ===")
