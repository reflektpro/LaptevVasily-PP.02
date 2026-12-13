"""Проверка целостности справочной базы SQLite (день 39)."""

import math
from pathlib import Path

import pytest

from calorie_calc import (
    Product,
    check_database,
    check_product,
    connect_database,
    import_to_database,
)

_REFERENCE = Path(__file__).resolve().parents[1] / "data" / "reference.csv"


@pytest.fixture
def db():
    connection = connect_database()
    import_to_database(connection, _REFERENCE)
    yield connection
    connection.close()


def _first_two(connection):
    return [row[0] for row in connection.execute("SELECT id FROM products ORDER BY id LIMIT 2")]


def test_empty_database_is_clean() -> None:
    connection = connect_database()
    assert check_database(connection) == []
    connection.close()


def test_reference_database_is_clean(db) -> None:
    assert check_database(db) == []


def test_file_database_is_clean_after_reopen(tmp_path) -> None:
    path = tmp_path / "reference.db"
    connection = connect_database(path)
    import_to_database(connection, _REFERENCE)
    connection.close()
    connection = connect_database(path)
    assert check_database(connection) == []
    connection.close()


def test_wrong_name_key_is_reported(db) -> None:
    first, _ = _first_two(db)
    with db:
        db.execute("UPDATE products SET name_key = 'не то' WHERE id = ?", (first,))
    problems = check_database(db)
    assert len(problems) == 1
    assert f"id {first}" in problems[0] and "name_key" in problems[0]


def test_duplicate_name_is_reported(db) -> None:
    first, second = _first_two(db)
    name = db.execute("SELECT name FROM products WHERE id = ?", (first,)).fetchone()[0]
    with db:
        db.execute(
            "UPDATE products SET name = ?, name_key = 'другой ключ' WHERE id = ?",
            (name.upper(), second),
        )
    problems = check_database(db)
    assert any(f"повторяет продукт id {first}" in p for p in problems)


def test_name_with_spaces_is_reported(db) -> None:
    first, _ = _first_two(db)
    with db:
        db.execute("UPDATE products SET name = '  ' || name || ' ' WHERE id = ?", (first,))
    assert any("лишние пробелы" in p for p in check_database(db))


def test_infinite_kcal_is_reported(db) -> None:
    first, _ = _first_two(db)
    with db:
        db.execute("UPDATE products SET kcal = ? WHERE id = ?", (math.inf, first))
    problems = check_database(db)
    assert len(problems) == 1
    assert "конечными числами" in problems[0]


def test_missing_category_is_reported(db) -> None:
    first, _ = _first_two(db)
    db.execute("PRAGMA foreign_keys = OFF")
    with db:
        db.execute("UPDATE products SET category_id = 99 WHERE id = ?", (first,))
    problems = check_database(db)
    assert f"продукт id {first}: ссылка на несуществующую категорию" in problems


def test_renamed_category_is_reported(db) -> None:
    with db:
        db.execute("UPDATE categories SET name = 'крупы' WHERE id = 1")
    assert "категории в базе не совпадают с PRODUCT_CATEGORIES" in check_database(db)


def test_schema_version_is_reported(db) -> None:
    db.execute("PRAGMA user_version = 7")
    assert any("версия схемы 7" in p for p in check_database(db))


def test_implausible_values_are_reported(db) -> None:
    with db:
        db.execute(
            "INSERT INTO products (id, name, name_key, category_id, kcal, protein, fat, carbs)"
            " VALUES (500, 'Ошибка', 'ошибка', 13, 900, 60, 50, 10)"
        )
    problems = [p for p in check_database(db) if "id 500" in p]
    assert len(problems) == 2
    assert any("сумма БЖУ 120 г" in p for p in problems)
    assert any("не согласуется с БЖУ" in p for p in problems)


def test_check_does_not_change_database(db) -> None:
    before = db.execute("SELECT * FROM products ORDER BY id").fetchall()
    check_database(db)
    after = db.execute("SELECT * FROM products ORDER BY id").fetchall()
    assert [tuple(r) for r in before] == [tuple(r) for r in after]


def test_check_product_accepts_plausible_product() -> None:
    assert check_product(Product(1, "Гречка", 343, 13.3, 3.4, 72.6, "крупы и злаки")) == []
    assert check_product(Product(2, "Вода", 0, 0, 0, 0, "напитки")) == []


def test_check_product_tolerance_boundary() -> None:
    assert check_product(Product(1, "Сахар", 415, 0, 0, 100)) == []
    assert check_product(Product(2, "Белок", 75, 15, 0, 0)) == []
    assert len(check_product(Product(3, "Белок", 76, 15, 0, 0))) == 1


def test_check_product_rejects_non_product() -> None:
    with pytest.raises(TypeError):
        check_product({"name": "Гречка"})
