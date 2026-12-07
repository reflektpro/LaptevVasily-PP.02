"""Тесты категории продукта в модели, импорте, экспорте и каталоге (день 33)."""

from pathlib import Path

import pytest

from calorie_calc import (
    DEFAULT_CATEGORY,
    EXPORT_FIELDS,
    Product,
    ProductCatalog,
    import_products,
    import_products_json,
    load_products,
    save_products,
)

DATA = Path(__file__).resolve().parents[1] / "data"


def _write(path: Path, text: str) -> Path:
    path.write_text(text, encoding="utf-8")
    return path


def test_product_default_category() -> None:
    assert Product(1, "Соль", 0, 0, 0, 0).category == DEFAULT_CATEGORY


def test_product_category_normalized() -> None:
    product = Product(1, "Яблоко", 52, 0.3, 0.2, 14, "  Фрукты И Ягоды ")
    assert product.category == "фрукты и ягоды"
    assert product == Product(1, "Яблоко", 52, 0.3, 0.2, 14, "фрукты и ягоды")


@pytest.mark.parametrize("value", [None, "", "  "])
def test_product_empty_category_is_default(value) -> None:
    assert Product(1, "Соль", 0, 0, 0, 0, value).category == DEFAULT_CATEGORY


def test_product_unknown_category_rejected() -> None:
    with pytest.raises(ValueError, match="неизвестная категория"):
        Product(1, "Бургер", 250, 12, 11, 25, "фастфуд")


def test_csv_with_category_column(tmp_path) -> None:
    path = _write(
        tmp_path / "p.csv",
        "name,kcal,protein,fat,carbs,category\n"
        "Гречка,313,12.6,3.3,62.1,Крупы и злаки\n"
        "Соль,0,0,0,0,\n",
    )
    errors = []
    products = import_products(path, errors)
    assert errors == []
    assert [p.category for p in products] == ["крупы и злаки", "прочее"]


def test_csv_semicolon_with_category(tmp_path) -> None:
    path = _write(
        tmp_path / "p.csv",
        "name;kcal;protein;fat;carbs;category\nМолоко;52;2,8;2,5;4,7;молочные продукты\n",
    )
    (product,) = import_products(path)
    assert product.category == "молочные продукты"
    assert product.protein_per_100g == 2.8


def test_csv_without_category_column_gives_default(tmp_path) -> None:
    path = _write(tmp_path / "p.csv", "name,kcal,protein,fat,carbs\nЯблоко,52,0.3,0.2,14\n")
    (product,) = import_products(path)
    assert product.category == DEFAULT_CATEGORY


def test_csv_unknown_category_row_skipped(tmp_path) -> None:
    path = _write(
        tmp_path / "p.csv",
        "name,kcal,protein,fat,carbs,category\n"
        "Бургер,250,12,11,25,фастфуд\n"
        "Яблоко,52,0.3,0.2,14,фрукты и ягоды\n",
    )
    errors = []
    products = import_products(path, errors)
    assert [(p.id, p.name) for p in products] == [(1, "Яблоко")]
    assert len(errors) == 1
    assert errors[0].line == 2
    assert "category" in errors[0].message
    assert "фастфуд" in errors[0].message


def test_json_with_and_without_category(tmp_path) -> None:
    path = _write(
        tmp_path / "p.json",
        '{"products": ['
        '{"name": "Яйцо", "kcal": 157, "protein": 12.7, "fat": 11.5, "carbs": 0.7, "category": "ЯЙЦА"},'
        '{"name": "Соль", "kcal": 0, "protein": 0, "fat": 0, "carbs": 0}'
        "]}",
    )
    errors = []
    products = import_products_json(path, errors)
    assert errors == []
    assert [p.category for p in products] == ["яйца", "прочее"]


@pytest.mark.parametrize("value", ['"фастфуд"', "5", "true"])
def test_json_bad_category_item_skipped(tmp_path, value) -> None:
    path = _write(
        tmp_path / "p.json",
        '[{"name": "Бургер", "kcal": 250, "protein": 12, "fat": 11, "carbs": 25, "category": '
        + value
        + '}, {"name": "Соль", "kcal": 0, "protein": 0, "fat": 0, "carbs": 0}]',
    )
    errors = []
    products = import_products_json(path, errors)
    assert [(p.id, p.name) for p in products] == [(1, "Соль")]
    assert len(errors) == 1
    assert errors[0].item == 1
    assert "category" in errors[0].message


def test_export_fields_include_category() -> None:
    assert EXPORT_FIELDS[-1] == "category"


@pytest.mark.parametrize("name", ["out.csv", "out.json"])
def test_category_survives_export_round_trip(tmp_path, name) -> None:
    products = [
        Product(1, "Гречка", 313, 12.6, 3.3, 62.1, "крупы и злаки"),
        Product(2, "Соль", 0, 0, 0, 0),
    ]
    loaded = load_products(save_products(products, tmp_path / name))
    assert loaded == products


def test_data_files_without_category_load_as_default() -> None:
    for name in ("products.csv", "products.json"):
        products = load_products(DATA / name)
        assert products
        assert {p.category for p in products} == {DEFAULT_CATEGORY}


def test_catalog_add_and_update_category(tmp_path) -> None:
    catalog = ProductCatalog(DATA / "products.csv")
    kiwi = catalog.add_product("Киви", 47, 0.8, 0.4, 8.1, "Фрукты и ягоды")
    assert kiwi.category == "фрукты и ягоды"
    plain = catalog.add_product("Соль", 0, 0, 0, 0)
    assert plain.category == DEFAULT_CATEGORY

    kept = catalog.update_product(kiwi.id, "Киви зелёный", 47, 0.8, 0.4, 8.1)
    assert kept.category == "фрукты и ягоды"
    changed = catalog.update_product(plain.id, "Соль", 0, 0, 0, 0, "прочее")
    assert changed.category == "прочее"

    with pytest.raises(ValueError, match="неизвестная категория"):
        catalog.add_product("Бургер", 250, 12, 11, 25, "фастфуд")
    assert not catalog.find_by_name("бургер")

    reloaded = ProductCatalog(catalog.save(tmp_path / "catalog.json"))
    assert [p.category for p in reloaded.products][-2:] == ["фрукты и ягоды", "прочее"]
