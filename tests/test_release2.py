"""Проверка выпуска версии 2.0.0 и завершения темы 2."""

import re
from pathlib import Path

from calorie_calc import (
    PRODUCT_CATEGORIES,
    check_database,
    check_product,
    connect_database,
    count_products,
    import_to_database,
    list_products,
    __version__,
)

_ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return _ROOT.joinpath(*parts).read_text(encoding="utf-8")


def test_release2_version() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    assert tuple(int(part) for part in __version__.split(".")) >= (2, 0, 0)
    assert __version__ == "2.0.0"


def test_changelog_and_progress_have_release2_entry() -> None:
    changelog = _read("CHANGELOG.md")
    progress = _read("docs", "PROGRESS.md")
    assert re.search(r"^## 2\.0\.0 — День 45 — 2026-12-19$", changelog, re.M)
    assert "## День 45 — 2026-12-19" in progress


def test_readme_states_release2() -> None:
    text = _read("README.md")
    assert "идёт тема 2" not in text
    assert "Тема 2 завершена, выпущена версия 2.0.0 (19.12.2026)" in text


def test_report2_states_release2() -> None:
    text = _read("docs", "REPORT2.md")
    assert "## 7. Выпуск" in text
    assert "Версия 2.0.0" in text
    assert "19.12.2026" in text
    assert "Тема 2 завершена" in text
    assert "| `tests/test_release2.py` |" in text


def test_all_topic2_days_recorded_across_docs() -> None:
    readme = _read("README.md")
    changelog = _read("CHANGELOG.md")
    progress = _read("docs", "PROGRESS.md")
    for day in range(32, 46):
        assert f"- День {day} — " in readme, day
        assert f" — День {day} — " in changelog, day
        assert f"## День {day} — " in progress, day


def test_reference_datasets_pass_full_release_check() -> None:
    for filename in ("reference.csv", "reference.json"):
        connection = connect_database(":memory:")
        try:
            loaded = import_to_database(connection, _ROOT / "data" / filename, replace_all=True)
            assert loaded == 110
            assert count_products(connection) == 110
            assert check_database(connection) == []
            products = list_products(connection)
            assert {p.category for p in products} == set(PRODUCT_CATEGORIES)
            for product in products:
                assert check_product(product) == [], product.name
        finally:
            connection.close()
