"""Проверка итогового отчёта по теме 1 в docs/REPORT.md."""

from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
_REPORT = _ROOT / "docs" / "REPORT.md"


def _report() -> str:
    return _REPORT.read_text(encoding="utf-8")


def test_report_has_sections() -> None:
    text = _report()
    for heading in (
        "## 1. Цель и задачи",
        "## 2. Архитектура модуля",
        "## 3. Внешний файл данных",
        "## 4. Тестирование",
        "## 5. Результаты",
    ):
        assert heading in text, heading


def test_report_mentions_student_and_topic() -> None:
    text = _report()
    assert "Лаптев Василий Иванович" in text
    assert "3ИП7-24" in text
    assert "импортом базы данных продуктов из внешнего файла данных" in text


def _all_docs() -> str:
    """Отчёт по теме 1 и описание темы 2 в docs/TOPIC2.md."""
    return _report() + (_ROOT / "docs" / "TOPIC2.md").read_text(encoding="utf-8")


def test_report_describes_every_module() -> None:
    text = _all_docs()
    for path in sorted((_ROOT / "src" / "calorie_calc").glob("*.py")):
        assert f"| `{path.name}` |" in text, path.name


def test_report_lists_every_test_file() -> None:
    text = _all_docs()
    for path in sorted((_ROOT / "tests").glob("test_*.py")):
        assert f"| `tests/{path.name}` |" in text, path.name


def test_report_mentions_data_files() -> None:
    text = _report()
    for path in sorted((_ROOT / "data").glob("products.*")):
        assert f"data/{path.name}" in text, path.name
