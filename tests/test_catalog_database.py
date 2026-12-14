"""Проверка интеграции справочной базы SQLite с ProductCatalog и калькулятором."""

from pathlib import Path

import pytest

from calorie_calc import (
    MealEntry,
    Product,
    ProductCatalog,
    check_database,
    connect_database,
    count_products,
    get_product,
    import_to_database,
    list_products,
    replace_products,
    total_nutrients,
)

_ROOT = Path(__file__).resolve().parents[1]
_REFERENCE = _ROOT / "data" / "reference.csv"
_PRODUCTS = _ROOT / "data" / "products.csv"


@pytest.fixture()
def db():
    connection = connect_database()
    import_to_database(connection, _REFERENCE)
    yield connection
    connection.close()


def test_from_database_reads_all_products(db) -> None:
    catalog = ProductCatalog.from_database(db)
    assert len(catalog) == 110
    assert list(catalog.products) == list_products(db)


def test_from_empty_database() -> None:
    connection = connect_database()
    catalog = ProductCatalog.from_database(connection)
    assert len(catalog) == 0
    assert catalog.add_product("Тест", 100, 1, 2, 3).id == 1
    connection.close()


def test_new_product_id_follows_database(db) -> None:
    catalog = ProductCatalog.from_database(db)
    product = catalog.add_product("Новый продукт", 50, 1, 1, 10, "овощи")
    assert product.id == 111
    assert product.category == "овощи"


def test_find_by_category(db) -> None:
    catalog = ProductCatalog.from_database(db)
    vegetables = catalog.find_by_category("  Овощи ")
    assert vegetables
    assert list(vegetables) == list_products(db, "овощи")
    assert all(p.category == "овощи" for p in vegetables)
    with pytest.raises(ValueError):
        catalog.find_by_category("космическая еда")


def test_find_by_category_in_file_catalog() -> None:
    catalog = ProductCatalog(_PRODUCTS)
    assert catalog.find_by_category("прочее") == catalog.products


def test_save_to_database_round_trip() -> None:
    catalog = ProductCatalog(_REFERENCE)
    connection = connect_database()
    assert catalog.save_to_database(connection) == 110
    restored = ProductCatalog.from_database(connection)
    assert restored.products == catalog.products
    assert check_database(connection) == []
    connection.close()


def test_save_to_database_replaces_edited_catalog(db) -> None:
    catalog = ProductCatalog.from_database(db)
    first, second = catalog.products[:2]
    catalog.remove_product(first.id)
    catalog.update_product(second.id, second.name, 123, 5, 1, 22)
    added = catalog.add_product("Пирог домашний", 250, 6, 10, 34, "хлеб и выпечка")

    assert catalog.save_to_database(db) == 110
    assert count_products(db) == 110
    assert get_product(db, first.name) is None
    assert get_product(db, second.name).kcal_per_100g == 123
    assert get_product(db, "пирог ДОМАШНИЙ") == added
    assert ProductCatalog.from_database(db).products == catalog.products
    assert check_database(db) == []


def test_replace_products_rolls_back(db) -> None:
    before = list_products(db)
    products = [
        Product(1, "Яблоко тест", 50, 0, 0, 12, "фрукты и ягоды"),
        Product(2, "яблоко  ТЕСТ", 50, 0, 0, 12, "фрукты и ягоды"),
    ]
    with pytest.raises(ValueError):
        replace_products(db, products)
    assert list_products(db) == before


def test_calculator_with_database_catalog(db) -> None:
    file_catalog = ProductCatalog(_PRODUCTS)
    db_catalog = ProductCatalog.from_database(db)
    for product in file_catalog.products:
        found = db_catalog.find_by_name(product.name)[0]
        assert found.name == product.name
        assert db_catalog.calculate_portion(found, 150) == file_catalog.calculate_portion(product, 150)

    oats = db_catalog.find_by_name("овсяные")[0]
    entries = [MealEntry(oats, 50, "завтрак"), MealEntry(oats, 30, "перекус")]
    total = total_nutrients(entries)
    assert total == db_catalog.calculate_portion(oats, 80)


def test_database_file_with_catalog(tmp_path) -> None:
    path = tmp_path / "reference.db"
    connection = connect_database(path)
    catalog = ProductCatalog(_REFERENCE)
    catalog.add_product("Сырники", 220, 15, 9, 20, "молочные продукты")
    catalog.save_to_database(connection)
    connection.close()

    connection = connect_database(path)
    restored = ProductCatalog.from_database(connection)
    assert restored.products == catalog.products
    assert restored.find_by_name("сырники")[0].category == "молочные продукты"
    connection.close()
