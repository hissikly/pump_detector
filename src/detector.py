"""Детектор подозрительных эпизодов (возможных пампов) — скоринг по правилам.

Сознательно НЕ ML: прозрачные правила легче объяснить и проверить.
Каждый признак даёт баллы, сумма = suspicion_score. Бары выше порога
группируются в эпизоды (соседние срабатывания = один эпизод).

Сигналы и их вес:
  - price_jump_z высокий  -> цена дёрнулась сильнее обычного   (вес 2)
  - volume_z высокий      -> аномальный всплеск объёма          (вес 1)
  - alert_flag            -> биржа отметила аномалию (Mega Alert)(вес 2)
  - hi2_z высокий         -> в этот день концентрация выше нормы (вес 1)

Запуск:
  python -m src.detector
"""
from __future__ import annotations

import pandas as pd

from .config import DATA_DIR

# Пороги срабатывания сигналов
PRICEJUMP_Z = 2.5   # скачок цены: 2.5 сигмы от своего часа
VOLUME_Z = 2.5      # всплеск объёма
HI2_Z = 1.5         # повышенная дневная концентрация

# Баллы за каждый сработавший сигнал
W_PRICE = 2
W_VOLUME = 1
W_ALERT = 2
W_HI2 = 1

# Порог: с какого балла бар считаем подозрительным
SCORE_THRESHOLD = 3

# Разрыв (в барах), при котором подозрительные бары считаются разными эпизодами
EPISODE_GAP = 3  # 3 бара = 15 минут тишины


def score(feat: pd.DataFrame) -> pd.DataFrame:
    feat = feat.copy()

    sig_price = (feat["pricejump_z"] > PRICEJUMP_Z).fillna(False)
    sig_volume = (feat["volume_z"] > VOLUME_Z).fillna(False)
    sig_alert = feat["alert_flag"].astype(bool)
    sig_hi2 = (feat["hi2_z"] > HI2_Z).fillna(False)

    feat["sig_price"] = sig_price.astype(int)
    feat["sig_volume"] = sig_volume.astype(int)
    feat["sig_alert"] = sig_alert.astype(int)
    feat["sig_hi2"] = sig_hi2.astype(int)

    feat["suspicion_score"] = (
        W_PRICE * sig_price
        + W_VOLUME * sig_volume
        + W_ALERT * sig_alert
        + W_HI2 * sig_hi2
    )
    return feat


def find_episodes(feat: pd.DataFrame) -> pd.DataFrame:
    """Сгруппировать подозрительные бары в эпизоды по каждому инструменту."""
    episodes = []
    hot = feat[feat["suspicion_score"] >= SCORE_THRESHOLD]

    for (market, secid), g in hot.groupby(["market", "secid"]):
        g = g.sort_values("dt").reset_index(drop=True)
        if g.empty:
            continue

        # номер эпизода растёт, когда между барами разрыв больше EPISODE_GAP
        bar_idx = (g["dt"].diff().dt.total_seconds() / 300).fillna(0)
        ep_id = (bar_idx > EPISODE_GAP).cumsum()

        for _, sub in g.groupby(ep_id):
            episodes.append({
                "market": market,
                "secid": secid,
                "start": sub["dt"].iloc[0],
                "end": sub["dt"].iloc[-1],
                "bars": len(sub),
                "max_score": int(sub["suspicion_score"].max()),
                "sum_score": int(sub["suspicion_score"].sum()),
                "max_pricejump": round(float(sub["price_jump"].max()), 3),
                "had_alert": int(sub["sig_alert"].max()),
                "had_hi2": int(sub["sig_hi2"].max()),
                "had_volume": int(sub["sig_volume"].max()),
                "price_at_start": float(sub["pr_close"].iloc[0]),
                "price_at_peak": float(sub.loc[sub["price_jump"].idxmax(), "pr_close"]),
            })

    ep = pd.DataFrame(episodes)
    if not ep.empty:
        ep = ep.sort_values("sum_score", ascending=False).reset_index(drop=True)
    return ep


def run() -> pd.DataFrame:
    feat = pd.read_parquet(DATA_DIR / "features.parquet")
    feat = score(feat)
    feat.to_parquet(DATA_DIR / "scored.parquet", index=False)

    episodes = find_episodes(feat)
    episodes.to_parquet(DATA_DIR / "episodes.parquet", index=False)

    print(f"Подозрительных баров (score>={SCORE_THRESHOLD}): "
          f"{int((feat['suspicion_score'] >= SCORE_THRESHOLD).sum())}")
    print(f"Эпизодов найдено: {len(episodes)}\n")
    if not episodes.empty:
        cols = ["secid", "start", "bars", "max_score", "sum_score",
                "max_pricejump", "had_alert", "had_hi2", "had_volume"]
        print("Топ-10 эпизодов по сумме баллов:")
        print(episodes[cols].head(10).to_string(index=False))
    return episodes


if __name__ == "__main__":
    run()
