"""Тесты расширенной справочной базы продуктов с категориями (день 34)."""

from pathlib import Path

import pytest

from calorie_calc import (
    DEFAULT_CATEGORY,
    PRODUCT_CATEGORIES,
    Product,
    count_by_category,
    import_products,
    import_products_json,
    load_products,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def _nutrients(product: Product) -> tuple[float, float, float, float]:
    return (
        product.kcal_per_100g,
        product.protein_per_100g,
        product.fat_per_100g,
        product.carbs_per_100g,
    )


@pytest.mark.parametrize("name", ["reference.csv", "reference.json"])
def test_reference_files_load_without_errors(name: str) -> None:
    errors: list = []
    products = load_products(DATA / name, errors)
    assert errors == []
    assert len(products) == 110


def test_reference_csv_and_json_match() -> None:
    assert import_products(DATA / "reference.csv") == import_products_json(DATA / "reference.json")


def test_reference_names_are_unique() -> None:
    names = [p.name.casefold() for p in load_products(DATA / "reference.csv")]
    assert len(names) == len(set(names))


def test_reference_every_category_has_products() -> None:
    counts = count_by_category(load_products(DATA / "reference.csv"))
    assert list(counts) == list(PRODUCT_CATEGORIES)
    for category, count in counts.items():
        assert count >= 3, category
    assert sum(counts.values()) == 110


def test_reference_is_ordered_by_category() -> None:
    order = [PRODUCT_CATEGORIES.index(p.category) for p in load_products(DATA / "reference.csv")]
    assert order == sorted(order)


def test_topic1_base_is_part_of_reference() -> None:
    reference = {p.name: p for p in load_products(DATA / "reference.csv")}
    for product in load_products(DATA / "products.csv"):
        assert product.name in reference, product.name
        assert _nutrients(reference[product.name]) == _nutrients(product), product.name
        assert reference[product.name].category != DEFAULT_CATEGORY, product.name


def test_reference_kcal_matches_macronutrients() -> None:
    for product in load_products(DATA / "reference.csv"):
        estimate = 4 * product.protein_per_100g + 9 * product.fat_per_100g + 4 * product.carbs_per_100g
        assert abs(product.kcal_per_100g - estimate) <= max(15.0, 0.12 * product.kcal_per_100g), product.name


def test_count_by_category_counts_and_keeps_empty() -> None:
    products = [
        Product(1, "Яблоко", 52, 0.3, 0.2, 14, "фрукты и ягоды"),
        Product(2, "Груша", 47, 0.4, 0.3, 10.3, "Фрукты и ягоды"),
        Product(3, "Соль", 0, 0, 0, 0),
    ]
    counts = count_by_category(products)
    assert counts["фрукты и ягоды"] == 2
    assert counts[DEFAULT_CATEGORY] == 1
    assert counts["овощи"] == 0
    assert list(counts) == list(PRODUCT_CATEGORIES)


def test_count_by_category_empty_list() -> None:
    assert count_by_category([]) == dict.fromkeys(PRODUCT_CATEGORIES, 0)


def test_count_by_category_rejects_unknown_category() -> None:
    class Item:
        category = "космическая еда"

    with pytest.raises(ValueError):
        count_by_category([Item()])
