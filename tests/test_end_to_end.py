"""Сквозные тесты: импорт базы → рацион → норма → отчёт."""

import csv
from pathlib import Path

import pytest

from calorie_calc import (
    MealEntry,
    ProductCatalog,
    compare_with_norm,
    daily_norm,
    export_report_csv,
    export_report_text,
    total_nutrients,
)
from calorie_calc.cli import run

DATA = Path(__file__).resolve().parents[1] / "data"

# овсяные хлопья 50 г, куриная грудка 150 г, банан 120 г
DIARY = [
    ("Овсяные хлопья", 50, "завтрак"),
    ("Куриная грудка", 150, "обед"),
    ("Банан", 120, "перекус"),
]
TOTAL_KCAL = 465.8  # 189.5 + 169.5 + 106.8
NORM = 2594.31  # м, 70 кг, 175 см, 25 лет, средняя активность


def _run_menu(monkeypatch, capsys, answers, catalog=None) -> str:
    items = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(items))
    run(catalog if catalog is not None else ProductCatalog())
    return capsys.readouterr().out


def _diary_answers() -> list[str]:
    answers = []
    for name, grams, meal in DIARY:
        answers += ["4", name, str(grams), meal]
    return answers


NORM_ANSWERS = ["10", "м", "70", "175", "25", "средняя"]


@pytest.mark.parametrize("filename", ["products.csv", "products.json"])
def test_api_scenario(tmp_path, filename):
    errors = []
    catalog = ProductCatalog(DATA / filename, errors)
    assert errors == []
    assert len(catalog) == 26

    entries = []
    for name, grams, meal in DIARY:
        found = catalog.find_by_name(name)
        assert len(found) == 1
        entries.append(MealEntry(found[0], grams, meal))

    total = total_nutrients(entries)
    assert total.kcal == pytest.approx(TOTAL_KCAL)
    assert total.protein == pytest.approx(43.22)
    assert total.fat == pytest.approx(6.46)
    assert total.carbs == pytest.approx(61.46)

    norm = daily_norm("м", 70, 175, 25, "средняя")
    assert norm == pytest.approx(NORM)
    result = compare_with_norm(total.kcal, norm)
    assert result["status"] == "остаток"
    assert result["remaining"] == pytest.approx(NORM - TOTAL_KCAL)

    text = export_report_text(entries, tmp_path / "day.txt").read_text(encoding="utf-8")
    assert "обед: Куриная грудка, 150 г" in text
    assert f"Итого: {total.kcal} ккал" in text

    with export_report_csv(entries, tmp_path / "day.csv").open(encoding="utf-8") as file:
        rows = list(csv.reader(file))
    assert len(rows) == 1 + len(DIARY) + 1
    assert rows[-1][0] == "итого"
    assert float(rows[-1][3]) == pytest.approx(TOTAL_KCAL)


def test_menu_scenario_import_diary_norm_report(monkeypatch, capsys, tmp_path):
    txt = tmp_path / "отчёт.txt"
    report_csv = tmp_path / "отчёт.csv"
    answers = (
        ["1", str(DATA / "products.json")]
        + _diary_answers()
        + ["5"]
        + NORM_ANSWERS
        + ["11", str(txt), "11", str(report_csv), "0"]
    )
    out = _run_menu(monkeypatch, capsys, answers)

    assert "Загружено продуктов: 26." in out
    assert out.count("Запись добавлена.") == len(DIARY)
    assert f"Итого за день: {TOTAL_KCAL}" in out
    assert f"Дневная норма: {NORM:g} ккал. Съедено: {TOTAL_KCAL:g} ккал." in out
    assert "До нормы осталось" in out
    assert out.count("(записей: 3)") == 2

    text = txt.read_text(encoding="utf-8")
    for name, grams, meal in DIARY:
        assert f"{meal}: {name}, {grams} г" in text
    with report_csv.open(encoding="utf-8") as file:
        rows = list(csv.reader(file))
    assert [row[1] for row in rows[1:-1]] == [name for name, _, _ in DIARY]
    assert float(rows[-1][3]) == pytest.approx(TOTAL_KCAL)


def test_menu_scenario_excess_after_big_diary(monkeypatch, capsys, tmp_path):
    # 1500 г овсяных хлопьев — 5685 ккал, больше нормы
    report = tmp_path / "day.csv"
    answers = (
        ["4", "Овсяные хлопья", "1500", "ужин"]
        + NORM_ANSWERS
        + ["11", str(report), "0"]
    )
    out = _run_menu(monkeypatch, capsys, answers)
    excess = compare_with_norm(5685.0, NORM)["excess"]
    assert f"Норма превышена на {excess:g} ккал." in out
    assert report.exists()


def test_menu_scenario_edited_catalog_roundtrip(monkeypatch, capsys, tmp_path):
    # новый продукт → экспорт каталога → повторный импорт → рацион → отчёт
    exported = tmp_path / "catalog.json"
    report = tmp_path / "day.txt"
    answers = [
        "7", "Йогурт греческий 2%", "66", "9,5", "2", "3,6",
        "6", str(exported),
        "1", str(exported),
        "4", "Йогурт греческий", "200", "завтрак",
        "11", str(report),
        "0",
    ]
    out = _run_menu(monkeypatch, capsys, answers)
    assert "Загружено продуктов: 27." in out
    text = report.read_text(encoding="utf-8")
    assert "завтрак: Йогурт греческий 2%, 200 г — 132.0 ккал" in text
    assert "Итого: 132.0 ккал, Б 19.0, Ж 4.0, У 7.2" in text
