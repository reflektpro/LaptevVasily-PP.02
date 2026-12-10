"""Проверка записи и чтения продуктов в справочной базе SQLite."""

from pathlib import Path

import pytest

from calorie_calc import (
    Product,
    connect_database,
    count_by_category,
    count_products,
    get_product,
    import_products,
    insert_product,
    insert_products,
    list_products,
)

_ROOT = Path(__file__).resolve().parents[1]


def _product(pid=1, name="Гречка", category="крупы и злаки", kcal=313.0):
    return Product(pid, name, kcal, 12.6, 3.3, 62.1, category)


def test_insert_and_get_product() -> None:
    db = connect_database()
    product = _product()
    assert insert_product(db, product) == 1
    assert count_products(db) == 1
    assert get_product(db, "Гречка") == product


def test_get_product_ignores_case_and_spaces() -> None:
    db = connect_database()
    insert_product(db, _product())
    assert get_product(db, "  гРЕЧКА ") == _product()
    assert get_product(db, "Рис") is None


def test_reference_base_round_trip() -> None:
    errors = []
    products = import_products(_ROOT / "data" / "reference.csv", errors)
    assert errors == []
    db = connect_database()
    assert insert_products(db, products) == len(products) == 110
    assert count_products(db) == 110
    assert list_products(db) == sorted(products, key=lambda p: p.id)
    assert count_by_category(list_products(db)) == count_by_category(products)


def test_duplicate_name_rolls_back_whole_batch() -> None:
    db = connect_database()
    insert_product(db, _product())
    batch = [_product(2, "Рис", kcal=344.0), _product(3, "ГРЕЧКА")]
    with pytest.raises(ValueError, match="уже есть"):
        insert_products(db, batch)
    assert count_products(db) == 1
    assert get_product(db, "Рис") is None


def test_duplicate_id_rejected() -> None:
    db = connect_database()
    insert_product(db, _product())
    with pytest.raises(ValueError, match="id 1"):
        insert_product(db, _product(1, "Рис"))
    assert count_products(db) == 1


def test_insert_requires_product() -> None:
    db = connect_database()
    with pytest.raises(TypeError):
        insert_product(db, {"name": "Гречка"})
    assert count_products(db) == 0


def test_list_products_by_category() -> None:
    db = connect_database()
    insert_products(
        db,
        [
            _product(1, "Гречка"),
            _product(2, "Яблоко", "фрукты и ягоды", 52.0),
            _product(3, "Рис", kcal=344.0),
        ],
    )
    assert [p.name for p in list_products(db, "  КРУПЫ и злаки ")] == ["Гречка", "Рис"]
    assert [p.name for p in list_products(db, "фрукты и ягоды")] == ["Яблоко"]
    assert list_products(db, "напитки") == []
    with pytest.raises(ValueError):
        list_products(db, "космическая еда")


def test_products_persist_in_file(tmp_path) -> None:
    path = tmp_path / "reference.db"
    db = connect_database(path)
    insert_product(db, _product())
    db.close()
    db = connect_database(path)
    assert list_products(db) == [_product()]
    db.close()
