import json
import sqlite3
from pathlib import Path

import numpy as np
import pandas as pd

OUT = Path("dashboard_data")
OUT.mkdir(exist_ok=True)
TIME_FMT = "%Y%m%dT%H%M%S.%fZ"

db = sqlite3.connect("data/wars.db")

rows = []
for war_key, state, snapshot in db.execute("SELECT war_key, state, snapshot FROM wars"):
    w = json.loads(snapshot)
    a, b = sorted([w["clan"], w["opponent"]], key=lambda c: c["tag"])
    tie = a["stars"] == b["stars"]
    rows.append({
        "state": state,
        "team_size": w["teamSize"],
        "end_time": pd.to_datetime(w["endTime"], format=TIME_FMT, utc=True),
        "draw": tie and a["destructionPercentage"] == b["destructionPercentage"],
        "perfect": tie and a["destructionPercentage"] == 100.0 and b["destructionPercentage"] == 100.0,
    })
wars = pd.DataFrame(rows)
ended = wars[wars["state"] == "warEnded"]

f1 = pd.read_csv("data/features.csv")
f2 = pd.read_csv("data/features_players.csv")
d = f1.merge(f2, on="war_key")
d = d[d["label"].notna()].copy()

# Summary numbers
ref = pd.Timestamp(db.execute("SELECT MAX(updated_at) FROM wars").fetchone()[0], tz="UTC")
over = wars[wars["end_time"] < ref - pd.Timedelta(hours=6)]
summary = {
    "wars_stored": len(wars),
    "wars_ended": len(ended),
    "decided_wars": int(f1["label"].notna().sum()),
    "wars_with_player_data": len(f2),
    "draw_rate": float(ended["draw"].mean()),
    "perfect_draw_rate": float(ended["perfect"].mean()),
    "missed_final_rate": float((over["state"] != "warEnded").mean()),
    "last_update": str(ref)[:16],
}
(OUT / "summary.json").write_text(json.dumps(summary, indent=2))

# Draw rate by team size
by_size = ended.groupby("team_size")["draw"].agg(["count", "mean"]).reset_index()
by_size.columns = ["team_size", "wars", "draw_rate"]
by_size[by_size["wars"] >= 10].to_csv(OUT / "draw_by_size.csv", index=False)

# Win rate by hero strength gap
d["gap_bin"] = pd.qcut(d["hero_sum_diff"], 5)
g = d.groupby("gap_bin", observed=True)["label"].agg(["count", "mean"]).reset_index()
g["se"] = np.sqrt(g["mean"] * (1 - g["mean"]) / g["count"])
g["gap_bin"] = g["gap_bin"].astype(str)
g.columns = ["gap_bin", "wars", "win_rate", "se"]
g.to_csv(OUT / "gap_win_rate.csv", index=False)

# Stars by attacker position
atk_rows = []
for (snapshot,) in db.execute("SELECT snapshot FROM wars WHERE state = 'warEnded'"):
    w = json.loads(snapshot)
    n = w["teamSize"]
    for side in (w["clan"], w["opponent"]):
        for m in side.get("members", []):
            for atk in m.get("attacks", []):
                atk_rows.append({
                    "rel_pos": m["mapPosition"] / n,
                    "stars": atk["stars"],
                    "destruction": atk["destructionPercentage"],
                })
atk = pd.DataFrame(atk_rows)
atk["position"] = pd.cut(
    atk["rel_pos"], [0, 1 / 3, 2 / 3, 1.0],
    labels=["top third", "middle third", "bottom third"],
)
pos = atk.groupby("position", observed=True).agg(
    attacks=("stars", "count"), avg_stars=("stars", "mean"), avg_destruction=("destruction", "mean")
).reset_index()
pos.to_csv(OUT / "stars_by_position.csv", index=False)

# Hero level as a share of max, by Town Hall level
recs = []
for (data,) in db.execute("SELECT data FROM players"):
    p = json.loads(data)
    fr = [h[0] / h[1] for h in (p.get("heroes") or {}).values() if h[1]]
    recs.append({"th": p.get("th"), "hero_frac": np.mean(fr) if fr else np.nan})
pl = pd.DataFrame(recs).dropna()
pl = pl.groupby("th").filter(lambda x: len(x) >= 200)
hero = pl.groupby("th")["hero_frac"].quantile([0.25, 0.5, 0.75]).unstack()
hero.columns = ["p25", "median", "p75"]
hero.reset_index().to_csv(OUT / "hero_by_th.csv", index=False)

print(f"Wrote {len(list(OUT.iterdir()))} files to {OUT}/")