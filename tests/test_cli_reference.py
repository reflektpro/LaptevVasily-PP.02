"""Проверка пунктов меню справочника продуктов (день 41)."""

from pathlib import Path

from calorie_calc import ProductCatalog, connect_database, count_products
from calorie_calc.cli import MENU, run

_REFERENCE = Path(__file__).resolve().parents[1] / "data" / "reference.csv"


def _run_menu(monkeypatch, capsys, answers, catalog=None) -> str:
    items = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(items))
    run(catalog if catalog is not None else ProductCatalog(_REFERENCE))
    return capsys.readouterr().out


def test_menu_has_reference_items() -> None:
    for item in (
        "12. Продукты категории",
        "13. Поиск по категории и калорийности",
        "14. Статистика справочника по категориям",
        "15. Загрузить каталог из справочной базы SQLite",
        "16. Сохранить каталог в справочную базу SQLite",
    ):
        assert item in MENU


def test_category_products(monkeypatch, capsys) -> None:
    catalog = ProductCatalog(_REFERENCE)
    expected = catalog.find_by_category("яйца")
    out = _run_menu(monkeypatch, capsys, ["12", "  ЯЙЦА ", "0"], catalog)
    assert f"Продуктов в категории: {len(expected)}." in out
    for product in expected:
        assert f"{product.name} (яйца):" in out


def test_category_unknown_and_empty(monkeypatch, capsys, tmp_path) -> None:
    path = tmp_path / "p.csv"
    path.write_text("name,kcal,protein,fat,carbs\nЯблоко,52,0.3,0.2,14\n", encoding="utf-8")
    out = _run_menu(monkeypatch, capsys, ["12", "космос", "12", "овощи", "0"], ProductCatalog(path))
    assert "Ошибка: неизвестная категория: космос" in out
    assert "В категории нет продуктов." in out


def test_reference_search_by_category_and_kcal(monkeypatch, capsys) -> None:
    catalog = ProductCatalog(_REFERENCE)
    expected = [
        p for p in catalog.find_by_category("фрукты и ягоды") if 40 <= p.kcal_per_100g <= 60
    ]
    assert expected
    out = _run_menu(monkeypatch, capsys, ["13", "", "фрукты и ягоды", "40", "60", "0"], catalog)
    assert f"Найдено продуктов: {len(expected)}." in out
    for product in expected:
        assert f"{product.name} (фрукты и ягоды):" in out


def test_reference_search_by_name_with_comma_bound(monkeypatch, capsys) -> None:
    out = _run_menu(monkeypatch, capsys, ["13", "  ГРЕЧ", "", "", "400,5", "0"])
    assert "Найдено продуктов:" in out
    assert "греч" in out.casefold()


def test_reference_search_errors_and_nothing(monkeypatch, capsys) -> None:
    out = _run_menu(
        monkeypatch,
        capsys,
        ["13", "", "", "500", "100", "13", "", "", "-1", "", "13", "", "", "abc",
         "13", "", "космос", "", "", "13", "несуществующий", "", "", "", "0"],
    )
    assert "Ошибка: min_kcal больше max_kcal" in out
    assert "Ошибка: min_kcal: ожидается конечное число не меньше нуля" in out
    assert out.count("Ошибка:") == 4
    assert "Ошибка: неизвестная категория: космос" in out
    assert "Ничего не найдено." in out


def test_statistics(monkeypatch, capsys) -> None:
    out = _run_menu(monkeypatch, capsys, ["14", "0"])
    assert "Всего продуктов: 110, категорий с продуктами: 13 из 13." in out
    assert "яйца: " in out and "ккал на 100 г)" in out


def test_statistics_counts_empty_categories(monkeypatch, capsys, tmp_path) -> None:
    path = tmp_path / "p.csv"
    path.write_text(
        "name,kcal,protein,fat,carbs,category\n"
        "Яблоко,52,0.3,0.2,14,фрукты и ягоды\n"
        "Груша,47,0.4,0.3,10.3,фрукты и ягоды\n",
        encoding="utf-8",
    )
    out = _run_menu(monkeypatch, capsys, ["14", "0"], ProductCatalog(path))
    assert "фрукты и ягоды: 2 (в среднем 49.5 ккал на 100 г)" in out
    assert "овощи: 0" in out
    assert "Всего продуктов: 2, категорий с продуктами: 1 из 13." in out


def test_save_and_load_database(monkeypatch, capsys, tmp_path) -> None:
    db_path = tmp_path / "reference.db"
    out = _run_menu(monkeypatch, capsys, ["16", str(db_path), "0"])
    assert "Сохранено продуктов в базу: 110." in out
    connection = connect_database(db_path)
    try:
        assert count_products(connection) == 110
    finally:
        connection.close()

    small = tmp_path / "p.csv"
    small.write_text("name,kcal,protein,fat,carbs\nЯблоко,52,0.3,0.2,14\n", encoding="utf-8")
    out = _run_menu(
        monkeypatch, capsys, ["15", str(db_path), "14", "3", "банан", "100", "0"], ProductCatalog(small)
    )
    assert "Загружено продуктов из базы: 110." in out
    assert "Проверка базы нашла проблем" not in out
    assert "Всего продуктов: 110" in out
    assert "89.0 ккал, белки 1.1 г" in out


def test_load_database_errors(monkeypatch, capsys, tmp_path) -> None:
    broken = tmp_path / "broken.db"
    broken.write_text("это не база", encoding="utf-8")
    out = _run_menu(monkeypatch, capsys, ["15", str(tmp_path / "no.db"), "15", str(broken), "0"])
    assert "Файл базы не найден." in out
    assert "Не удалось открыть справочную базу." in out


def test_load_database_reports_problems(monkeypatch, capsys, tmp_path) -> None:
    db_path = tmp_path / "reference.db"
    connection = connect_database(db_path)
    try:
        ProductCatalog(_REFERENCE).save_to_database(connection)
        with connection:
            connection.execute("UPDATE products SET kcal = 999 WHERE id = 1")
    finally:
        connection.close()
    out = _run_menu(monkeypatch, capsys, ["15", str(db_path), "0"])
    assert "Загружено продуктов из базы: 110." in out
    assert "Проверка базы нашла проблем: 1." in out


def test_save_database_errors(monkeypatch, capsys, tmp_path) -> None:
    out = _run_menu(monkeypatch, capsys, ["16", "", "16", str(tmp_path / "нет" / "db.sqlite"), "0"])
    assert "Не указан путь к файлу базы." in out
    assert "Не удалось открыть справочную базу." in out
