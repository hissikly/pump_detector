"""Сборка признаков (фич) для детектора пампов.

Идея: привести всё к единой 5-минутной сетке по каждому инструменту и
посчитать признаки, которые в сумме намекают на искусственный разгон цены.

Источники и что из них берём:
  - tradestats — цена и объём -> price_jump, volume_spike (внутридневные)
  - alerts     — Mega Alerts  -> alert_flag (была ли аномалия в эту 5-минутку)
  - hi2        — концентрация -> hi2_z (дневной фон, один на день)

Запуск:
  python -m src.features
"""
from __future__ import annotations

import pandas as pd

from .config import DATA_DIR

# Активные инструменты. Берём ОДИН ликвидный фьючерс (SiZ4),
# дальние контракты Si отбрасываем — они шумят.
# SBER — голубая фишка (контроль), остальные — 3-й эшелон.
INSTRUMENTS = {
    ("eq", "SBER"),
    ("eq", "ROLO"),
    ("eq", "NKSH"),
    ("eq", "TUZA"),
    ("eq", "AMEZ"),
    ("fo", "SiZ4"),
}

# Основная метрика концентрации
HI2_METRIC = "hhi_volume"

# Окна (в 5-минутных барах): 3 бара = 15 минут
ROLL = 12  # ~1 час, база для скользящих статистик


def _ts(df: pd.DataFrame) -> pd.DataFrame:
    """Добавить единый столбец-время dt из tradedate+tradetime."""
    df = df.copy()
    df["dt"] = pd.to_datetime(
        df["tradedate"].astype(str) + " " + df["tradetime"].astype(str)
    )
    return df


def _select(df: pd.DataFrame) -> pd.DataFrame:
    """Оставить только нужные инструменты (векторизованно)."""
    pairs = list(zip(df["market"], df["secid"]))
    mask = pd.Series([p in INSTRUMENTS for p in pairs], index=df.index)
    return df[mask]


def zscore(s: pd.Series, window: int) -> pd.Series:
    """Скользящий z-score: на сколько сигм текущее значение выше нормы."""
    mean = s.rolling(window, min_periods=window // 2).mean()
    std = s.rolling(window, min_periods=window // 2).std()
    return (s - mean) / std.replace(0, pd.NA)


def build_price_features(trades: pd.DataFrame) -> pd.DataFrame:
    """Внутридневные фичи цены/объёма по каждому инструменту."""
    trades = _select(_ts(trades))
    out = []
    for (market, secid), g in trades.groupby(["market", "secid"]):
        g = g.sort_values("dt").reset_index(drop=True)

        # price_jump: модуль % изменения цены за бар (pr_change уже в %)
        g["price_jump"] = g["pr_change"].abs()

        # резкость объёма относительно своего часа
        g["volume_z"] = zscore(g["vol"].astype(float), ROLL)

        # резкость цены относительно своего часа
        g["pricejump_z"] = zscore(g["price_jump"].astype(float), ROLL)

        out.append(g[[
            "dt", "tradedate", "tradetime", "market", "secid",
            "pr_close", "pr_change", "vol", "disb",
            "price_jump", "volume_z", "pricejump_z",
        ]])
    return pd.concat(out, ignore_index=True)


def build_alert_flags(alerts: pd.DataFrame) -> pd.DataFrame:
    """По каждой 5-минутке: был ли Mega Alert и какого типа."""
    alerts = _select(_ts(alerts))
    a = alerts[["dt", "market", "secid", "alert_type"]].copy()
    a["alert_flag"] = 1
    return a


def build_hi2_daily(hi2: pd.DataFrame) -> pd.DataFrame:
    """Дневной z-score концентрации (один на день на инструмент)."""
    hi2 = _select(hi2)
    h = hi2[hi2["metric"] == HI2_METRIC].copy()
    out = []
    for (market, secid), g in h.groupby(["market", "secid"]):
        g = g.sort_values("tradedate").reset_index(drop=True)
        g["hi2_z"] = zscore(g["value"].astype(float), 10)
        out.append(g[["tradedate", "market", "secid", "value", "hi2_z"]])
    res = pd.concat(out, ignore_index=True)
    return res.rename(columns={"value": "hi2_value"})


def build() -> pd.DataFrame:
    trades = pd.read_parquet(DATA_DIR / "tradestats.parquet")
    alerts = pd.read_parquet(DATA_DIR / "alerts.parquet")
    hi2 = pd.read_parquet(DATA_DIR / "hi2.parquet")

    feat = build_price_features(trades)
    flags = build_alert_flags(alerts)
    daily = build_hi2_daily(hi2)

    # приклеиваем alert_flag по точному времени бара
    feat = feat.merge(flags, on=["dt", "market", "secid"], how="left")
    feat["alert_flag"] = feat["alert_flag"].fillna(0).astype(int)

    # приклеиваем дневной hi2_z
    feat = feat.merge(daily, on=["tradedate", "market", "secid"], how="left")

    feat = feat.sort_values(["market", "secid", "dt"]).reset_index(drop=True)
    out = DATA_DIR / "features.parquet"
    feat.to_parquet(out, index=False)
    print(f"Фичи: {len(feat)} строк -> {out}")
    print(feat[["dt", "secid", "pr_close", "price_jump",
                "volume_z", "alert_flag", "hi2_z"]].head(8).to_string())
    return feat


if __name__ == "__main__":
    build()
