"""Проверка итогового отчёта по теме 2 в docs/REPORT2.md."""

from pathlib import Path

from calorie_calc import PRODUCT_CATEGORIES, import_products

_ROOT = Path(__file__).resolve().parents[1]
_REPORT2 = _ROOT / "docs" / "REPORT2.md"

_TOPIC2_MODULES = (
    "categories.py",
    "database.py",
    "catalog.py",
    "cli.py",
    "models.py",
    "csv_import.py",
    "json_import.py",
    "export.py",
    "__init__.py",
)

_TOPIC2_TESTS = (
    "tests/test_categories.py",
    "tests/test_topic2_plan.py",
    "tests/test_product_category.py",
    "tests/test_reference_data.py",
    "tests/test_database_schema.py",
    "tests/test_database_products.py",
    "tests/test_database_io.py",
    "tests/test_database_search.py",
    "tests/test_database_check.py",
    "tests/test_catalog_database.py",
    "tests/test_cli_reference.py",
    "tests/test_reference_end_to_end.py",
    "tests/test_readme_reference.py",
    "tests/test_docs_report2.py",
)


def _report() -> str:
    return _REPORT2.read_text(encoding="utf-8")


def test_report2_has_sections() -> None:
    text = _report()
    for heading in (
        "## 1. Цель и задачи",
        "## 2. Архитектура и модули справочника",
        "## 3. Схема базы данных и справочник продуктов",
        "## 4. Интеграция с калькулятором и интерфейс",
        "## 5. Тестирование",
        "## 6. Результаты",
    ):
        assert heading in text, heading


def test_report2_mentions_student_topic_and_dates() -> None:
    text = _report()
    assert "Лаптев Василий Иванович" in text
    assert "3ИП7-24" in text
    assert "справочной базы данных продуктов питания для калькулятора калорий" in text
    assert "06.12.2026 — 19.12.2026" in text


def test_report2_lists_all_categories_and_reference_data() -> None:
    text = _report()
    for category in PRODUCT_CATEGORIES:
        assert category in text, category
    products = import_products(_ROOT / "data" / "reference.csv")
    assert f"{len(products)} продуктов" in text
    assert "data/reference.csv" in text
    assert "data/reference.json" in text


def test_report2_describes_topic2_modules_and_tests() -> None:
    text = _report()
    for module in _TOPIC2_MODULES:
        assert f"| `{module}` |" in text, module
    for test_file in _TOPIC2_TESTS:
        assert f"| `{test_file}` |" in text, test_file


def test_report2_links_and_readme_reference() -> None:
    text = _report()
    for doc in ("README.md", "docs/TOPIC2.md", "docs/PROGRESS.md", "CHANGELOG.md"):
        assert doc in text, doc
    readme = (_ROOT / "README.md").read_text(encoding="utf-8")
    assert "(docs/REPORT2.md)" in readme
