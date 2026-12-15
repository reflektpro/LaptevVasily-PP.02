"""Консольное меню: импорт, поиск, порция, рацион, норма, отчёт, экспорт и правка каталога, справочник продуктов."""

import sqlite3
from pathlib import Path

from calorie_calc.catalog import ProductCatalog
from calorie_calc.categories import PRODUCT_CATEGORIES, count_by_category
from calorie_calc.csv_import import CsvRowError
from calorie_calc.json_import import JsonItemError
from calorie_calc.database import check_database, connect_database, search_products
from calorie_calc.diary import MEAL_TYPES, MealEntry, total_nutrients
from calorie_calc.models import PortionNutrients, Product
from calorie_calc.norm import ACTIVITY_LEVELS, compare_with_norm, daily_norm
from calorie_calc.report import export_report_csv, export_report_text

MENU = """
1. Импорт продуктов из файла (CSV или JSON)
2. Поиск продукта
3. Расчёт порции
4. Добавить в рацион
5. Показать рацион и итог за день
6. Экспорт каталога в файл (CSV или JSON)
7. Добавить продукт в каталог
8. Удалить продукт из каталога
9. Изменить продукт в каталоге
10. Дневная норма и сравнение с рационом
11. Сохранить дневной отчёт в файл (TXT или CSV)
12. Продукты категории
13. Поиск по категории и калорийности
14. Статистика справочника по категориям
15. Загрузить каталог из справочной базы SQLite
16. Сохранить каталог в справочную базу SQLite
0. Выход"""


def _read_number(text: str) -> float:
    return float(text.replace(",", "."))


def _format_nutrients(item: PortionNutrients) -> str:
    return (
        f"{item.kcal} ккал, белки {item.protein} г, "
        f"жиры {item.fat} г, углеводы {item.carbs} г"
    )


def _choose_product(catalog: ProductCatalog) -> Product | None:
    """Спросить название и вернуть найденный продукт."""
    found = catalog.find_by_name(input("Название продукта: "))
    if not found:
        print("Продукт не найден.")
        return None
    if len(found) == 1:
        return found[0]
    for number, product in enumerate(found, start=1):
        print(f"{number}. {product.name}")
    try:
        return found[int(input("Номер из списка: ")) - 1]
    except (ValueError, IndexError):
        print("Неверный номер.")
        return None


def _import(catalog: ProductCatalog) -> ProductCatalog:
    path = input("Путь к файлу CSV или JSON: ").strip()
    errors: list[CsvRowError | JsonItemError] = []
    try:
        new_catalog = ProductCatalog(path, errors)
    except ValueError:
        print("Поддерживаются только файлы .csv и .json.")
        return catalog
    except OSError:
        print("Не удалось открыть файл.")
        return catalog
    print(f"Загружено продуктов: {len(new_catalog)}.")
    for error in errors:
        if isinstance(error, JsonItemError):
            print(f"Элемент {error.item}: {error.message}")
        else:
            print(f"Строка {error.line}: {error.message}")
    return new_catalog


def _export(catalog: ProductCatalog) -> None:
    """Сохранить текущий каталог (с изменениями) в CSV или JSON."""
    path = input("Путь к файлу CSV или JSON для сохранения: ").strip()
    try:
        saved = catalog.save(path)
    except ValueError:
        print("Поддерживаются только файлы .csv и .json.")
        return
    except OSError:
        print("Не удалось сохранить файл.")
        return
    print(f"Сохранено продуктов: {len(catalog)} в файл {saved}.")


def _add_product(catalog: ProductCatalog) -> None:
    """Спросить название и КБЖУ на 100 г и добавить продукт в каталог."""
    name = input("Название продукта: ")
    try:
        kcal = _read_number(input("Калорийность на 100 г, ккал: "))
        protein = _read_number(input("Белки на 100 г, г: "))
        fat = _read_number(input("Жиры на 100 г, г: "))
        carbs = _read_number(input("Углеводы на 100 г, г: "))
        product = catalog.add_product(name, kcal, protein, fat, carbs)
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    print(f"Продукт «{product.name}» добавлен (id {product.id}).")


def _remove_product(catalog: ProductCatalog) -> None:
    """Найти продукт по названию и удалить его после подтверждения."""
    product = _choose_product(catalog)
    if product is None:
        return
    answer = input(f"Удалить «{product.name}»? (д/н): ").strip().lower()
    if answer not in ("д", "да", "y", "yes"):
        print("Удаление отменено.")
        return
    catalog.remove_product(product.id)
    print(f"Продукт «{product.name}» удалён.")


def _ask_value(prompt: str, current: float) -> float:
    """Спросить число; пустой ввод оставляет текущее значение."""
    text = input(f"{prompt} [{current:g}]: ").strip()
    if not text:
        return current
    return _read_number(text)


def _edit_product(catalog: ProductCatalog) -> None:
    """Найти продукт по названию и изменить его название и КБЖУ на 100 г.

    Пустой ввод оставляет прежнее значение поля.
    """
    product = _choose_product(catalog)
    if product is None:
        return
    name = input(f"Новое название [{product.name}]: ").strip() or product.name
    try:
        kcal = _ask_value("Калорийность на 100 г, ккал", product.kcal_per_100g)
        protein = _ask_value("Белки на 100 г, г", product.protein_per_100g)
        fat = _ask_value("Жиры на 100 г, г", product.fat_per_100g)
        carbs = _ask_value("Углеводы на 100 г, г", product.carbs_per_100g)
        updated = catalog.update_product(product.id, name, kcal, protein, fat, carbs)
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    print(
        f"Продукт «{updated.name}» изменён: {updated.kcal_per_100g:g} ккал на 100 г "
        f"(Б {updated.protein_per_100g:g}, Ж {updated.fat_per_100g:g}, "
        f"У {updated.carbs_per_100g:g})."
    )


def _search(catalog: ProductCatalog) -> None:
    found = catalog.find_by_name(input("Запрос: "))
    if not found:
        print("Ничего не найдено.")
    for product in found:
        print(
            f"{product.name}: {product.kcal_per_100g} ккал на 100 г "
            f"(Б {product.protein_per_100g}, Ж {product.fat_per_100g}, "
            f"У {product.carbs_per_100g})"
        )


def _portion(catalog: ProductCatalog) -> None:
    product = _choose_product(catalog)
    if product is None:
        return
    try:
        grams = _read_number(input("Масса, г: "))
        print(_format_nutrients(catalog.calculate_portion(product, grams)))
    except ValueError as error:
        print(f"Ошибка: {error}")


def _add_to_diary(catalog: ProductCatalog, diary: list[MealEntry]) -> None:
    product = _choose_product(catalog)
    if product is None:
        return
    try:
        grams = _read_number(input("Масса, г: "))
        meal = input(f"Приём пищи ({', '.join(MEAL_TYPES)}): ")
        diary.append(MealEntry(product, grams, meal))
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    print("Запись добавлена.")


def _show_diary(diary: list[MealEntry]) -> None:
    if not diary:
        print("Рацион пуст.")
        return
    for entry in diary:
        print(f"{entry.meal}: {entry.product.name}, {entry.grams:g} г")
    print("Итого за день: " + _format_nutrients(total_nutrients(diary)))


def _norm(diary: list[MealEntry]) -> None:
    """Рассчитать дневную норму калорий и сравнить с ней рацион за день."""
    sex = input("Пол (м/ж): ")
    try:
        weight = _read_number(input("Вес, кг: "))
        height = _read_number(input("Рост, см: "))
        age = int(input("Возраст, лет: ").strip())
        activity = input(f"Активность ({', '.join(ACTIVITY_LEVELS)}): ")
        norm = daily_norm(sex, weight, height, age, activity)
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    eaten = total_nutrients(diary).kcal
    result = compare_with_norm(eaten, norm)
    print(f"Дневная норма: {norm:g} ккал. Съедено: {eaten:g} ккал.")
    if result["status"] == "остаток":
        print(f"До нормы осталось {result['remaining']:g} ккал.")
    elif result["status"] == "перебор":
        print(f"Норма превышена на {result['excess']:g} ккал.")
    else:
        print("Съедено ровно по норме.")


REPORT_WRITERS = {".txt": export_report_text, ".csv": export_report_csv}


def _save_report(diary: list[MealEntry]) -> None:
    """Сохранить отчёт за день в текстовый или CSV файл по расширению."""
    path = input("Путь к файлу отчёта (.txt или .csv): ").strip()
    suffix = path[path.rfind("."):].lower() if "." in path else ""
    writer = REPORT_WRITERS.get(suffix)
    if writer is None:
        print("Отчёт сохраняется только в файлы .txt и .csv.")
        return
    try:
        saved = writer(diary, path)
    except OSError:
        print("Не удалось записать файл.")
        return
    print(f"Отчёт сохранён: {saved} (записей: {len(diary)}).")


def _print_product(product: Product) -> None:
    print(
        f"{product.name} ({product.category}): {product.kcal_per_100g:g} ккал на 100 г "
        f"(Б {product.protein_per_100g:g}, Ж {product.fat_per_100g:g}, "
        f"У {product.carbs_per_100g:g})"
    )


def _category_products(catalog: ProductCatalog) -> None:
    """Показать продукты одной категории каталога."""
    print("Категории: " + ", ".join(PRODUCT_CATEGORIES) + ".")
    try:
        found = catalog.find_by_category(input("Категория: "))
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    if not found:
        print("В категории нет продуктов.")
        return
    for product in found:
        _print_product(product)
    print(f"Продуктов в категории: {len(found)}.")


def _optional_kcal(prompt: str) -> float | None:
    """Спросить границу калорийности; пустой ввод — без границы."""
    text = input(prompt).strip()
    return _read_number(text) if text else None


def _reference_search(catalog: ProductCatalog) -> None:
    """Поиск по части названия, категории и диапазону калорийности на 100 г.

    Пустой ввод не ограничивает условие. Каталог копируется в базу SQLite
    в памяти, поиск выполняет search_products.
    """
    query = input("Часть названия (пусто — любое): ")
    category = input("Категория (пусто — любая): ").strip() or None
    try:
        low = _optional_kcal("Калорийность от, ккал на 100 г (пусто — без границы): ")
        high = _optional_kcal("Калорийность до, ккал на 100 г (пусто — без границы): ")
        connection = connect_database()
        try:
            catalog.save_to_database(connection)
            found = search_products(connection, query, category, low, high)
        finally:
            connection.close()
    except (ValueError, TypeError) as error:
        print(f"Ошибка: {error}")
        return
    if not found:
        print("Ничего не найдено.")
        return
    for product in found:
        _print_product(product)
    print(f"Найдено продуктов: {len(found)}.")


def _statistics(catalog: ProductCatalog) -> None:
    """Число продуктов и средняя калорийность по категориям каталога."""
    products = catalog.products
    counts = count_by_category(products)
    for category, count in counts.items():
        if count:
            kcal = [p.kcal_per_100g for p in products if p.category == category]
            average = round(sum(kcal) / count, 1)
            print(f"{category}: {count} (в среднем {average:g} ккал на 100 г)")
        else:
            print(f"{category}: 0")
    filled = sum(1 for count in counts.values() if count)
    print(f"Всего продуктов: {len(products)}, категорий с продуктами: {filled} из {len(counts)}.")


def _load_database(catalog: ProductCatalog) -> ProductCatalog:
    """Заменить каталог продуктами из файла справочной базы SQLite."""
    path = input("Путь к файлу базы SQLite: ").strip()
    if not path or not Path(path).is_file():
        print("Файл базы не найден.")
        return catalog
    try:
        connection = connect_database(path)
    except (ValueError, sqlite3.DatabaseError):
        print("Не удалось открыть справочную базу.")
        return catalog
    try:
        new_catalog = ProductCatalog.from_database(connection)
        problems = check_database(connection)
    finally:
        connection.close()
    print(f"Загружено продуктов из базы: {len(new_catalog)}.")
    if problems:
        print(f"Проверка базы нашла проблем: {len(problems)}.")
        for problem in problems:
            print(f"- {problem}")
    return new_catalog


def _save_database(catalog: ProductCatalog) -> None:
    """Записать каталог в файл справочной базы SQLite вместо прежних продуктов."""
    path = input("Путь к файлу базы SQLite для сохранения: ").strip()
    if not path:
        print("Не указан путь к файлу базы.")
        return
    try:
        connection = connect_database(path)
    except (ValueError, sqlite3.DatabaseError):
        print("Не удалось открыть справочную базу.")
        return
    try:
        saved = catalog.save_to_database(connection)
    except ValueError as error:
        print(f"Ошибка: {error}")
        return
    finally:
        connection.close()
    print(f"Сохранено продуктов в базу: {saved}.")


def run(catalog: ProductCatalog | None = None) -> None:
    """Цикл меню до выбора пункта «Выход»."""
    if catalog is None:
        catalog = ProductCatalog()
    diary: list[MealEntry] = []
    while True:
        print(MENU)
        choice = input("Пункт меню: ").strip()
        if choice == "0":
            break
        if choice == "1":
            catalog = _import(catalog)
        elif choice == "2":
            _search(catalog)
        elif choice == "3":
            _portion(catalog)
        elif choice == "4":
            _add_to_diary(catalog, diary)
        elif choice == "5":
            _show_diary(diary)
        elif choice == "6":
            _export(catalog)
        elif choice == "7":
            _add_product(catalog)
        elif choice == "8":
            _remove_product(catalog)
        elif choice == "9":
            _edit_product(catalog)
        elif choice == "10":
            _norm(diary)
        elif choice == "11":
            _save_report(diary)
        elif choice == "12":
            _category_products(catalog)
        elif choice == "13":
            _reference_search(catalog)
        elif choice == "14":
            _statistics(catalog)
        elif choice == "15":
            catalog = _load_database(catalog)
        elif choice == "16":
            _save_database(catalog)
        else:
            print("Неизвестный пункт меню.")
