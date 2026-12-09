"""Схема справочной базы продуктов в SQLite (тема 2)."""

import sqlite3
from pathlib import Path

from calorie_calc.categories import PRODUCT_CATEGORIES

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0)
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
    name_key    TEXT NOT NULL UNIQUE CHECK (length(name_key) > 0),
    category_id INTEGER NOT NULL REFERENCES categories (id),
    kcal        REAL NOT NULL CHECK (kcal >= 0),
    protein     REAL NOT NULL CHECK (protein >= 0),
    fat         REAL NOT NULL CHECK (fat >= 0),
    carbs       REAL NOT NULL CHECK (carbs >= 0)
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products (category_id);
"""


def name_key(name: str) -> str:
    """Ключ уникальности названия продукта для столбца products.name_key.

    Лишние пробелы убираются, регистр не учитывается (casefold), поэтому
    «Гречка» и «  ГРЕЧКА » дают один ключ. Встроенное в SQLite сравнение
    NOCASE работает только для латиницы, поэтому ключ считает Python.
    """
    return " ".join(name.split()).casefold()


def connect_database(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Открыть справочную базу SQLite и подготовить схему.

    По умолчанию база создаётся в памяти. Включается проверка внешних
    ключей, строки результата доступны по именам столбцов
    (sqlite3.Row). Схема создаётся через create_schema.
    """
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        create_schema(connection)
    except Exception:
        connection.close()
        raise
    return connection


def create_schema(connection: sqlite3.Connection) -> None:
    """Создать таблицы categories и products и заполнить категории.

    Повторный вызов безопасен: таблицы и категории не дублируются.
    Категории получают id по порядку PRODUCT_CATEGORIES, начиная с 1.
    Версия схемы записывается в PRAGMA user_version; база с другой
    ненулевой версией схемы отклоняется с ValueError.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, SCHEMA_VERSION):
        raise ValueError(f"неподдерживаемая версия схемы справочника: {version}")
    with connection:
        connection.executescript(SCHEMA_SQL)
        connection.executemany(
            "INSERT OR IGNORE INTO categories (id, name) VALUES (?, ?)",
            [(i, name) for i, name in enumerate(PRODUCT_CATEGORIES, start=1)],
        )
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def list_categories(connection: sqlite3.Connection) -> tuple[str, ...]:
    """Вернуть названия категорий из базы в порядке их id."""
    rows = connection.execute("SELECT name FROM categories ORDER BY id")
    return tuple(row[0] for row in rows)
