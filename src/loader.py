"""Загрузчик истории ALGOPACK по выбранным инструментам.

Использует ОБЩИЕ эндпоинты (.../tradestats.json?date=...), потому что только
они корректно отдают данные за конкретную дату. Эндпоинты с тикером в пути
игнорируют параметр date и возвращают только последний день — для истории
не годятся.

Каждый день тянем все страницы и фильтруем нужные инструменты на своей стороне.
Дни обрабатываются параллельно (узкое место — сеть).

Модули:
  - tradestats — свечи 5 мин (цена, объём, дисбаланс, у фьючерсов OI)
  - hi2        — индекс концентрации
  - alerts     — Mega Alerts (готовые аномалии)

Запуск:
  python -m src.loader --start 2024-10-01 --end 2024-10-31
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import date, timedelta

import pandas as pd

from .api import iter_pages
from .config import DATA_DIR

# Акции фильтруем по secid, фьючерсы — по asset_code.
# SBER — голубая фишка (контроль, пампов не бывает).
# Остальные — 3-й эшелон (низкая ликвидность, здесь и случаются пампы).
EQ_SECIDS = {"SBER", "ROLO", "NKSH", "TUZA", "AMEZ"}
FO_ASSETS = {"Si"}

MODULES = ["tradestats", "hi2", "alerts"]

# Сколько дней качать одновременно
WORKERS = 6


def daterange(start: date, end: date) -> list[date]:
    days = []
    d = start
    while d <= end:
        if d.weekday() < 5:  # пропускаем выходные
            days.append(d)
        d += timedelta(days=1)
    return days


def keep(row: dict) -> bool:
    """Нужный ли это инструмент (акция SBER или фьючерс серии Si)."""
    if row.get("secid") in EQ_SECIDS:
        return True
    return row.get("asset_code") in FO_ASSETS


def fetch_day(module: str, day: date) -> list[dict]:
    """Скачать один день модуля (все страницы) и оставить нужные инструменты."""
    rows: list[dict] = []
    for market in ("eq", "fo"):
        src_path = f"datashop/algopack/{market}/{module}.json"
        for page in iter_pages(src_path, "data", {"date": day.isoformat()}):
            for r in page:
                if keep(r):
                    r["market"] = market
                    rows.append(r)
    return rows


def load_module(module: str, days: list[date]) -> pd.DataFrame:
    all_rows: list[dict] = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        futures = {ex.submit(fetch_day, module, d): d for d in days}
        for fut in as_completed(futures):
            d = futures[fut]
            rows = fut.result()
            all_rows.extend(rows)
            print(f"  {module} {d}: +{len(rows)}")
    return pd.DataFrame(all_rows)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", required=True, help="YYYY-MM-DD")
    ap.add_argument("--end", required=True, help="YYYY-MM-DD")
    args = ap.parse_args()

    days = daterange(date.fromisoformat(args.start), date.fromisoformat(args.end))

    for module in MODULES:
        print(f"== Модуль {module} ({len(days)} дней) ==")
        df = load_module(module, days)
        if not df.empty:
            df = df.sort_values(["tradedate", "tradetime", "secid"]).reset_index(drop=True)
        out = DATA_DIR / f"{module}.parquet"
        df.to_parquet(out, index=False)
        print(f"  -> сохранено {len(df)} строк в {out}\n")


if __name__ == "__main__":
    main()
