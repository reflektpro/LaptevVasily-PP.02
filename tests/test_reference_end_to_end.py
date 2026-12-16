"""Сквозные тесты справочника: файл → SQLite → поиск → каталог → рацион → отчёт (день 42)."""

import csv
import sqlite3
from pathlib import Path

import pytest

from calorie_calc import (
    MealEntry,
    PRODUCT_CATEGORIES,
    ProductCatalog,
    check_database,
    compare_with_norm,
    connect_database,
    count_by_category,
    count_products,
    daily_norm,
    export_database,
    export_report_csv,
    export_report_text,
    get_product,
    import_to_database,
    list_products,
    search_products,
    total_nutrients,
)
from calorie_calc.cli import run

DATA = Path(__file__).resolve().parents[1] / "data"

# гречневая крупа 60 г, куриная грудка 150 г, банан 120 г
DIARY = [
    ("Гречневая крупа", 60, "завтрак"),
    ("Куриная грудка", 150, "обед"),
    ("Банан", 120, "перекус"),
]
TOTAL_KCAL = 464.1  # 187.8 + 169.5 + 106.8
NORM = 2594.31  # м, 70 кг, 175 см, 25 лет, средняя активность
NORM_ANSWERS = ["10", "м", "70", "175", "25", "средняя"]


def _exact(products, name):
    found = [p for p in products if p.name == name]
    assert len(found) == 1, name
    return found[0]


def _reference_db(path) -> sqlite3.Connection:
    connection = connect_database(path)
    errors = []
    assert import_to_database(connection, DATA / "reference.csv", errors) == 110
    assert errors == []
    return connection


def _run_menu(monkeypatch, capsys, answers, catalog=None) -> str:
    items = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(items))
    run(catalog if catalog is not None else ProductCatalog())
    return capsys.readouterr().out


def _diary_answers(catalog: ProductCatalog) -> list[str]:
    answers = []
    for name, grams, meal in DIARY:
        answers += ["4", name]
        found = catalog.find_by_name(name)
        if len(found) > 1:
            answers.append(str([p.name for p in found].index(name) + 1))
        answers += [str(grams), meal]
    return answers


def test_api_scenario_file_to_report(tmp_path) -> None:
    db_path = tmp_path / "reference.sqlite"
    connection = _reference_db(db_path)
    try:
        assert check_database(connection) == []
        fruits = search_products(connection, None, "фрукты и ягоды", 80, 100)
        assert "Банан" in [p.name for p in fruits]
        assert all(80 <= p.kcal_per_100g <= 100 for p in fruits)
        catalog = ProductCatalog.from_database(connection)
    finally:
        connection.close()

    assert len(catalog) == 110
    entries = [MealEntry(_exact(catalog.products, n), g, m) for n, g, m in DIARY]
    total = total_nutrients(entries)
    assert total.kcal == pytest.approx(TOTAL_KCAL, abs=0.05)

    file_catalog = ProductCatalog(DATA / "reference.csv")
    file_entries = [MealEntry(_exact(file_catalog.products, n), g, m) for n, g, m in DIARY]
    assert total_nutrients(file_entries) == total

    norm = daily_norm("м", 70, 175, 25, "средняя")
    assert norm == pytest.approx(NORM)
    result = compare_with_norm(total.kcal, norm)
    assert result["status"] == "остаток"
    assert result["remaining"] == pytest.approx(NORM - TOTAL_KCAL, abs=0.05)

    text = export_report_text(entries, tmp_path / "day.txt").read_text(encoding="utf-8")
    for name, _, _ in DIARY:
        assert name in text
    with export_report_csv(entries, tmp_path / "day.csv").open(encoding="utf-8") as file:
        rows = list(csv.reader(file))
    cells = {cell for row in rows for cell in row}
    for name, _, _ in DIARY:
        assert name in cells


@pytest.mark.parametrize("suffix", [".csv", ".json"])
def test_database_export_import_cycle(tmp_path, suffix) -> None:
    source = _reference_db(tmp_path / "a.sqlite")
    target = connect_database(tmp_path / "b.sqlite")
    try:
        exported = export_database(source, tmp_path / ("reference" + suffix))
        assert import_to_database(target, exported) == 110
        assert list_products(target) == list_products(source)
        assert check_database(target) == []
        for category in PRODUCT_CATEGORIES:
            assert list_products(target, category) == list_products(source, category)
        dairy = export_database(source, tmp_path / ("dairy" + suffix), "молочные продукты")
        assert import_to_database(target, dairy, replace_all=True) == len(
            list_products(source, "молочные продукты")
        )
        assert {p.category for p in list_products(target)} == {"молочные продукты"}
    finally:
        source.close()
        target.close()


def test_catalog_changes_saved_and_found_in_database(tmp_path) -> None:
    db_path = tmp_path / "reference.sqlite"
    connection = _reference_db(db_path)
    try:
        catalog = ProductCatalog.from_database(connection)
    finally:
        connection.close()

    added = catalog.add_product("Киноа варёная", 120, 4.4, 1.9, 21.3, category="Крупы и злаки")
    assert added.id == 111
    banana = _exact(catalog.products, "Банан")
    catalog.remove_product(banana.id)

    connection = connect_database(db_path)
    try:
        assert catalog.save_to_database(connection) == 110
    finally:
        connection.close()

    connection = connect_database(db_path)
    try:
        assert count_products(connection) == 110
        assert check_database(connection) == []
        assert get_product(connection, "  КИНОА  варёная ") == added
        assert get_product(connection, "банан") is None
        found = search_products(connection, "киноа", "крупы и злаки", 100, 130)
        assert [p.name for p in found] == ["Киноа варёная"]
        reloaded = ProductCatalog.from_database(connection)
    finally:
        connection.close()
    assert reloaded.products == catalog.products
    assert count_by_category(reloaded.products) == count_by_category(catalog.products)
    portion = reloaded.calculate_portion(added, 200)
    assert portion.kcal == pytest.approx(240)


def test_menu_scenario_file_database_diary_report(monkeypatch, capsys, tmp_path) -> None:
    db_path = tmp_path / "menu.sqlite"
    report = tmp_path / "day.txt"
    file_catalog = ProductCatalog(DATA / "reference.json")
    answers = (
        ["1", str(DATA / "reference.json"), "16", str(db_path), "15", str(db_path)]
        + ["12", "фрукты и ягоды", "13", "", "мясо и птица", "100", "120", "14"]
        + _diary_answers(file_catalog)
        + ["5"]
        + NORM_ANSWERS
        + ["11", str(report), "0"]
    )
    out = _run_menu(monkeypatch, capsys, answers)

    assert "Загружено продуктов: 110." in out
    assert "Сохранено продуктов в базу: 110." in out
    assert "Загружено продуктов из базы: 110." in out
    assert "Проверка базы нашла проблем" not in out
    fruits = file_catalog.find_by_category("фрукты и ягоды")
    assert f"Продуктов в категории: {len(fruits)}." in out
    meat = [p for p in file_catalog.find_by_category("мясо и птица") if 100 <= p.kcal_per_100g <= 120]
    assert f"Найдено продуктов: {len(meat)}." in out
    assert "Куриная грудка (мясо и птица):" in out
    assert "Всего продуктов: 110, категорий с продуктами: 13 из 13." in out
    assert out.count("Запись добавлена.") == 3
    assert f"Итого за день: {TOTAL_KCAL:g} ккал" in out
    assert f"Дневная норма: {NORM:g} ккал. Съедено: {TOTAL_KCAL:g} ккал." in out
    assert f"До нормы осталось {round(NORM - TOTAL_KCAL, 2):g} ккал." in out
    assert "(записей: 3)" in out
    text = report.read_text(encoding="utf-8")
    for name, _, _ in DIARY:
        assert name in text


def test_menu_loads_damaged_database_and_keeps_working(monkeypatch, capsys, tmp_path) -> None:
    db_path = tmp_path / "damaged.sqlite"
    connection = _reference_db(db_path)
    try:
        with connection:
            connection.execute("UPDATE products SET kcal = 900 WHERE name = 'Банан'")
        problems = check_database(connection)
    finally:
        connection.close()
    assert problems

    catalog = ProductCatalog(DATA / "reference.csv")
    out = _run_menu(
        monkeypatch,
        capsys,
        ["15", str(db_path), "3", "Банан", "100", "15", str(tmp_path / "нет.sqlite"), "0"],
        catalog,
    )
    assert "Загружено продуктов из базы: 110." in out
    assert f"Проверка базы нашла проблем: {len(problems)}." in out
    for problem in problems:
        assert f"- {problem}" in out
    assert "900" in out
    assert "Файл базы не найден." in out
