"""Разведка эндпоинтов: какие модули отдаются ключом и как зовутся поля.

Запуск:  python -m src.probe_endpoints
"""
from .api import get_json

DATE = "2024-10-15"

# Кандидаты путей по модулям. eq = акции, fo = фьючерсы.
CANDIDATES = {
    "HI2 (акции)": ("datashop/algopack/eq/hi2.json", {"date": DATE}),
    "HI2 (фьючерсы)": ("datashop/algopack/fo/hi2.json", {"date": DATE}),
    "MegaAlerts (акции)": ("datashop/algopack/eq/alerts.json", {"date": DATE}),
    "MegaAlerts (фьючерсы)": ("datashop/algopack/fo/alerts.json", {"date": DATE}),
    "MegaAlerts (eq megaalerts)": ("datashop/algopack/eq/megaalerts.json", {"date": DATE}),
    "FUTOI": ("datashop/algopack/fo/futoi.json", {"date": DATE}),
    "Candles eq (tradestats)": ("datashop/algopack/eq/tradestats.json", {"date": DATE}),
    "Candles fo (tradestats)": ("datashop/algopack/fo/tradestats.json", {"date": DATE}),
    "obstats fo": ("datashop/algopack/fo/obstats.json", {"date": DATE}),
}


def probe(name: str, path: str, params: dict) -> None:
    print(f"\n=== {name} ===")
    print(f"  {path} {params}")
    try:
        payload = get_json(path, params)
    except Exception as e:
        print(f"  ОШИБКА: {e}")
        return

    print("  Блоки:", list(payload.keys()))
    data = payload.get("data", {})
    cols = data.get("columns", [])
    rows = data.get("data", [])
    print("  Колонки:", cols)
    print("  Строк:", len(rows))
    if rows:
        print("  Пример строки:", dict(zip(cols, rows[0])))


def main() -> None:
    for name, (path, params) in CANDIDATES.items():
        probe(name, path, params)


if __name__ == "__main__":
    main()
