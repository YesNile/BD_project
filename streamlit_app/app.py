"""
streamlit_app/app.py
Дашборд для аналитики данных конвейера + произвольных датасетов.
Запуск: streamlit run streamlit_app/app.py --server.headless true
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

# ── Боковая панель: выбор режима ─────────────────────────────────────────────

st.sidebar.title("Режим работы")
mode = st.sidebar.radio(
    "Выберите источник данных",
    ["📂 Загрузить датасет", "⚙️ Конвейер (curated/)"],
)


# ══════════════════════════════════════════════════════════════════════════════
# РЕЖИМ 1 — ПРОИЗВОЛЬНЫЙ ДАТАСЕТ
# ══════════════════════════════════════════════════════════════════════════════

if mode == "📂 Загрузить датасет":
    st.title("📂 Анализ датасета")
    st.caption("Поддерживаемые форматы: CSV, JSON, XLSX")

    uploaded = st.file_uploader(
        "Загрузите файл",
        type=["csv", "json", "xlsx"],
        help="Максимальный размер файла — 200 МБ",
    )

    if uploaded is None:
        st.info("Загрузите файл, чтобы начать анализ.")
        st.stop()

    # ── Чтение файла ─────────────────────────────────────────────────────────

    @st.cache_data(show_spinner="Загрузка файла…")
    def read_file(file_bytes: bytes, name: str) -> pd.DataFrame:
        ext = name.rsplit(".", 1)[-1].lower()
        if ext == "csv":
            return pd.read_csv(pd.io.common.BytesIO(file_bytes))
        elif ext == "json":
            return pd.read_json(pd.io.common.BytesIO(file_bytes))
        elif ext == "xlsx":
            return pd.read_excel(pd.io.common.BytesIO(file_bytes))
        raise ValueError(f"Неизвестный формат: {ext}")

    df = read_file(uploaded.read(), uploaded.name)

    # ── Классификация колонок ────────────────────────────────────────────────

    num_cols = df.select_dtypes(include="number").columns.tolist()
    cat_cols = df.select_dtypes(include=["object", "category", "bool"]).columns.tolist()
    date_cols = df.select_dtypes(include=["datetime", "datetimetz"]).columns.tolist()

    # Попытка авто-распознать даты среди строковых колонок
    for col in cat_cols:
        try:
            parsed = pd.to_datetime(df[col], infer_datetime_format=True)
            if parsed.notna().mean() > 0.8:
                df[col] = parsed
                date_cols.append(col)
                cat_cols.remove(col)
        except Exception:
            pass

    # ── Обзор ────────────────────────────────────────────────────────────────

    st.subheader("Обзор")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("Строк", f"{len(df):,}")
    m2.metric("Колонок", f"{len(df.columns):,}")
    m3.metric("Числовых колонок", len(num_cols))
    m4.metric("Пропущенных значений", f"{df.isna().sum().sum():,}")

    with st.expander("Превью данных", expanded=True):
        st.dataframe(df.head(100), use_container_width=True)

    with st.expander("Типы колонок"):
        type_df = pd.DataFrame({
            "Колонка": df.columns,
            "Тип": df.dtypes.astype(str).values,
            "Непустых": df.notna().sum().values,
            "Пропущено (%)": (df.isna().mean() * 100).round(1).values,
        })
        st.dataframe(type_df, use_container_width=True, hide_index=True)

    # ── Статистика ───────────────────────────────────────────────────────────

    if num_cols:
        with st.expander("Статистика числовых колонок"):
            st.dataframe(df[num_cols].describe().T.round(2), use_container_width=True)

    # ── Гистограммы числовых колонок ─────────────────────────────────────────

    if num_cols:
        st.divider()
        st.subheader("Распределение числовых колонок")

        cols_per_row = 3
        for i in range(0, len(num_cols), cols_per_row):
            row_cols = st.columns(cols_per_row)
            for j, col in enumerate(num_cols[i:i + cols_per_row]):
                with row_cols[j]:
                    fig, ax = plt.subplots(figsize=(4, 3))
                    ax.hist(df[col].dropna(), bins=30, color="#4472C4", edgecolor="white")
                    ax.set_title(col, fontsize=10)
                    ax.set_xlabel("")
                    st.pyplot(fig)
                    plt.close()

    # ── Топ-значения категориальных колонок ───────────────────────────────────

    if cat_cols:
        st.divider()
        st.subheader("Топ-значения категориальных колонок")

        cols_per_row = 3
        for i in range(0, min(len(cat_cols), 6), cols_per_row):
            row_cols = st.columns(cols_per_row)
            for j, col in enumerate(cat_cols[i:i + cols_per_row]):
                with row_cols[j]:
                    top = df[col].value_counts().head(10)
                    fig, ax = plt.subplots(figsize=(4, 3))
                    sns.barplot(x=top.values, y=top.index.astype(str), palette="Blues_d", ax=ax)
                    ax.set_title(col, fontsize=10)
                    ax.set_xlabel("Количество")
                    ax.set_ylabel("")
                    st.pyplot(fig)
                    plt.close()

    # ── Кастомный график ─────────────────────────────────────────────────────

    st.divider()
    st.subheader("Построить свой график")

    all_cols = df.columns.tolist()
    g1, g2, g3, g4 = st.columns(4)
    x_col = g1.selectbox("Ось X", all_cols, index=0)
    y_col = g2.selectbox("Ось Y", [None] + num_cols, index=0)
    chart_type = g3.selectbox("Тип графика", ["Гистограмма", "Bar", "Scatter", "Line", "Box"])
    color_col = g4.selectbox("Цвет (группировка)", [None] + cat_cols, index=0)

    if st.button("Построить"):
        fig, ax = plt.subplots(figsize=(10, 4))
        try:
            if chart_type == "Гистограмма":
                ax.hist(df[x_col].dropna(), bins=30, color="#4472C4", edgecolor="white")
                ax.set_xlabel(x_col)
            elif chart_type == "Bar" and y_col:
                data = df.groupby(x_col)[y_col].sum().sort_values(ascending=False).head(20)
                sns.barplot(x=data.index.astype(str), y=data.values, ax=ax)
                ax.set_xlabel(x_col)
                ax.set_ylabel(y_col)
                plt.xticks(rotation=45, ha="right")
            elif chart_type == "Scatter" and y_col:
                if color_col:
                    for val, grp in df.groupby(color_col):
                        ax.scatter(grp[x_col], grp[y_col], label=str(val), alpha=0.6, s=20)
                    ax.legend(fontsize=8)
                else:
                    ax.scatter(df[x_col], df[y_col], alpha=0.4, s=20, color="#4472C4")
                ax.set_xlabel(x_col)
                ax.set_ylabel(y_col)
            elif chart_type == "Line" and y_col:
                plot_df = df[[x_col, y_col]].dropna().sort_values(x_col)
                ax.plot(plot_df[x_col], plot_df[y_col], color="#4472C4")
                ax.set_xlabel(x_col)
                ax.set_ylabel(y_col)
                plt.xticks(rotation=45, ha="right")
            elif chart_type == "Box" and y_col:
                if color_col:
                    groups = [grp[y_col].dropna().values for _, grp in df.groupby(color_col)]
                    labels = [str(v) for v in df[color_col].unique()]
                    ax.boxplot(groups, labels=labels)
                else:
                    ax.boxplot(df[y_col].dropna())
                ax.set_ylabel(y_col)
            else:
                st.warning("Выберите числовую колонку для оси Y.")
                plt.close()
                st.stop()
            st.pyplot(fig)
        except Exception as e:
            st.error(f"Ошибка построения графика: {e}")
        finally:
            plt.close()

    # ── SQL-запрос к датасету ────────────────────────────────────────────────

    st.divider()
    st.subheader("SQL-запрос к датасету")
    st.caption("Таблица называется `df`. Пример: `SELECT * FROM df LIMIT 10`")

    sql = st.text_area("SQL", value="SELECT * FROM df LIMIT 10", height=80)
    if st.button("Выполнить SQL"):
        try:
            result = duckdb.query(sql).df()
            st.dataframe(result, use_container_width=True)
        except Exception as e:
            st.error(f"Ошибка SQL: {e}")


# ══════════════════════════════════════════════════════════════════════════════
# РЕЖИМ 2 — КОНВЕЙЕР (curated/)
# ══════════════════════════════════════════════════════════════════════════════

else:
    st.title("📊 Data Pipeline Dashboard")
    st.caption("Данные из конвейера: raw → processed → curated")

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
