"""Проверка категорий продуктов справочной базы."""

import pytest

from calorie_calc import DEFAULT_CATEGORY, PRODUCT_CATEGORIES, normalize_category


def test_categories_are_unique_and_lowercase() -> None:
    assert len(PRODUCT_CATEGORIES) == len(set(PRODUCT_CATEGORIES))
    for name in PRODUCT_CATEGORIES:
        assert name
        assert name == " ".join(name.split()).lower()


def test_default_category_is_known() -> None:
    assert DEFAULT_CATEGORY in PRODUCT_CATEGORIES


def test_every_category_normalizes_to_itself() -> None:
    for name in PRODUCT_CATEGORIES:
        assert normalize_category(name) == name


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Овощи", "овощи"),
        ("  МЯСО   и  птица ", "мясо и птица"),
        ("Фрукты и ягоды", "фрукты и ягоды"),
        ("ПРОЧЁЕ", "прочее"),
    ],
)
def test_normalize_ignores_case_spaces_and_yo(raw: str, expected: str) -> None:
    assert normalize_category(raw) == expected


@pytest.mark.parametrize("raw", [None, "", "   "])
def test_empty_category_gives_default(raw) -> None:
    assert normalize_category(raw) == DEFAULT_CATEGORY


@pytest.mark.parametrize("raw", ["фастфуд", "овощ", "мясо"])
def test_unknown_category_rejected(raw: str) -> None:
    with pytest.raises(ValueError, match="неизвестная категория"):
        normalize_category(raw)


@pytest.mark.parametrize("raw", [1, 2.5, True, ["овощи"]])
def test_non_string_category_rejected(raw) -> None:
    with pytest.raises(ValueError, match="строкой"):
        normalize_category(raw)
