"""Проверка поиска по справочной базе SQLite (search_products)."""

import math
from pathlib import Path

import pytest

from calorie_calc import (
    Product,
    connect_database,
    import_products,
    import_to_database,
    insert_product,
    list_products,
    search_products,
)

_ROOT = Path(__file__).resolve().parents[1]
_CSV = _ROOT / "data" / "reference.csv"


@pytest.fixture()
def db():
    connection = connect_database()
    import_to_database(connection, _CSV)
    yield connection
    connection.close()


def test_without_conditions_returns_all(db) -> None:
    assert search_products(db) == list_products(db)
    assert search_products(db, query="   ") == list_products(db)


def test_query_is_substring_case_insensitive(db) -> None:
    products = list_products(db)
    expected = [p for p in products if "мол" in p.name.casefold()]
    assert expected
    assert search_products(db, query="МОЛ") == expected
    assert search_products(db, query="  мол ") == expected


def test_query_finds_exact_product(db) -> None:
    name = list_products(db)[0].name
    found = search_products(db, query=name.upper())
    assert name in [p.name for p in found]


def test_query_wildcards_are_literal(db) -> None:
    products = list_products(db)
    assert search_products(db, query="%") == [p for p in products if "%" in p.name]
    assert search_products(db, query="_") == []
    insert_product(db, Product(500, "Сок 100%", 46, 0.5, 0.1, 10.1, "напитки"))
    assert [p.name for p in search_products(db, query="100%")] == ["Сок 100%"]


def test_category_filter(db) -> None:
    drinks = search_products(db, category="  НАПИТКИ ")
    assert drinks == list_products(db, "напитки")
    assert drinks and all(p.category == "напитки" for p in drinks)
    with pytest.raises(ValueError):
        search_products(db, category="космическая еда")


def test_kcal_range_inclusive_matches_python_filter(db) -> None:
    products = import_products(_CSV)
    low, high = sorted({p.kcal_per_100g for p in products})[3:5]
    found = search_products(db, min_kcal=low, max_kcal=high)
    assert found == [
        p for p in list_products(db) if low <= p.kcal_per_100g <= high
    ]
    assert {p.kcal_per_100g for p in found} == {low, high}


def test_one_sided_ranges(db) -> None:
    products = list_products(db)
    assert search_products(db, max_kcal=50) == [
        p for p in products if p.kcal_per_100g <= 50
    ]
    assert search_products(db, min_kcal=500) == [
        p for p in products if p.kcal_per_100g >= 500
    ]
    assert search_products(db, min_kcal=0) == products


def test_conditions_are_combined(db) -> None:
    products = list_products(db)
    expected = [
        p
        for p in products
        if p.category == "молочные продукты" and p.kcal_per_100g <= 100
    ]
    assert expected
    assert search_products(db, category="молочные продукты", max_kcal=100) == expected
    first = expected[0]
    found = search_products(
        db,
        query=first.name[:3],
        category="молочные продукты",
        min_kcal=first.kcal_per_100g,
        max_kcal=first.kcal_per_100g,
    )
    assert first in found
    assert all(p.kcal_per_100g == first.kcal_per_100g for p in found)


def test_nothing_found(db) -> None:
    assert search_products(db, query="несуществующий продукт") == []
    assert search_products(db, category="напитки", min_kcal=5000) == []
    assert search_products(connect_database(), query="гречка") == []


@pytest.mark.parametrize(
    "kwargs",
    [
        {"min_kcal": -1},
        {"max_kcal": -0.5},
        {"min_kcal": math.inf},
        {"max_kcal": math.nan},
        {"min_kcal": 200, "max_kcal": 100},
    ],
)
def test_invalid_bounds(db, kwargs) -> None:
    with pytest.raises(ValueError):
        search_products(db, **kwargs)


@pytest.mark.parametrize(
    "kwargs", [{"min_kcal": "100"}, {"max_kcal": True}, {"query": 5}]
)
def test_invalid_types(db, kwargs) -> None:
    with pytest.raises(TypeError):
        search_products(db, **kwargs)
