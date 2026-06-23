"""Карточки подозрительных эпизодов: график цены с отметками сигналов.

Для каждого топ-эпизода рисуем:
  - цену вокруг эпизода (час до и час после)
  - вертикальную зону самого эпизода
  - метки сработавших сигналов (объём / алерт / концентрация)
  - подпись с метриками (разгон, откат, pump_score)

Запуск:
  python -m src.report            # топ-6 эпизодов в data/cards/
  python -m src.report --top 12
"""
from __future__ import annotations

import argparse
from datetime import timedelta

import matplotlib

matplotlib.use("Agg")  # без GUI, просто сохраняем картинки
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from .config import DATA_DIR

CARDS_DIR = DATA_DIR / "cards"
CARDS_DIR.mkdir(exist_ok=True)

# Сколько времени показываем вокруг эпизода
PAD = timedelta(hours=1)


def _series(scored: pd.DataFrame, market: str, secid: str) -> pd.DataFrame:
    g = scored[(scored["market"] == market) & (scored["secid"] == secid)]
    return g.sort_values("dt").reset_index(drop=True)


def draw_card(ep: pd.Series, scored: pd.DataFrame, path) -> None:
    series = _series(scored, ep["market"], ep["secid"])

    lo = ep["start"] - PAD
    hi = ep["end"] + PAD
    win = series[(series["dt"] >= lo) & (series["dt"] <= hi)].copy()
    if win.empty:
        return

    fig, ax = plt.subplots(figsize=(11, 5))

    # линия цены
    ax.plot(win["dt"], win["pr_close"], color="#1f77b4", lw=1.6, label="Цена (close)")

    # зона эпизода
    ax.axvspan(ep["start"], ep["end"], color="#ff9896", alpha=0.35,
               label="Эпизод (подозрение)")

    # метки сигналов
    sig_vol = win[win["sig_volume"] == 1]
    sig_alert = win[win["sig_alert"] == 1]
    sig_price = win[win["sig_price"] == 1]

    ax.scatter(sig_price["dt"], sig_price["pr_close"], color="#d62728",
               s=70, zorder=5, marker="^", label="Скачок цены")
    ax.scatter(sig_vol["dt"], sig_vol["pr_close"], color="#9467bd",
               s=45, zorder=4, marker="o", label="Всплеск объёма")
    ax.scatter(sig_alert["dt"], sig_alert["pr_close"], color="#000000",
               s=90, zorder=6, marker="x", label="Mega Alert")

    title = (
        f"{ep['secid']}  |  {ep['start']:%Y-%m-%d %H:%M}  "
        f"разгон {ep['move_before_pct']:+.2f}%  откат {ep['reversal_pct']:+.2f}%  "
        f"pump_score={ep['pump_score']:.2f}"
    )
    ax.set_title(title, fontsize=11)
    ax.set_ylabel("Цена, руб")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.grid(alpha=0.25)
    ax.legend(loc="best", fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--top", type=int, default=6, help="сколько эпизодов рисовать")
    args = ap.parse_args()

    episodes = pd.read_parquet(DATA_DIR / "episodes_validated.parquet")
    scored = pd.read_parquet(DATA_DIR / "scored.parquet")

    # берём топ, исключая открытие торгов (там объём ложно высокий)
    top = episodes[episodes["is_open_bar"] == 0].head(args.top)

    for i, (_, ep) in enumerate(top.iterrows(), 1):
        fname = f"{i:02d}_{ep['secid']}_{ep['start']:%Y%m%d_%H%M}.png"
        path = CARDS_DIR / fname
        draw_card(ep, scored, path)
        print(f"  сохранено: {path.name}  "
              f"(разгон {ep['move_before_pct']:+.2f}%, откат {ep['reversal_pct']:+.2f}%)")

    print(f"\nГотово: {len(top)} карточек в {CARDS_DIR}")


if __name__ == "__main__":
    main()
