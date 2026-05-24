"""
dags/pipeline_dag.py
Airflow DAG: полный цикл обработки данных.
Запускается ежедневно в 06:00 UTC.

Граф задач:
  generate_data → [ingest_json, ingest_sqlite, ingest_csv]
                → transform
                → aggregate
                → notify
"""

import sys
from pathlib import Path

from airflow import DAG
from airflow.operators.python import PythonOperator
from airflow.utils.dates import days_ago

# Путь к скриптам проекта
SCRIPTS_DIR = Path(__file__).parent.parent / "scripts"
sys.path.insert(0, str(SCRIPTS_DIR))

# ── Импорты функций из скриптов ───────────────────────────────────────────


def task_generate_data(**ctx):
    import generate_data
    generate_data.generate_api_json()
    generate_data.generate_sqlite()
    generate_data.generate_csv()


def task_ingest_json(**ctx):
    import ingest
    df = ingest.ingest_json()
    ctx["ti"].xcom_push(key="orders_count", value=len(df))


def task_ingest_sqlite(**ctx):
    import ingest
    data = ingest.ingest_sqlite()
    ctx["ti"].xcom_push(key="customers_count", value=len(data["customers"]))
    ctx["ti"].xcom_push(key="transactions_count", value=len(data["transactions"]))


def task_ingest_csv(**ctx):
    import ingest
    df = ingest.ingest_csv()
    ctx["ti"].xcom_push(key="sessions_count", value=len(df))


def task_transform(**ctx):
    import transform
    transform.run()


def task_aggregate(**ctx):
    import aggregate
    aggregate.run()


def task_notify(**ctx):
    ti = ctx["ti"]
    orders = ti.xcom_pull(task_ids="ingest_json", key="orders_count") or "?"
    customers = ti.xcom_pull(task_ids="ingest_sqlite", key="customers_count") or "?"
    txns = ti.xcom_pull(task_ids="ingest_sqlite", key="transactions_count") or "?"
    sessions = ti.xcom_pull(task_ids="ingest_csv", key="sessions_count") or "?"

    msg = (
        f"Pipeline завершён успешно.\n"
        f"  Заказы:       {orders}\n"
        f"  Клиенты:      {customers}\n"
        f"  Транзакции:   {txns}\n"
        f"  Сессии:       {sessions}\n"
    )
    print(msg)
    # TODO: заменить на реальную отправку (Slack, email, Telegram)


# ── DAG ──────────────────────────────────────────────────────────────────

default_args = {
    "owner": "data-team",
    "depends_on_past": False,
    "retries": 1,
    "retry_delay": __import__("datetime").timedelta(minutes=5),
    "email_on_failure": False,
}

with DAG(
    dag_id="data_pipeline",
    default_args=default_args,
    description="ETL: сбор → очистка → агрегация",
    schedule_interval="0 6 * * *",   # каждый день в 06:00 UTC
    start_date=days_ago(1),
    catchup=False,
    tags=["etl", "pipeline"],
) as dag:

    generate = PythonOperator(
        task_id="generate_data",
        python_callable=task_generate_data,
    )

    ingest_json = PythonOperator(
        task_id="ingest_json",
        python_callable=task_ingest_json,
    )

    ingest_sqlite = PythonOperator(
        task_id="ingest_sqlite",
        python_callable=task_ingest_sqlite,
    )

    ingest_csv = PythonOperator(
        task_id="ingest_csv",
        python_callable=task_ingest_csv,
    )

    transform = PythonOperator(
        task_id="transform",
        python_callable=task_transform,
    )

    aggregate = PythonOperator(
        task_id="aggregate",
        python_callable=task_aggregate,
    )

    notify = PythonOperator(
        task_id="notify",
        python_callable=task_notify,
    )

    # Зависимости
    generate >> [ingest_json, ingest_sqlite, ingest_csv] >> transform >> aggregate >> notify
