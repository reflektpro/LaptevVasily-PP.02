"""Проверка инструкции пользователя по справочной базе в README (день 43)."""

import json
import re
import shutil
from pathlib import Path

import pytest

from calorie_calc import ProductCatalog, connect_database, count_products, import_to_database
from calorie_calc.cli import MENU, run

_ROOT = Path(__file__).resolve().parents[1]
_DATA = _ROOT / "data"


def _section() -> str:
    text = (_ROOT / "README.md").read_text(encoding="utf-8")
    start = text.index("### Справочная база продуктов")
    end = text.index("## Документация", start)
    return text[start:end]


def _run_menu(monkeypatch, capsys, answers) -> str:
    items = iter(answers)
    monkeypatch.setattr("builtins.input", lambda prompt="": next(items))
    run(ProductCatalog(_DATA / "products.csv"))
    return capsys.readouterr().out


def test_section_is_part_of_user_guide() -> None:
    text = (_ROOT / "README.md").read_text(encoding="utf-8")
    guide = text.index("## Инструкция пользователя")
    assert guide < text.index("### Справочная база продуктов") < text.index("## Документация")


def test_section_mentions_reference_menu_items_and_files() -> None:
    section = _section()
    for number in ("1", "12", "13", "14", "15", "16"):
        assert f"Пункт {number} —" in section, number
        assert any(line.strip().startswith(f"{number}. ") for line in MENU.splitlines())
    for name in ("data/reference.csv", "data/reference.json", "check_database", "replace_all=True"):
        assert name in section


def test_section_code_example_runs(monkeypatch, tmp_path, capsys) -> None:
    block = re.search(r"```python\n(.*?)```", _section(), re.S)
    assert block is not None
    (tmp_path / "data").mkdir()
    shutil.copy(_DATA / "reference.csv", tmp_path / "data" / "reference.csv")
    monkeypatch.chdir(tmp_path)
    exec(compile(block.group(1), "README.md", "exec"), {})
    out = capsys.readouterr().out
    assert out.splitlines()[0] == "[]"
    assert "Банан" in out
    connection = connect_database(tmp_path / "reference.sqlite")
    try:
        assert count_products(connection) == 110
    finally:
        connection.close()
    exported = json.loads((tmp_path / "fruits.json").read_text(encoding="utf-8"))
    items = exported["products"] if isinstance(exported, dict) else exported
    assert items and all(item["category"] == "фрукты и ягоды" for item in items)


def test_repeated_import_without_replace_is_rejected(tmp_path) -> None:
    connection = connect_database(tmp_path / "reference.sqlite")
    try:
        assert import_to_database(connection, _DATA / "reference.csv", replace_all=True) == 110
        with pytest.raises(ValueError):
            import_to_database(connection, _DATA / "reference.csv")
        assert count_products(connection) == 110
    finally:
        connection.close()


def test_menu_steps_from_section(monkeypatch, capsys, tmp_path) -> None:
    db_path = tmp_path / "reference.sqlite"
    answers = [
        "1", str(_DATA / "reference.csv"),
        "16", str(db_path),
        "15", str(db_path),
        "12", "фрукты и ягоды",
        "13", "", "мясо и птица", "100", "120",
        "14",
        "15", str(tmp_path / "нет.sqlite"),
        "0",
    ]
    out = _run_menu(monkeypatch, capsys, answers)
    section = _section()
    for message in (
        "Сохранено продуктов в базу: 110.",
        "Загружено продуктов из базы: 110.",
        "Всего продуктов: 110, категорий с продуктами: 13 из 13.",
        "Файл базы не найден.",
    ):
        assert message in section, message
        assert message in out, message
    assert "Проверка базы нашла проблем" not in out
    assert "Продуктов в категории:" in out
    assert "Куриная грудка (мясо и птица):" in out
