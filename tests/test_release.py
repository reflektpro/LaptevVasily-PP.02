"""Проверка выпуска версии 1.0.0 и завершения темы 1."""

import os
import re
from pathlib import Path

from calorie_calc import ProductCatalog, MealEntry, compare_with_norm, daily_norm, total_nutrients, __version__

_ROOT = Path(__file__).resolve().parents[1]


def _read(*parts: str) -> str:
    return _ROOT.joinpath(*parts).read_text(encoding="utf-8")


def test_release_version() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", __version__)
    assert __version__ == "1.0.0"


def test_changelog_has_release_entry() -> None:
    text = _read("CHANGELOG.md")
    first = re.search(r"^## (\S+) — День (\d+) — (\S+)$", text, re.M)
    assert first is not None
    assert first.groups() == ("1.0.0", "31", "2026-12-05")
    assert "## День 31 — 2026-12-05" in _read("docs", "PROGRESS.md")


def test_readme_states_release() -> None:
    text = _read("README.md")
    assert "в разработке" not in text
    assert f"**Статус:** тема 1 завершена, выпущена версия {__version__} (05.12.2026)." in text


def test_report_states_release() -> None:
    text = _read("docs", "REPORT.md")
    assert "## 6. Выпуск" in text
    assert f"Версия {__version__}" in text
    assert "Тема 1 завершена" in text


def test_readme_code_example_runs(capsys) -> None:
    block = re.search(r"```python\n(.*?)```", _read("README.md"), re.S)
    assert block is not None
    cwd = os.getcwd()
    os.chdir(_ROOT)
    try:
        exec(block.group(1), {})
    finally:
        os.chdir(cwd)
    out = capsys.readouterr().out.splitlines()
    assert len(out) == 2
    assert out[0].startswith("PortionNutrients(")


def _fmt(value: float) -> str:
    return f"{value:.2f}".rstrip("0").rstrip(".").replace(".", ",")


def test_readme_example_numbers_match_calculation() -> None:
    catalog = ProductCatalog(_ROOT / "data" / "products.json")
    entries = [
        MealEntry(catalog.find_by_name(name)[0], grams, meal)
        for name, grams, meal in (
            ("овсяные", 50, "завтрак"),
            ("куриная грудка", 150, "обед"),
            ("банан", 120, "перекус"),
        )
    ]
    total = total_nutrients(entries)
    norm = daily_norm("м", 70, 175, 25, "средняя")
    result = compare_with_norm(total.kcal, norm)
    text = _read("README.md")
    assert (
        f"итог за день: {_fmt(total.kcal)} ккал, Б {_fmt(total.protein)}, "
        f"Ж {_fmt(total.fat)}, У {_fmt(total.carbs)}" in text
    )
    assert f"норма {_fmt(norm)} ккал, до нормы осталось {_fmt(result['remaining'])} ккал" in text
