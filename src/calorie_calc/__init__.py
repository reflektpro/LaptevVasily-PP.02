"""Модуль калькулятора калорий. Учебная практика ПП.02."""

from calorie_calc.catalog import ProductCatalog
from calorie_calc.categories import (
    DEFAULT_CATEGORY,
    PRODUCT_CATEGORIES,
    count_by_category,
    normalize_category,
)
from calorie_calc.database import (
    ENERGY_TOLERANCE_KCAL,
    ENERGY_TOLERANCE_SHARE,
    SCHEMA_VERSION,
    check_database,
    check_product,
    connect_database,
    count_products,
    create_schema,
    export_database,
    get_product,
    import_to_database,
    insert_product,
    insert_products,
    list_categories,
    list_products,
    name_key,
    replace_products,
    search_products,
)
from calorie_calc.diary import MEAL_TYPES, MealEntry, total_nutrients
from calorie_calc.csv_import import CsvRowError, import_products
from calorie_calc.export import (
    EXPORT_FIELDS,
    export_products_csv,
    export_products_json,
    save_products,
)
from calorie_calc.json_import import JsonItemError, import_products_json
from calorie_calc.loader import SUPPORTED_EXTENSIONS, load_products
from calorie_calc.models import PortionNutrients, Product, calculate_portion
from calorie_calc.report import export_report_csv, export_report_text
from calorie_calc.norm import ACTIVITY_LEVELS, compare_with_norm, daily_norm

__version__ = "1.12.0"

__all__ = [
    "ACTIVITY_LEVELS",
    "DEFAULT_CATEGORY",
    "ENERGY_TOLERANCE_KCAL",
    "ENERGY_TOLERANCE_SHARE",
    "EXPORT_FIELDS",
    "MEAL_TYPES",
    "PRODUCT_CATEGORIES",
    "SCHEMA_VERSION",
    "SUPPORTED_EXTENSIONS",
    "MealEntry",
    "CsvRowError",
    "JsonItemError",
    "PortionNutrients",
    "Product",
    "ProductCatalog",
    "calculate_portion",
    "check_database",
    "check_product",
    "compare_with_norm",
    "connect_database",
    "count_products",
    "count_by_category",
    "create_schema",
    "daily_norm",
    "export_database",
    "export_products_csv",
    "export_products_json",
    "export_report_csv",
    "export_report_text",
    "get_product",
    "import_products",
    "import_products_json",
    "import_to_database",
    "insert_product",
    "insert_products",
    "list_categories",
    "list_products",
    "load_products",
    "name_key",
    "normalize_category",
    "replace_products",
    "save_products",
    "search_products",
    "total_nutrients",
    "__version__",
]
