# Data Pipeline Project

Автоматизированный конвейер сбора, очистки и аналитики данных.

## Стек технологий

| Слой | Инструменты |
|---|---|
| Источники | pandas, sqlite3, sqlalchemy, requests, json |
| Оркестрация | Apache Airflow |
| Хранение | Локальная ФС (raw / processed / curated) |
| Трансформации | pandas, pyarrow |
| Аналитика | DuckDB |
| Визуализация | matplotlib, seaborn, Jupyter Notebook, Streamlit |

## Структура проекта

```
data_pipeline/
├── raw/                  # Сырые данные из источников (CSV, JSON, SQLite)
├── processed/            # Очищенные данные в формате Parquet
├── curated/              # Витрины данных, агрегации
├── dags/                 # DAG-файлы Apache Airflow
│   └── pipeline_dag.py
├── scripts/              # Скрипты ETL
│   ├── ingest.py         # Сбор данных
│   ├── transform.py      # Очистка и трансформация
│   ├── aggregate.py      # Агрегация, витрины
│   └── generate_data.py  # Генерация тестовых данных
├── notebooks/            # Jupyter-ноутбуки для анализа
├── streamlit_app/        # Дашборд Streamlit
│   └── app.py
├── tests/                # Тесты
├── reports/              # Отчёты и презентации
├── requirements.txt
└── README.md
```

## Быстрый старт

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Генерация тестовых данных

```bash
python scripts/generate_data.py
```

### 3. Запуск конвейера вручную (без Airflow)

```bash
python scripts/ingest.py
python scripts/transform.py
python scripts/aggregate.py
```

### 4. Запуск через Airflow

```bash
# Инициализация базы Airflow
airflow db init

# Копировать DAG
cp dags/pipeline_dag.py $AIRFLOW_HOME/dags/

# Запустить планировщик и веб-сервер
airflow scheduler &
airflow webserver --port 8080
```

### 5. Streamlit-дашборд

```bash
streamlit run streamlit_app/app.py
```

## Описание этапов

### Неделя 1–2 — Архитектура и окружение
- Проектирование схемы данных
- Настройка Airflow
- Генерация синтетических данных

### Неделя 3–4 — Ingestion (сбор данных)
- REST API → JSON → `raw/`
- SQLite/PostgreSQL → CSV → `raw/`
- Плоские файлы → `raw/`

### Неделя 5–6 — Transform (очистка)
- Приведение типов, дедупликация
- Обработка пропусков и выбросов
- Сохранение в Parquet → `processed/`
- DAG в Airflow

### Неделя 7 — Aggregation (витрины)
- Агрегации по ключевым метрикам
- DuckDB-запросы
- Результаты → `curated/`

### Неделя 8 — Визуализация и отчёт
- Streamlit-дашборд
- Jupyter-ноутбук с анализом
- Финальный отчёт и презентация

## Соглашения по именованию файлов

```
raw/      <source>_<entity>_<YYYY-MM-DD>.csv / .json
processed/<entity>_clean_<YYYY-MM-DD>.parquet
curated/  <mart_name>_<YYYY-MM-DD>.parquet
```
