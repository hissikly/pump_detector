"""Streamlit-дашборд детектора пампов.

Запуск:
  streamlit run app.py

Показывает:
  - таблицу найденных эпизодов с метриками
  - интерактивный график выбранного эпизода (цена + сигналы)
  - сводку по инструментам
"""
from __future__ import annotations

from datetime import timedelta

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

from src.config import DATA_DIR

PAD = timedelta(hours=1)

st.set_page_config(page_title="Детектор пампов MOEX", layout="wide")


@st.cache_data
def load():
    episodes = pd.read_parquet(DATA_DIR / "episodes_validated.parquet")
    scored = pd.read_parquet(DATA_DIR / "scored.parquet")
    return episodes, scored


episodes, scored = load()

st.title("Детектор пампов на данных MOEX ALGOPACK")
st.caption(
    "Связка сигналов: скачок цены + всплеск объёма + концентрация (HI2) + "
    "Mega Alert. Подозрительные эпизоды ранжируются по pump_score "
    "(разгон цены и последующий откат)."
)

# --- Боковая панель: фильтры ------------------------------------------------
with st.sidebar:
    st.header("Фильтры")
    secids = sorted(episodes["secid"].unique())
    chosen = st.multiselect("Инструменты", secids, default=secids)
    hide_open = st.checkbox("Скрыть эпизоды на открытии торгов", value=True)
    min_score = st.slider("Мин. pump_score", 0.0, float(episodes["pump_score"].max()),
                          0.0, 0.1)

ep = episodes[episodes["secid"].isin(chosen)]
if hide_open:
    ep = ep[ep["is_open_bar"] == 0]
ep = ep[ep["pump_score"] >= min_score].reset_index(drop=True)

# --- Сводка -----------------------------------------------------------------
c1, c2, c3, c4 = st.columns(4)
c1.metric("Эпизодов", len(ep))
c2.metric("Инструментов", ep["secid"].nunique() if not ep.empty else 0)
c3.metric("Макс. разгон, %", f"{ep['move_before_pct'].abs().max():.2f}" if not ep.empty else "—")
c4.metric("Макс. pump_score", f"{ep['pump_score'].max():.2f}" if not ep.empty else "—")

# --- Таблица эпизодов -------------------------------------------------------
st.subheader("Найденные эпизоды")
show_cols = ["secid", "start", "max_score", "max_pricejump",
             "move_before_pct", "reversal_pct", "had_alert", "had_hi2",
             "had_volume", "pump_score"]
st.dataframe(ep[show_cols], use_container_width=True, hide_index=True)

# --- График выбранного эпизода ---------------------------------------------
st.subheader("Разбор эпизода")
if ep.empty:
    st.info("Нет эпизодов под текущие фильтры.")
else:
    labels = [
        f"{i}: {r['secid']} {r['start']:%Y-%m-%d %H:%M} "
        f"(score {r['pump_score']:.2f})"
        for i, r in ep.iterrows()
    ]
    idx = st.selectbox("Выбери эпизод", range(len(ep)),
                       format_func=lambda i: labels[i])
    row = ep.iloc[idx]

    series = scored[(scored["market"] == row["market"]) &
                    (scored["secid"] == row["secid"])].sort_values("dt")
    win = series[(series["dt"] >= row["start"] - PAD) &
                 (series["dt"] <= row["end"] + PAD)]

    fig, ax = plt.subplots(figsize=(12, 5))
    ax.plot(win["dt"], win["pr_close"], color="#1f77b4", lw=1.6, label="Цена")
    ax.axvspan(row["start"], row["end"], color="#ff9896", alpha=0.35,
               label="Эпизод")

    sp = win[win["sig_price"] == 1]
    sv = win[win["sig_volume"] == 1]
    sa = win[win["sig_alert"] == 1]
    ax.scatter(sp["dt"], sp["pr_close"], color="#d62728", s=70, marker="^",
               zorder=5, label="Скачок цены")
    ax.scatter(sv["dt"], sv["pr_close"], color="#9467bd", s=45, marker="o",
               zorder=4, label="Всплеск объёма")
    ax.scatter(sa["dt"], sa["pr_close"], color="black", s=90, marker="x",
               zorder=6, label="Mega Alert")

    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.set_ylabel("Цена, руб")
    ax.grid(alpha=0.25)
    ax.legend(fontsize=8)
    st.pyplot(fig)

    a, b, c = st.columns(3)
    a.metric("Разгон до пика, %", f"{row['move_before_pct']:+.2f}")
    b.metric("Откат после пика, %", f"{row['reversal_pct']:+.2f}")
    c.metric("Сигналов сработало",
             int(row["had_alert"] + row["had_hi2"] + row["had_volume"]))
