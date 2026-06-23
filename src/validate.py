"""Валидация эпизодов: что произошло с ценой ПОСЛЕ срабатывания.

Классический pump-and-dump: цену резко задрали -> потом она откатилась.
Поэтому для каждого эпизода считаем:
  - move_before — насколько цена выросла/упала за эпизод (% от старта к пику)
  - reversal    — насколько откатилась за N баров после пика (% от пика)

Высокий reversal при заметном move_before = сильный признак искусственного
разгона, а не органического тренда. Также помечаем "утренние" эпизоды
(старт на открытии), где всплеск объёма обычно ложный.

Запуск:
  python -m src.validate
"""
from __future__ import annotations

import pandas as pd

from .config import DATA_DIR

# Сколько баров СМОТРИМ ДО пика (разгон) и ПОСЛЕ пика (откат)
LOOKBACK = 6   # 30 минут до пика
LOOKAHEAD = 6  # 30 минут после пика


def _price_series(scored: pd.DataFrame, market: str, secid: str) -> pd.DataFrame:
    g = scored[(scored["market"] == market) & (scored["secid"] == secid)]
    return g.sort_values("dt").reset_index(drop=True)


def enrich(episodes: pd.DataFrame, scored: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for _, ep in episodes.iterrows():
        series = _price_series(scored, ep["market"], ep["secid"])

        # индекс бара с пиковым скачком цены внутри эпизода
        window = series[(series["dt"] >= ep["start"]) & (series["dt"] <= ep["end"])]
        if window.empty:
            continue
        peak_idx = window["price_jump"].idxmax()
        peak_pos = series.index.get_loc(peak_idx)

        price_peak = float(series.loc[peak_idx, "pr_close"])

        # цена за LOOKBACK баров ДО пика (откуда начался разгон)
        before_pos = max(peak_pos - LOOKBACK, 0)
        price_start = float(series.iloc[before_pos]["pr_close"])

        # цена через LOOKAHEAD баров ПОСЛЕ пика
        after_pos = min(peak_pos + LOOKAHEAD, len(series) - 1)
        price_after = float(series.iloc[after_pos]["pr_close"])

        move_before = (price_peak - price_start) / price_start * 100
        # откат относительно пиковой цены
        reversal = (price_peak - price_after) / price_peak * 100

        rec = ep.to_dict()
        rec["move_before_pct"] = round(move_before, 3)
        rec["reversal_pct"] = round(reversal, 3)
        rec["is_open_bar"] = int(str(ep["start"]).endswith("10:05:00"))
        # pump_score: настоящий памп = сильно выросло И потом откатилось в ту же сторону.
        # Берём min из двух плеч: разгон без отката (или наоборот) — не памп.
        rec["pump_score"] = round(min(abs(move_before), abs(reversal)), 3)
        rows.append(rec)

    res = pd.DataFrame(rows)
    if not res.empty:
        res = res.sort_values(
            ["is_open_bar", "pump_score"], ascending=[True, False]
        ).reset_index(drop=True)
    return res


def run() -> pd.DataFrame:
    episodes = pd.read_parquet(DATA_DIR / "episodes.parquet")
    scored = pd.read_parquet(DATA_DIR / "scored.parquet")

    enriched = enrich(episodes, scored)
    enriched.to_parquet(DATA_DIR / "episodes_validated.parquet", index=False)

    cols = ["secid", "start", "max_score", "max_pricejump",
            "move_before_pct", "reversal_pct", "had_alert", "had_hi2",
            "is_open_bar", "pump_score"]
    print("Топ-10 эпизодов (исключая открытие), по pump_score:")
    print(enriched[cols].head(10).to_string(index=False))
    return enriched


if __name__ == "__main__":
    run()
