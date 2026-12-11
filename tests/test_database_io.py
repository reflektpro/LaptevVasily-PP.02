"""Проверка импорта CSV и JSON в справочную базу SQLite и экспорта из неё."""

from pathlib import Path

import pytest

from calorie_calc import (
    connect_database,
    count_by_category,
    count_products,
    export_database,
    get_product,
    import_products,
    import_to_database,
    list_products,
)

_ROOT = Path(__file__).resolve().parents[1]
_CSV = _ROOT / "data" / "reference.csv"
_JSON = _ROOT / "data" / "reference.json"


def test_import_reference_csv_and_json_give_same_products() -> None:
    db_csv = connect_database()
    db_json = connect_database()
    assert import_to_database(db_csv, _CSV) == 110
    assert import_to_database(db_json, _JSON) == 110
    assert list_products(db_csv) == list_products(db_json)
    assert list_products(db_csv) == import_products(_CSV)


@pytest.mark.parametrize("suffix", [".csv", ".json", ".CSV"])
def test_round_trip_through_file(tmp_path: Path, suffix: str) -> None:
    db = connect_database()
    import_to_database(db, _CSV)
    path = export_database(db, tmp_path / f"reference{suffix}")
    assert path.exists()
    copy = connect_database()
    assert import_to_database(copy, path) == 110
    assert list_products(copy) == list_products(db)
    assert count_by_category(list_products(copy)) == count_by_category(
        import_products(_CSV)
    )


def test_import_appends_and_continues_ids(tmp_path: Path) -> None:
    first = tmp_path / "a.csv"
    second = tmp_path / "b.json"
    first.write_text(
        "name,kcal,protein,fat,carbs,category\nГречка,313,12.6,3.3,62.1,крупы и злаки\n",
        encoding="utf-8",
    )
    second.write_text(
        '[{"name": "Яблоко", "kcal": 47, "protein": 0.4, "fat": 0.4,'
        ' "carbs": 9.8, "category": "фрукты и ягоды"}]',
        encoding="utf-8",
    )
    db = connect_database()
    assert import_to_database(db, first) == 1
    assert import_to_database(db, second) == 1
    assert [(p.id, p.name) for p in list_products(db)] == [(1, "Гречка"), (2, "Яблоко")]
    assert get_product(db, "яблоко").category == "фрукты и ягоды"


def test_import_replace_all_restarts_ids(tmp_path: Path) -> None:
    small = tmp_path / "small.csv"
    small.write_text("name,kcal,protein,fat,carbs\nВода,0,0,0,0\n", encoding="utf-8")
    db = connect_database()
    import_to_database(db, _CSV)
    assert import_to_database(db, small, replace_all=True) == 1
    products = list_products(db)
    assert count_products(db) == 1
    assert (products[0].id, products[0].name, products[0].category) == (1, "Вода", "прочее")


def test_import_duplicate_rolls_back(tmp_path: Path) -> None:
    db = connect_database()
    import_to_database(db, _CSV)
    name = list_products(db)[0].name
    dup = tmp_path / "dup.csv"
    dup.write_text(
        f"name,kcal,protein,fat,carbs\nНовый продукт,10,1,1,1\n{name.upper()},1,1,1,1\n",
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="уже есть"):
        import_to_database(db, dup)
    assert count_products(db) == 110
    assert get_product(db, "Новый продукт") is None


def test_import_collects_row_errors(tmp_path: Path) -> None:
    path = tmp_path / "bad.csv"
    path.write_text(
        "name,kcal,protein,fat,carbs,category\n"
        "Гречка,313,12.6,3.3,62.1,крупы и злаки\n"
        "Плохой,abc,1,1,1,\n"
        "Неизвестный,10,1,1,1,космос\n",
        encoding="utf-8",
    )
    errors: list = []
    db = connect_database()
    assert import_to_database(db, path, errors) == 1
    assert [e.line for e in errors] == [3, 4]
    assert count_products(db) == 1


def test_export_one_category(tmp_path: Path) -> None:
    db = connect_database()
    import_to_database(db, _JSON)
    path = export_database(db, tmp_path / "fruits.json", category="Фрукты и ягоды")
    copy = connect_database()
    assert import_to_database(copy, path) == len(list_products(db, "фрукты и ягоды"))
    assert count_products(copy) >= 3
    assert {p.category for p in list_products(copy)} == {"фрукты и ягоды"}


def test_unsupported_extension(tmp_path: Path) -> None:
    db = connect_database()
    with pytest.raises(ValueError):
        import_to_database(db, tmp_path / "base.txt")
    with pytest.raises(ValueError):
        export_database(db, tmp_path / "base.xlsx")
    assert not (tmp_path / "base.xlsx").exists()
