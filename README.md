# Clash of Clans War Analytics

An exploratory data science project on Clash of Clans clan wars, built on live data from the official API. It asks what shapes war outcomes (matchmaking, draws, lineup strength, map position) and tests one hypothesis along the way: **does player strength (hero levels, war history) explain who wins better than Town Hall level alone?**

**Live dashboard:** https://YOUR-APP.streamlit.app (refreshes automatically every few hours)

## Key findings

- **Town Hall level carries no measurable signal.** A model using Town Hall level performs no better than always predicting the training win rate (about 50% accuracy). Matchmaking pairs clans with similar lineups, so there is little to separate them.
- **Player strength does.** Features built from hero levels, hero equipment and lifetime war stars raise accuracy to about 65% and improve log loss by about 0.055 over the Town Hall model (see Results for the numbers and the uncertainty).
- **Roughly a quarter of finished wars are exact draws**, usually both clans destroying every base. These wars have no winner to predict and are excluded from modeling.
- **The effect is modest.** Even with full lineup information, about a third of decided wars go against the prediction.

More findings (draw rate by team size, stars by map position, how maxed heroes are at each Town Hall level) are in the dashboard and in `notebooks/01_exploration.ipynb`.

## Why the data pipeline matters

The API only shows wars happening *right now*, with no history. So the project includes its own collection pipeline that snapshots wars as they happen and records the result when they end. The dataset exists only because the pipeline ran, and it keeps growing.

## How it works

```
Clash of Clans API  (via RoyaleAPI proxy)
        |
        v
collector.py  -- polls ~300 war-active clans on a schedule (GitHub Actions)
        |
        +--> wars table     raw war snapshot, updated until the war ends
        +--> players table  compact player stats, fetched once during preparation
        |
        v
features.py / features_players.py  -- one row per war, label from the final result
        |
        v
compare_phases.py  -- time-ordered cross-validation, Phase 1 vs Phase 2
        |
        v
export_dashboard_data.py  -->  dashboard_data/  -->  Streamlit dashboard
```

- **Clan list:** `build_clan_list.py` searches for clans that war frequently (30+ members) and saves their tags.
- **War snapshots:** `collector.py` stores the full raw JSON for each war. Wars seen from both clans' sides share one key, so nothing is stored twice.
- **Player snapshots:** for wars still in preparation, the collector fetches each member's profile once and stores a compact record (Town Hall, hero levels, hero equipment, war stars, trophies). Fetching during preparation means the values match what each side had before any attack.
- **Scheduling:** a GitHub Actions workflow runs the collector roughly every 4 hours, so no machine has to stay on. The database is gzip-compressed and stored on a separate `data` branch (it exceeds GitHub's 100 MB per-file limit uncompressed).
- **Dashboard refresh:** the same workflow rebuilds the features, reruns the model comparison, exports small summary files to `dashboard_data/`, and commits them to `main`. Streamlit Cloud redeploys on that commit.

## Features

All features use preparation-phase information only, so nothing leaks from the battle itself. Clans are ordered by tag as "A" and "B", and every feature is A minus B, so the model cannot learn a bias from which clan was polled.

**Phase 1: Town Hall.** Town Hall level statistics per clan (sum, average, max, min, top-10 average), clan level, and map-position matchups (comparing the bases at the same map position, since that is who attacks whom).

**Phase 2: player strength.** Average hero level sum, average hero level as a share of max, total hero equipment level, lifetime war stars, and map-position matchups by hero strength.

## Method

- **Label:** the clan with more stars wins; ties go to the higher destruction percentage. Exact ties (draws) are excluded.
- **Evaluation:** time-ordered cross-validation (5 folds), so every model is tested only on wars newer than its training data.
- **Same wars for every model:** wars with a winner and complete player data for both lineups.
- **Models:** logistic regression with standard scaling and L2 regularization (C = 0.3), chosen in advance and not tuned on the results.
- **Baseline:** a constant model that predicts the training win rate and ignores the lineups. A model only shows signal if it beats this.
- **Feature set fixed before the comparison:** the Phase 2 features were chosen before any Phase 2 scores were seen.

## Results

Snapshot from a run on 655 decided wars with complete player data, tested on 545. The dashboard shows the current numbers.

| Model | Accuracy | Log loss |
|---|---|---|
| Constant (predicts the training win rate) | 0.510 | 0.694 |
| Phase 1: Town Hall sum | 0.494 | 0.698 |
| Phase 2: player strength | 0.646 | 0.644 |
| Phase 1 + Phase 2 | 0.637 | 0.648 |

Phase 2 improves log loss over Phase 1 by **0.055 ± 0.016** (one standard error). Accuracy has a standard error of about ±0.02. The estimated improvement fluctuated early as data grew (+0.104 at 76 wars, +0.068 at 128, +0.035 at 277) and has been stable near +0.055 since 574 wars. Standard errors assume independent wars, but the same clans appear in many wars, so they are somewhat optimistic.

## Limitations

- **Live data only.** The dataset grows only as the collector runs, and a war that ends between two polls can miss its final result.
- **Sampling bias.** Only clans with public war logs that war constantly are included, so the findings may not generalize to all clans.
- **Player data covers fewer wars.** It is captured only for wars seen during preparation, so Phase 2 uses a subset of all decided wars.
- **Non-independent wars.** The same clans and players recur, which makes the reported uncertainty optimistic.
- **Modest effect.** Player strength helps, but most of the outcome is not explained by lineups alone.
- **Draws are excluded.** The models predict the winner of a war that has one; they do not predict whether a war will be drawn.

## Project structure

```
.
├── .github/workflows/collect.yml   # scheduled collection and dashboard refresh
├── dashboard_data/                 # small summary files read by the dashboard
├── data/
│   └── clans.txt                   # tracked clan tags (database is not in git)
├── notebooks/
│   └── 01_exploration.ipynb        # exploration and plots
├── src/
│   ├── build_clan_list.py          # builds data/clans.txt
│   ├── collector.py                # polls the API; stores wars and player data
│   ├── pull_data.py                # downloads the latest database from the data branch
│   ├── features.py                 # war snapshots -> Town Hall features and label
│   ├── features_players.py         # player data -> player-strength features
│   ├── compare_phases.py           # Phase 1 vs Phase 2 cross-validated comparison
│   ├── train.py                    # extra baselines (logistic regression, XGBoost)
│   ├── diagnose_phase2.py          # per-fold results, sign test, calibration
│   ├── check_players.py            # counts wars with complete player data
│   ├── export_dashboard_data.py    # database -> dashboard_data/
│   ├── dashboard.py                # Streamlit dashboard
│   ├── inspect_war.py              # prints one stored war
│   ├── inspect_player.py           # prints one player API response
│   └── test_key.py                 # checks API key and IP setup
├── .env.example
├── requirements.txt
└── README.md
```

## Setup

**Requirements:** Python 3.10+ and a free API key from [developer.clashofclans.com](https://developer.clashofclans.com).

The API ties each key to one IP address. This project uses the [RoyaleAPI proxy](https://docs.royaleapi.com) so the key works from any network: create your key with the proxy's IP address (check their docs for the current one).

```bash
git clone https://github.com/Vraj-patel-17/COC-War-Predictor.git
cd COC-War-Predictor
python -m venv .venv
# Windows: .venv\Scripts\activate    Mac/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

Create a `.env` file (see `.env.example`):

```
COC_API_KEY=your_key_here
COC_BASE_URL=https://cocproxy.royaleapi.dev/v1
```

Check that the key works:

```bash
python src/test_key.py
```

The collected database is not included in the repository, so running the analysis yourself means collecting your own data for a few days first.

## Usage

```bash
# 1. Build the list of clans to track (once)
python src/build_clan_list.py

# 2. Collect wars and player data (loops hourly; or use the cloud workflow)
python src/collector.py

# 3. Build features and compare models
python src/features.py
python src/features_players.py
python src/compare_phases.py

# 4. Build dashboard data and run the dashboard
python src/export_dashboard_data.py
streamlit run src/dashboard.py
```

### Cloud collection

Add `COC_API_KEY` and `COC_BASE_URL` as repository secrets and enable the workflow in `.github/workflows/collect.yml`. It collects data, rebuilds the dashboard files, and saves the compressed database to a `data` branch. To download the latest database locally:

```bash
python src/pull_data.py
```

## Future work

- Predict the star margin instead of win/loss, which carries more information per war.
- Predict draws, which may be quite predictable from clan strength and experience.
- Model individual attacks (attacker strength vs defender and map position) to get many more rows than wars.
- Grow the dataset and re-check the Phase 2 effect on newer wars.

## Disclaimer

This is an unofficial fan project and is not affiliated with or endorsed by Supercell. Clash of Clans is a trademark of Supercell.