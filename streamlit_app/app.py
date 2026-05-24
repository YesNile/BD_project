"""
streamlit_app/app.py
Дашборд для аналитики данных конвейера.
Запуск: streamlit run streamlit_app/app.py
"""

from pathlib import Path

import duckdb
import matplotlib.pyplot as plt
import pandas as pd
import seaborn as sns
import streamlit as st

CURATED_DIR = Path(__file__).parent.parent / "curated"

st.set_page_config(
    page_title="Data Pipeline Dashboard",
    page_icon="📊",
    layout="wide",
)

st.title("📊 Data Pipeline Dashboard")
st.caption("Данные из конвейера: raw → processed → curated")


# ── Загрузка витрин ───────────────────────────────────────────────────────


@st.cache_data(ttl=300)
def load_mart(pattern: str) -> pd.DataFrame | None:
    files = sorted(CURATED_DIR.glob(pattern))
    if not files:
        return None
    return pd.read_parquet(files[-1])


sales_df = load_mart("mart_sales_by_category_*.parquet")
monthly_df = load_mart("mart_monthly_sales_*.parquet")
customers_df = load_mart("mart_customer_activity_*.parquet")
traffic_df = load_mart("mart_traffic_quality_*.parquet")

if all(df is None for df in [sales_df, monthly_df, customers_df, traffic_df]):
    st.error("Данные не найдены. Запустите полный конвейер: generate_data → ingest → transform → aggregate")
    st.stop()


# ── KPI-метрики ──────────────────────────────────────────────────────────

st.subheader("Ключевые метрики")

col1, col2, col3, col4 = st.columns(4)

if sales_df is not None:
    col1.metric("Общая выручка", f"{sales_df['total_revenue'].sum():,.0f} ₽")
    col2.metric("Заказов", f"{sales_df['order_count'].sum():,}")

if customers_df is not None:
    col3.metric("Клиентов", f"{len(customers_df):,}")
    col4.metric("Средний чек", f"{customers_df['avg_txn_amount'].mean():,.0f} ₽")


# ── Продажи по категориям ─────────────────────────────────────────────────

st.divider()
col_left, col_right = st.columns(2)

with col_left:
    st.subheader("Выручка по категориям")
    if sales_df is not None:
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.barplot(
            data=sales_df.sort_values("total_revenue", ascending=True),
            x="total_revenue",
            y="category",
            palette="Blues_d",
            ax=ax,
        )
        ax.set_xlabel("Выручка (₽)")
        ax.set_ylabel("")
        ax.set_title("Выручка по категориям")
        st.pyplot(fig)
        plt.close()

with col_right:
    st.subheader("Количество заказов")
    if sales_df is not None:
        fig, ax = plt.subplots(figsize=(6, 4))
        ax.pie(
            sales_df["order_count"],
            labels=sales_df["category"],
            autopct="%1.1f%%",
            startangle=90,
        )
        ax.set_title("Доля заказов по категориям")
        st.pyplot(fig)
        plt.close()


# ── Динамика продаж ───────────────────────────────────────────────────────

st.divider()
st.subheader("Динамика продаж по месяцам")

if monthly_df is not None:
    monthly_df["month"] = pd.to_datetime(monthly_df["month"])

    fig, ax1 = plt.subplots(figsize=(12, 4))
    ax2 = ax1.twinx()

    ax1.bar(monthly_df["month"], monthly_df["revenue"], color="#4472C4", alpha=0.7, label="Выручка")
    ax2.plot(monthly_df["month"], monthly_df["order_count"], color="#ED7D31", marker="o", label="Заказы")

    ax1.set_ylabel("Выручка (₽)", color="#4472C4")
    ax2.set_ylabel("Количество заказов", color="#ED7D31")
    ax1.set_title("Выручка и заказы по месяцам")
    fig.legend(loc="upper left", bbox_to_anchor=(0.1, 0.9))

    st.pyplot(fig)
    plt.close()


# ── Трафик ────────────────────────────────────────────────────────────────

st.divider()
col_l, col_r = st.columns(2)

with col_l:
    st.subheader("Качество трафика по источникам")
    if traffic_df is not None:
        st.dataframe(
            traffic_df.rename(columns={
                "source": "Источник",
                "sessions": "Сессии",
                "avg_duration_sec": "Ср. время (сек)",
                "bounce_rate_pct": "Bounce rate (%)",
                "unique_users": "Уник. пользователей",
            }),
            use_container_width=True,
            hide_index=True,
        )

with col_r:
    st.subheader("Bounce rate по источникам")
    if traffic_df is not None:
        fig, ax = plt.subplots(figsize=(6, 4))
        sns.barplot(
            data=traffic_df.sort_values("bounce_rate_pct", ascending=False),
            x="bounce_rate_pct",
            y="source",
            palette="Reds_d",
            ax=ax,
        )
        ax.set_xlabel("Bounce rate (%)")
        ax.set_ylabel("")
        st.pyplot(fig)
        plt.close()


# ── ТОП клиентов ──────────────────────────────────────────────────────────

st.divider()
st.subheader("ТОП-10 клиентов по выручке")

if customers_df is not None:
    top = customers_df.nlargest(10, "total_spent")[
        ["name", "city", "txn_count", "total_spent", "avg_txn_amount"]
    ].rename(columns={
        "name": "Клиент",
        "city": "Город",
        "txn_count": "Транзакций",
        "total_spent": "Итого (₽)",
        "avg_txn_amount": "Ср. чек (₽)",
    })
    st.dataframe(top, use_container_width=True, hide_index=True)

st.caption("Обновлено автоматически из curated/. Обновите страницу для получения свежих данных.")
