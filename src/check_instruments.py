"""Проверка, как отфильтровать наши инструменты (SBER, Si) в данных.

Запуск:  python -m src.check_instruments
"""
from .api import iter_pages

DATE = "2024-10-15"


def collect(path: str, block: str = "data") -> list[dict]:
    rows: list[dict] = []
    for page in iter_pages(path, block, {"date": DATE}):
        rows.extend(page)
    return rows


def main() -> None:
    # Акции: ищем SBER
    eq = collect("datashop/algopack/eq/tradestats.json")
    sber = sorted({r["secid"] for r in eq if r["secid"] == "SBER"})
    print("SBER в eq/tradestats:", sber, "| всего строк:", len(eq))

    # Фьючерсы: ищем asset_code == 'Si' и какие secid под ним
    fo = collect("datashop/algopack/fo/tradestats.json")
    si_secids = sorted({r["secid"] for r in fo if r.get("asset_code") == "Si"})
    print("asset_code='Si' -> secids:", si_secids)

    # На всякий — все уникальные asset_code, где встречается 'Si'
    assets = sorted({r.get("asset_code") for r in fo if r.get("asset_code")})
    si_like = [a for a in assets if "Si" in a or "si" in a]
    print("asset_code, похожие на Si:", si_like)


if __name__ == "__main__":
    main()
