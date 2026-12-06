"""Проверка журнала изменений CHANGELOG.md."""

import re
from pathlib import Path

from calorie_calc import __version__

_ROOT = Path(__file__).resolve().parents[1]
_HEADING = re.compile(r"^## (\d+\.\d+\.\d+) — День (\d+) — (\d{4}-\d{2}-\d{2})$", re.M)


def _read(*parts: str) -> str:
    return _ROOT.joinpath(*parts).read_text(encoding="utf-8")


def _entries() -> list[tuple[str, int, str]]:
    return [(v, int(d), date) for v, d, date in _HEADING.findall(_read("CHANGELOG.md"))]


def _readme_days() -> list[int]:
    return [int(n) for n in re.findall(r"^- День (\d+) — ", _read("README.md"), re.M)]


def test_changelog_starts_with_current_version() -> None:
    version, day, _ = _entries()[0]
    assert version == __version__
    assert day == max(_readme_days())


def test_changelog_covers_every_day_from_readme() -> None:
    days = [day for _, day, _ in _entries()]
    assert days == sorted(_readme_days(), reverse=True)
    assert len(days) == len(set(days))


def test_changelog_versions_follow_day_numbers() -> None:
    for version, day, _ in _entries():
        if day == 45:
            assert version == "2.0.0"
        elif day >= 31:
            assert version == f"1.{day - 31}.0", day
        elif day >= 4:
            assert version == f"0.{day}.0", day


def test_changelog_versions_do_not_decrease() -> None:
    def key(version: str) -> tuple[int, ...]:
        return tuple(int(part) for part in version.split("."))

    versions = [key(v) for v, _, _ in reversed(_entries())]
    assert versions == sorted(versions)


def test_changelog_dates_match_progress() -> None:
    progress = dict(
        (int(n), date)
        for n, date in re.findall(r"^## День (\d+) — (\d{4}-\d{2}-\d{2})", _read("docs", "PROGRESS.md"), re.M)
    )
    for _, day, date in _entries():
        if day in progress:
            assert progress[day] == date, day


def test_changelog_linked_from_docs() -> None:
    assert "(CHANGELOG.md)" in _read("README.md")
    assert "CHANGELOG.md" in _read("docs", "REPORT.md")
