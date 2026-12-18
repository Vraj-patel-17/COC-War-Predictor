import json
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd
import streamlit as st

DATA = Path(__file__).resolve().parent.parent / "dashboard_data"

# Latest model comparison (from src/compare_phases.py). Update by hand after each rerun.
RESULTS = pd.DataFrame(
    {
        "Model": ["Constant (training win rate)", "Phase 1: Town Hall sum",
                  "Phase 2: player strength", "Phase 1 + Phase 2"],
        "Accuracy": [0.510, 0.494, 0.646, 0.637],
        "Log loss": [0.694, 0.698, 0.644, 0.648],
    }
)
RESULTS_NOTE = "655 decided wars, tested on 545 (time-ordered cross-validation). Accuracy standard error is about ±0.02."

st.set_page_config(page_title="Clash of Clans War Analytics", layout="wide")

if not (DATA / "summary.json").exists():
    st.error("No data found. Run `python src/export_dashboard_data.py` first.")
    st.stop()

s = json.loads((DATA / "summary.json").read_text())

st.title("Clash of Clans war analytics")
st.caption(f"Live data from the official API, collected by a scheduled pipeline. Data up to {s['last_update']} UTC.")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Wars collected", f"{s['wars_stored']:,}")
c2.metric("Decided wars (with a winner)", f"{s['decided_wars']:,}")
c3.metric("Wars with full player data", f"{s['wars_with_player_data']:,}")
c4.metric("Draw rate (finished wars)", f"{s['draw_rate']:.0%}")

tab1, tab2, tab3, tab4, tab5 = st.tabs(
    ["Model results", "Draws", "Lineup strength", "Map position", "Data quality"]
)

with tab1:
    st.subheader("Does player strength predict winners better than Town Hall level?")
    st.dataframe(RESULTS, hide_index=True)
    st.caption(RESULTS_NOTE)

with tab2:
    st.subheader("Draw rate by team size")
    draws = pd.read_csv(DATA / "draw_by_size.csv")
    st.bar_chart(draws.set_index("team_size")["draw_rate"])
    st.caption(f"{s['perfect_draw_rate']:.0%} of finished wars end with both clans at 100% destruction. Sizes with 10+ wars only.")

with tab3:
    st.subheader("Win rate vs hero strength gap")
    gap = pd.read_csv(DATA / "gap_win_rate.csv")
    fig, ax = plt.subplots(figsize=(7, 3.5))
    ax.errorbar(range(len(gap)), gap["win_rate"], yerr=gap["se"], fmt="o-", capsize=4)
    ax.axhline(0.5, color="gray", linestyle="--")
    ax.set_xticks(range(len(gap)))
    ax.set_xticklabels(gap["gap_bin"], rotation=20, ha="right")
    ax.set_ylabel("share of wars won by clan A")
    ax.set_xlabel("hero level sum difference (A minus B), quintiles")
    st.pyplot(fig)
    st.caption("Error bars show one standard error.")

    st.subheader("Hero levels as a share of max, by Town Hall level")
    hero = pd.read_csv(DATA / "hero_by_th.csv").set_index("th")
    st.line_chart(hero[["p25", "median", "p75"]])

with tab4:
    st.subheader("Average stars per attack by the attacker's map position")
    pos = pd.read_csv(DATA / "stars_by_position.csv")
    st.bar_chart(pos.set_index("position")["avg_stars"])
    st.dataframe(pos, hide_index=True)

with tab5:
    st.subheader("How many final results did the collector miss?")
    st.metric("Ended wars never recorded as finished", f"{s['missed_final_rate']:.0%}")
    st.caption("Wars whose end time passed 6+ hours before the last update but were never seen in the finished state.")