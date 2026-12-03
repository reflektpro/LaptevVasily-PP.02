"""Проверка публичного интерфейса пакета и его описания в README."""

import inspect
from pathlib import Path

import calorie_calc

_ROOT = Path(__file__).resolve().parents[1]


def _readme() -> str:
    return (_ROOT / "README.md").read_text(encoding="utf-8")


def test_all_has_no_duplicates() -> None:
    assert len(calorie_calc.__all__) == len(set(calorie_calc.__all__))


def test_every_public_name_is_importable() -> None:
    for name in calorie_calc.__all__:
        assert hasattr(calorie_calc, name), name


def test_readme_describes_every_public_name() -> None:
    text = _readme()
    assert "### Публичный интерфейс" in text
    for name in calorie_calc.__all__:
        assert f"| `{name}` |" in text, name


def test_public_classes_and_functions_have_docstrings() -> None:
    for name in calorie_calc.__all__:
        obj = getattr(calorie_calc, name)
        if inspect.isclass(obj) or inspect.isfunction(obj):
            assert inspect.getdoc(obj), name


def test_public_class_methods_have_docstrings() -> None:
    for name in calorie_calc.__all__:
        obj = getattr(calorie_calc, name)
        if not inspect.isclass(obj):
            continue
        for attr, member in vars(obj).items():
            if attr.startswith("_") or not inspect.isfunction(member):
                continue
            assert inspect.getdoc(member), f"{name}.{attr}"


def test_readme_links_to_docs() -> None:
    text = _readme()
    assert "## Документация" in text
    assert "(docs/REPORT.md)" in text
    assert "(docs/PROGRESS.md)" in text
