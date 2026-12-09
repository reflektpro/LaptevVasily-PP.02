"""Проверка схемы справочной базы продуктов в SQLite."""

import sqlite3

import pytest

from calorie_calc import (
    PRODUCT_CATEGORIES,
    SCHEMA_VERSION,
    connect_database,
    create_schema,
    list_categories,
    name_key,
)


def _tables(connection: sqlite3.Connection) -> set[str]:
    rows = connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
    return {row[0] for row in rows}


def _columns(connection: sqlite3.Connection, table: str) -> list[str]:
    return [row[1] for row in connection.execute(f"PRAGMA table_info({table})")]


def _insert(connection, name="Гречка", category_id=1, kcal=313.0):
    connection.execute(
        "INSERT INTO products (name, name_key, category_id, kcal, protein, fat, carbs)"
        " VALUES (?, ?, ?, ?, 12.6, 3.3, 62.1)",
        (name, name_key(name) or name, category_id, kcal),
    )


def test_schema_creates_tables_and_columns() -> None:
    db = connect_database()
    assert {"categories", "products"} <= _tables(db)
    assert _columns(db, "categories") == ["id", "name"]
    assert _columns(db, "products") == [
        "id", "name", "name_key", "category_id", "kcal", "protein", "fat", "carbs",
    ]
    db.close()


def test_categories_filled_in_order() -> None:
    db = connect_database()
    assert list_categories(db) == PRODUCT_CATEGORIES
    row = db.execute("SELECT id FROM categories WHERE name = 'овощи'").fetchone()
    assert row["id"] == PRODUCT_CATEGORIES.index("овощи") + 1
    db.close()


def test_schema_version_and_foreign_keys() -> None:
    db = connect_database()
    assert db.execute("PRAGMA user_version").fetchone()[0] == SCHEMA_VERSION
    assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
    db.close()


def test_create_schema_is_idempotent(tmp_path) -> None:
    path = tmp_path / "reference.db"
    connect_database(path).close()
    db = connect_database(path)
    create_schema(db)
    assert list_categories(db) == PRODUCT_CATEGORIES
    db.close()
    assert path.exists()


def test_product_row_inserted_and_read() -> None:
    db = connect_database()
    _insert(db)
    row = db.execute(
        "SELECT p.name, c.name AS category, p.kcal FROM products p"
        " JOIN categories c ON c.id = p.category_id"
    ).fetchone()
    assert (row["name"], row["category"], row["kcal"]) == ("Гречка", "крупы и злаки", 313.0)
    db.close()


def test_product_name_unique_case_insensitive() -> None:
    db = connect_database()
    _insert(db, "Гречка")
    with pytest.raises(sqlite3.IntegrityError):
        _insert(db, "  ГРЕЧКА ")
    db.close()


@pytest.mark.parametrize("name, category_id, kcal", [
    ("Гречка", 999, 313.0),
    ("Гречка", 1, -1.0),
    ("   ", 1, 10.0),
])
def test_schema_rejects_invalid_rows(name, category_id, kcal) -> None:
    db = connect_database()
    with pytest.raises(sqlite3.IntegrityError):
        _insert(db, name, category_id, kcal)
    db.close()


def test_name_key_ignores_case_and_spaces() -> None:
    assert name_key("  Куриное   ФИЛЕ ") == "куриное филе"
    assert name_key("Гречка") == name_key("ГРЕЧКА")


def test_category_in_use_cannot_be_deleted() -> None:
    db = connect_database()
    _insert(db)
    with pytest.raises(sqlite3.IntegrityError):
        db.execute("DELETE FROM categories WHERE id = 1")
    db.close()


def test_unsupported_schema_version_rejected(tmp_path) -> None:
    path = tmp_path / "future.db"
    raw = sqlite3.connect(path)
    raw.execute("PRAGMA user_version = 99")
    raw.close()
    with pytest.raises(ValueError, match="версия схемы"):
        connect_database(path)
