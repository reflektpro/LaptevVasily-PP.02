"""Проверка документа темы 2 в docs/TOPIC2.md."""

import re
from pathlib import Path

from calorie_calc import PRODUCT_CATEGORIES

_ROOT = Path(__file__).resolve().parents[1]


def _doc() -> str:
    return (_ROOT / "docs" / "TOPIC2.md").read_text(encoding="utf-8")


def test_topic2_mentions_student_and_topic() -> None:
    text = _doc()
    assert "Лаптев Василий Иванович" in text
    assert "3ИП7-24" in text
    assert "справочной базы данных продуктов питания" in text
    assert "06.12.2026 — 19.12.2026" in text


def test_topic2_plan_covers_days_until_deadline() -> None:
    rows = re.findall(r"^\| (\d+) \| (\d{2})\.12\.2026 \| .+ \| (\d+\.\d+\.\d+) \|$", _doc(), re.M)
    days = [int(day) for day, _, _ in rows]
    assert days == list(range(32, 46))
    for day, date, version in rows:
        assert int(date) == int(day) - 26
        expected = "2.0.0" if int(day) == 45 else f"1.{int(day) - 31}.0"
        assert version == expected, day


def test_topic2_lists_all_categories() -> None:
    text = _doc()
    for name in PRODUCT_CATEGORIES:
        assert name in text, name


def test_topic2_linked_from_readme() -> None:
    assert "(docs/TOPIC2.md)" in (_ROOT / "README.md").read_text(encoding="utf-8")
