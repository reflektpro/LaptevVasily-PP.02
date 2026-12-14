"""Справочная база продуктов в SQLite (тема 2): схема, запись, чтение, поиск, импорт, экспорт и проверка целостности."""

import math
import sqlite3
from dataclasses import replace
from pathlib import Path

from calorie_calc.categories import PRODUCT_CATEGORIES, normalize_category
from calorie_calc.export import save_products
from calorie_calc.loader import load_products
from calorie_calc.models import Product

SCHEMA_VERSION = 1

SCHEMA_SQL = """
CREATE TABLE IF NOT EXISTS categories (
    id   INTEGER PRIMARY KEY,
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0)
);

CREATE TABLE IF NOT EXISTS products (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL CHECK (length(trim(name)) > 0),
    name_key    TEXT NOT NULL UNIQUE CHECK (length(name_key) > 0),
    category_id INTEGER NOT NULL REFERENCES categories (id),
    kcal        REAL NOT NULL CHECK (kcal >= 0),
    protein     REAL NOT NULL CHECK (protein >= 0),
    fat         REAL NOT NULL CHECK (fat >= 0),
    carbs       REAL NOT NULL CHECK (carbs >= 0)
);

CREATE INDEX IF NOT EXISTS idx_products_category ON products (category_id);
"""


def name_key(name: str) -> str:
    """Ключ уникальности названия продукта для столбца products.name_key.

    Лишние пробелы убираются, регистр не учитывается (casefold), поэтому
    «Гречка» и «  ГРЕЧКА » дают один ключ. Встроенное в SQLite сравнение
    NOCASE работает только для латиницы, поэтому ключ считает Python.
    """
    return " ".join(name.split()).casefold()


def connect_database(path: str | Path = ":memory:") -> sqlite3.Connection:
    """Открыть справочную базу SQLite и подготовить схему.

    По умолчанию база создаётся в памяти. Включается проверка внешних
    ключей, строки результата доступны по именам столбцов
    (sqlite3.Row). Схема создаётся через create_schema.
    """
    connection = sqlite3.connect(str(path))
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    try:
        create_schema(connection)
    except Exception:
        connection.close()
        raise
    return connection


def create_schema(connection: sqlite3.Connection) -> None:
    """Создать таблицы categories и products и заполнить категории.

    Повторный вызов безопасен: таблицы и категории не дублируются.
    Категории получают id по порядку PRODUCT_CATEGORIES, начиная с 1.
    Версия схемы записывается в PRAGMA user_version; база с другой
    ненулевой версией схемы отклоняется с ValueError.
    """
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version not in (0, SCHEMA_VERSION):
        raise ValueError(f"неподдерживаемая версия схемы справочника: {version}")
    with connection:
        connection.executescript(SCHEMA_SQL)
        connection.executemany(
            "INSERT OR IGNORE INTO categories (id, name) VALUES (?, ?)",
            [(i, name) for i, name in enumerate(PRODUCT_CATEGORIES, start=1)],
        )
        connection.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")


def list_categories(connection: sqlite3.Connection) -> tuple[str, ...]:
    """Вернуть названия категорий из базы в порядке их id."""
    rows = connection.execute("SELECT name FROM categories ORDER BY id")
    return tuple(row[0] for row in rows)


_PRODUCT_COLUMNS = (
    "p.id, p.name, c.name AS category, p.kcal, p.protein, p.fat, p.carbs"
)
_PRODUCT_FROM = " FROM products AS p JOIN categories AS c ON c.id = p.category_id"


def _category_id(connection: sqlite3.Connection, category: str) -> int:
    """Вернуть id категории из таблицы categories или ValueError."""
    row = connection.execute(
        "SELECT id FROM categories WHERE name = ?", (category,)
    ).fetchone()
    if row is None:
        raise ValueError(f"категории нет в базе: {category}")
    return row[0]


def _row_to_product(row: sqlite3.Row) -> Product:
    """Собрать Product из строки запроса к таблице products."""
    return Product(
        id=row["id"],
        name=row["name"],
        kcal_per_100g=row["kcal"],
        protein_per_100g=row["protein"],
        fat_per_100g=row["fat"],
        carbs_per_100g=row["carbs"],
        category=row["category"],
    )


def _insert_row(connection: sqlite3.Connection, product: Product) -> None:
    """Вставить продукт без отдельной транзакции; ошибки — ValueError."""
    if not isinstance(product, Product):
        raise TypeError("ожидается объект Product")
    category_id = _category_id(connection, product.category)
    try:
        connection.execute(
            "INSERT INTO products"
            " (id, name, name_key, category_id, kcal, protein, fat, carbs)"
            " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (
                product.id,
                product.name,
                name_key(product.name),
                category_id,
                product.kcal_per_100g,
                product.protein_per_100g,
                product.fat_per_100g,
                product.carbs_per_100g,
            ),
        )
    except sqlite3.IntegrityError as error:
        message = str(error)
        if "name_key" in message:
            raise ValueError(f"продукт уже есть в базе: {product.name}") from error
        if "products.id" in message:
            raise ValueError(f"id {product.id} уже занят в базе") from error
        raise ValueError(f"продукт не записан: {product.name}: {message}") from error


def insert_product(connection: sqlite3.Connection, product: Product) -> int:
    """Записать продукт в таблицу products и вернуть его id.

    Сохраняются id, название, категория (ссылка на categories) и КБЖУ
    на 100 г. Повтор названия без учёта регистра и лишних пробелов или
    занятый id дают ValueError, база при этом не меняется.
    """
    with connection:
        _insert_row(connection, product)
    return product.id


def insert_products(connection: sqlite3.Connection, products) -> int:
    """Записать несколько продуктов одной транзакцией и вернуть их число.

    Запись «всё или ничего»: если хотя бы один продукт отклонён (повтор
    названия, занятый id), ни один продукт из набора не сохраняется и
    выбрасывается ValueError с причиной.
    """
    count = 0
    with connection:
        for product in products:
            _insert_row(connection, product)
            count += 1
    return count


def get_product(connection: sqlite3.Connection, name: str) -> Product | None:
    """Найти продукт в базе по названию или вернуть None.

    Название сравнивается по ключу name_key: регистр и лишние пробелы
    не важны. Результат — объект Product с категорией.
    """
    row = connection.execute(
        "SELECT " + _PRODUCT_COLUMNS + _PRODUCT_FROM + " WHERE p.name_key = ?",
        (name_key(name),),
    ).fetchone()
    return None if row is None else _row_to_product(row)


def list_products(
    connection: sqlite3.Connection, category: str | None = None
) -> list[Product]:
    """Вернуть продукты из базы в порядке id.

    Если указана категория, она приводится через normalize_category
    и возвращаются только продукты этой категории; неизвестная категория
    даёт ValueError.
    """
    sql = "SELECT " + _PRODUCT_COLUMNS + _PRODUCT_FROM
    params: tuple = ()
    if category is not None:
        sql += " WHERE c.name = ?"
        params = (normalize_category(category),)
    rows = connection.execute(sql + " ORDER BY p.id", params)
    return [_row_to_product(row) for row in rows]


def _kcal_bound(value, label: str) -> float | None:
    """Проверить границу калорийности для search_products."""
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"{label}: ожидается число")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{label}: ожидается конечное число не меньше нуля")
    return float(value)


def search_products(
    connection: sqlite3.Connection,
    query: str | None = None,
    category: str | None = None,
    min_kcal: float | None = None,
    max_kcal: float | None = None,
) -> list[Product]:
    """Найти продукты в справочной базе по условиям, в порядке id.

    query — часть названия: сравнивается по ключу name_key, поэтому
    регистр и лишние пробелы не важны (работает и для кириллицы);
    пустая строка или None — без отбора по названию. category
    приводится через normalize_category (неизвестная — ValueError).
    min_kcal и max_kcal — границы калорийности на 100 г включительно;
    граница должна быть конечным числом не меньше нуля, min_kcal больше
    max_kcal — ValueError. Условия объединяются через «и».
    """
    low = _kcal_bound(min_kcal, "min_kcal")
    high = _kcal_bound(max_kcal, "max_kcal")
    if low is not None and high is not None and low > high:
        raise ValueError("min_kcal больше max_kcal")
    conditions: list[str] = []
    params: list = []
    if query is not None:
        if not isinstance(query, str):
            raise TypeError("query: ожидается строка")
        key = name_key(query)
        if key:
            conditions.append("instr(p.name_key, ?) > 0")
            params.append(key)
    if category is not None:
        conditions.append("c.name = ?")
        params.append(normalize_category(category))
    if low is not None:
        conditions.append("p.kcal >= ?")
        params.append(low)
    if high is not None:
        conditions.append("p.kcal <= ?")
        params.append(high)
    sql = "SELECT " + _PRODUCT_COLUMNS + _PRODUCT_FROM
    if conditions:
        sql += " WHERE " + " AND ".join(conditions)
    rows = connection.execute(sql + " ORDER BY p.id", params)
    return [_row_to_product(row) for row in rows]


def count_products(connection: sqlite3.Connection) -> int:
    """Вернуть число продуктов в таблице products."""
    return connection.execute("SELECT COUNT(*) FROM products").fetchone()[0]


ENERGY_TOLERANCE_KCAL = 15.0
ENERGY_TOLERANCE_SHARE = 0.12


def check_product(product: Product) -> list[str]:
    """Проверить пищевую ценность продукта на правдоподобие.

    Возвращает список найденных проблем (пустой — продукт в порядке):
    сумма белков, жиров и углеводов больше 100 г на 100 г продукта;
    калорийность расходится с оценкой по БЖУ (4/9/4 ккал на грамм)
    больше чем на max(15 ккал, 12 % калорийности).
    """
    if not isinstance(product, Product):
        raise TypeError("ожидается объект Product")
    problems: list[str] = []
    macros = product.protein_per_100g + product.fat_per_100g + product.carbs_per_100g
    if macros > 100:
        problems.append(f"сумма БЖУ {macros:g} г больше 100 г на 100 г продукта")
    estimate = (
        4 * product.protein_per_100g
        + 9 * product.fat_per_100g
        + 4 * product.carbs_per_100g
    )
    tolerance = max(ENERGY_TOLERANCE_KCAL, ENERGY_TOLERANCE_SHARE * product.kcal_per_100g)
    if abs(product.kcal_per_100g - estimate) > tolerance:
        problems.append(
            f"калорийность {product.kcal_per_100g:g} ккал не согласуется с БЖУ"
            f" (оценка {estimate:g} ккал)"
        )
    return problems


def check_database(connection: sqlite3.Connection) -> list[str]:
    """Проверить целостность справочной базы SQLite.

    Возвращает список найденных проблем, пустой список — база в порядке.
    Проверяются: целостность файла (PRAGMA integrity_check), версия схемы,
    состав и порядок категорий (как в PRODUCT_CATEGORIES), внешние ключи
    (PRAGMA foreign_key_check), а у каждого продукта — название без
    лишних пробелов по краям, ключ name_key, совпадающий с name_key(name),
    отсутствие повторов названий, конечные неотрицательные КБЖУ и
    правдоподобие значений через check_product. База не меняется.
    """
    problems: list[str] = []
    for (result,) in connection.execute("PRAGMA integrity_check").fetchall():
        if result != "ok":
            problems.append(f"целостность файла базы: {result}")
    version = connection.execute("PRAGMA user_version").fetchone()[0]
    if version != SCHEMA_VERSION:
        problems.append(f"версия схемы {version}, ожидается {SCHEMA_VERSION}")
    rows = connection.execute("SELECT id, name FROM categories ORDER BY id").fetchall()
    actual = [(row[0], row[1]) for row in rows]
    expected = list(enumerate(PRODUCT_CATEGORIES, start=1))
    if actual != expected:
        problems.append("категории в базе не совпадают с PRODUCT_CATEGORIES")
    for row in connection.execute("PRAGMA foreign_key_check(products)").fetchall():
        problems.append(f"продукт id {row[1]}: ссылка на несуществующую категорию")
    seen: dict[str, int] = {}
    products = connection.execute(
        "SELECT p.id, p.name, p.name_key, c.name AS category,"
        " p.kcal, p.protein, p.fat, p.carbs"
        " FROM products AS p LEFT JOIN categories AS c ON c.id = p.category_id"
        " ORDER BY p.id"
    ).fetchall()
    for row in products:
        label = f"продукт id {row[0]} «{row[1]}»"
        name = row[1]
        if not isinstance(name, str) or not name.strip():
            problems.append(f"{label}: пустое название")
            continue
        if name != name.strip():
            problems.append(f"{label}: лишние пробелы по краям названия")
        key = name_key(name)
        if row[2] != key:
            problems.append(f"{label}: ключ name_key не совпадает с названием")
        if key in seen:
            problems.append(f"{label}: название повторяет продукт id {seen[key]}")
        else:
            seen[key] = row[0]
        values = [row[4], row[5], row[6], row[7]]
        if not all(
            isinstance(v, (int, float)) and math.isfinite(v) and v >= 0 for v in values
        ):
            problems.append(f"{label}: КБЖУ должны быть конечными числами не меньше нуля")
            continue
        if row[3] not in PRODUCT_CATEGORIES:
            continue
        product = Product(row[0], name, *values, category=row[3])
        problems.extend(f"{label}: {problem}" for problem in check_product(product))
    return problems


def replace_products(connection: sqlite3.Connection, products) -> int:
    """Заменить все продукты справочника набором products и вернуть их число.

    Прежние продукты удаляются, новые записываются со своими id, названиями,
    категориями и КБЖУ. Всё выполняется одной транзакцией: если хотя бы
    один продукт отклонён (повтор названия, занятый id), база остаётся
    прежней и выбрасывается ValueError. Категории не меняются.
    """
    count = 0
    with connection:
        connection.execute("DELETE FROM products")
        for product in products:
            _insert_row(connection, product)
            count += 1
    return count


def import_to_database(
    connection: sqlite3.Connection,
    path: str | Path,
    errors: list | None = None,
    replace_all: bool = False,
) -> int:
    """Импортировать продукты из CSV или JSON в справочную базу SQLite.

    Файл читается через load_products (формат по расширению, ошибки
    строк или элементов дописываются в errors). Продукты получают id
    по порядку после наибольшего id в базе, поэтому импорт дополняет
    справочник. С replace_all=True прежние продукты удаляются и id
    начинаются с 1. Запись идёт одной транзакцией: если продукт
    отклонён (например, название уже есть в базе), база остаётся
    прежней и выбрасывается ValueError. Возвращает число записанных
    продуктов.
    """
    products = load_products(path, errors)
    with connection:
        if replace_all:
            connection.execute("DELETE FROM products")
            start = 1
        else:
            start = connection.execute(
                "SELECT COALESCE(MAX(id), 0) + 1 FROM products"
            ).fetchone()[0]
        for offset, product in enumerate(products):
            _insert_row(connection, replace(product, id=start + offset))
    return len(products)


def export_database(
    connection: sqlite3.Connection,
    path: str | Path,
    category: str | None = None,
) -> Path:
    """Экспортировать продукты из SQLite в CSV или JSON по расширению.

    Продукты берутся через list_products в порядке id, с параметром
    category — только одной категории. Файл записывается через
    save_products в тех же форматах, что читает импорт, поэтому
    повторный импорт восстанавливает справочник. Неподдерживаемое
    расширение даёт ValueError, файл не создаётся.
    """
    return save_products(list_products(connection, category), path)
