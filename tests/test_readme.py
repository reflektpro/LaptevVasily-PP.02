"""Проверка инструкции пользователя в README."""

from pathlib import Path

from calorie_calc import ACTIVITY_LEVELS, EXPORT_FIELDS, MEAL_TYPES, __version__
from calorie_calc.cli import MENU

_README = Path(__file__).resolve().parents[1] / "README.md"


def _readme() -> str:
    return _README.read_text(encoding="utf-8")


def test_readme_has_user_guide_sections() -> None:
    text = _readme()
    for heading in (
        "## Инструкция пользователя",
        "### Установка",
        "### Запуск",
        "### Форматы файлов базы продуктов",
        "### Пункты меню",
        "### Пример работы",
    ):
        assert heading in text


def test_readme_lists_every_menu_item() -> None:
    text = _readme()
    items = [line.strip() for line in MENU.strip().splitlines()]
    assert len(items) == 12
    for item in items:
        assert f"| {item} |" in text, item


def test_readme_lists_activity_levels_and_meals() -> None:
    text = _readme()
    for level in ACTIVITY_LEVELS:
        assert level in text
    for meal in MEAL_TYPES:
        assert meal in text


def test_readme_describes_file_format() -> None:
    text = _readme()
    assert ",".join(EXPORT_FIELDS) in text
    assert "data/products.json" in text
    assert "python3 -m calorie_calc" in text


def test_readme_journal_mentions_current_version() -> None:
    assert f"Версия {__version__}." in _readme()
