"""Категории продуктов справочной базы (тема 2)."""

PRODUCT_CATEGORIES = (
    "крупы и злаки",
    "хлеб и выпечка",
    "овощи",
    "фрукты и ягоды",
    "мясо и птица",
    "рыба и морепродукты",
    "яйца",
    "молочные продукты",
    "орехи и семена",
    "масла и жиры",
    "напитки",
    "сладости",
    "прочее",
)

DEFAULT_CATEGORY = "прочее"


def _key(text: str) -> str:
    """Ключ сравнения: без лишних пробелов, без учёта регистра, «ё» как «е»."""
    return " ".join(text.split()).casefold().replace("ё", "е")


_BY_KEY = {_key(name): name for name in PRODUCT_CATEGORIES}


def normalize_category(value: object) -> str:
    """Вернуть каноническое название категории продукта.

    Сравнение идёт без учёта регистра и лишних пробелов, «ё» и «е»
    не различаются. Пустая строка или None дают категорию по умолчанию
    «прочее». Неизвестная категория или значение не строкой — ValueError.
    """
    if value is None:
        return DEFAULT_CATEGORY
    if not isinstance(value, str):
        raise ValueError("категория должна быть строкой")
    key = _key(value)
    if not key:
        return DEFAULT_CATEGORY
    try:
        return _BY_KEY[key]
    except KeyError:
        raise ValueError(f"неизвестная категория: {value.strip()}") from None


def count_by_category(products) -> dict[str, int]:
    """Посчитать продукты по категориям.

    Принимает любые объекты с атрибутом category (например, Product).
    Возвращает словарь со всеми категориями PRODUCT_CATEGORIES в их
    порядке, в том числе с нулём для пустых категорий. Категория
    каждого продукта приводится через normalize_category, поэтому
    неизвестная категория даёт ValueError.
    """
    counts = dict.fromkeys(PRODUCT_CATEGORIES, 0)
    for product in products:
        counts[normalize_category(product.category)] += 1
    return counts
