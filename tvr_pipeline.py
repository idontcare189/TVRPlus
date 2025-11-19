"""
TVR+ (Touch Value Rating Plus) – Final Pipeline
===============================================
Offensive engine value per touch.

Key Architecture:
  • Data Handling: Manually collapses split-team rows (e.g., MIA/PHX) into
    a single player-season. This calculates a precise "True Weighted Pace" 
    based on the exact minutes played in each team environment, ensuring 
    league denominators remain mathematically stable.
  • Disambiguation: Handles known name collisions (Johnny Davis, etc.).
  • TOV Penalty: 0.7 (reflects "black box" valuation of creation friction).

Outputs:
  • Per-season CSVs (All / 1k / 2k)
  • All-time Top 250 TVR+
  • oJAWS Career Valuation (Peak + Longevity)
"""

import os
import logging
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import pandas as pd

# ======================================================================
# CONFIGURATION
# ======================================================================

logging.basicConfig(level=logging.INFO, format="%(asctime)s [TVR+] %(message)s")
pd.set_option("mode.chained_assignment", None)

DATA_DIR = os.getenv("TVR_DATA_DIR", ".")
OUTPUT_DIR = os.getenv("TVR_OUTPUT_DIR", "tvr_outputs_final")
os.makedirs(OUTPUT_DIR, exist_ok=True)

PLAYER_TOTALS_FILE = "Player Totals.csv"
TEAM_SUMMARIES_FILE = "Team Summaries.csv"

MIN_SEASON = 1978
MIN_MINUTES_1K = 1000
MIN_MINUTES_2K = 2000
TOP_N_ALLTIME = 250

# Formula Weights
AST_W = 1.5
W_SCORING = 0.75
W_PASSING = 0.25
TOV_W = 0.7         # 0.7 reflects "black box" view of turnover cost vs load
Q_PASS = 0.25

# Volume Curve
B = 0.6
VOL_CAP = 1.30
EFF_GATE = 1.05

COLS_EXPORT = [
    "season", "player", "team", "g", "mp",
    "pts", "ast", "tov", "fga", "fta",
    "EFF", "PASS", "TVR_core",
    "TPM", "TPM_rel", "Volume_Factor",
    "TVR_engine", "TVR+", "oWAA",
]

MAX_WORKERS = 8

# ======================================================================
# ROUNDING HELPER
# ======================================================================

def round_columns(df):
    """Consistent rounding for cleaner CSV output."""
    df = df.copy()
    r3 = ["EFF", "PASS", "TVR_core", "TPM", "TPM_rel", "Volume_Factor",
          "TVR_engine", "oWAA", "career_oWAA", "oWAA6", "oJAWS"]
    for col in r3:
        if col in df.columns:
            df[col] = df[col].round(3)
    if "TVR+" in df.columns:
        df["TVR+"] = df["TVR+"].round(1)
    return df

# ======================================================================
# DATA LOADING
# ======================================================================

def load_players():
    """Load and validate player totals."""
    path = os.path.join(DATA_DIR, PLAYER_TOTALS_FILE)
    logging.info(f"Loading players: {path}")
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]

    if "lg" in df.columns:
        df = df[df["lg"].astype(str).str.upper() == "NBA"]

    for col in ["season", "g", "mp", "pts", "ast", "fga", "tov", "fta"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["season", "mp"])
    df["season"] = df["season"].astype(int)
    df = df[df["mp"] > 0]

    seasons = sorted([s for s in df["season"].unique() if s >= MIN_SEASON])
    return df, seasons

def load_teams():
    """Load team summaries for Pace adjustments."""
    path = os.path.join(DATA_DIR, TEAM_SUMMARIES_FILE)
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]

    if "season" not in df.columns:
        df["season"] = df["year"]

    df = df.dropna(subset=["season", "pace"])
    df["season"] = df["season"].astype(int)
    df["abbreviation"] = df["abbreviation"].astype(str).str.upper()
    df["team_pace"] = pd.to_numeric(df["pace"], errors="coerce")

    # Group in case of duplicates, taking mean pace
    df = df.groupby(["season", "abbreviation"], as_index=False)["team_pace"].mean()
    df.rename(columns={"abbreviation": "team_abbr"}, inplace=True)
    return df

# ======================================================================
# CORE COMPUTATION
# ======================================================================

def compute_season_tvr(season, players_df, teams_df):
    """
    Computes TVR+.
    Collapses splits into one row per player using True Weighted Pace.
    """
    # 1. Slice Season
    p = players_df[players_df["season"] == season].copy()
    t = teams_df[teams_df["season"] == season].copy()

    if p.empty or t.empty:
        return pd.DataFrame()

    # 2. Remove pre-calculated totals
    # We exclude rows that are merely sums of other rows to prevent double-counting
    p = p[~p["team"].isin(["TOT", "2TM", "3TM", "4TM", "5TM"])]
    if p.empty:
        return pd.DataFrame()

    # 3. Merge Pace
    p["team"] = p["team"].astype(str).str.upper()
    p = p.merge(t[["team_abbr", "team_pace"]],
                left_on="team", right_on="team_abbr", how="left")

    # Fallback for missing team pace
    avg_pace = t["team_pace"].mean()
    p["team_pace"].fillna(avg_pace, inplace=True)

    # 4. Calculate Possessions Contribution (before collapsing)
    # We need this to determine the weighted average pace across different teams
    p["poss_contribution"] = p["team_pace"] * (p["mp"] / 48.0)

    # 5. Aggregate splits into single player-season
    agg_dict = {
        "g": "sum",
        "mp": "sum",
        "pts": "sum",
        "ast": "sum",
        "tov": "sum",
        "fga": "sum",
        "fta": "sum",
        "poss_contribution": "sum",
        # Take the first team listed, or mark as MULTI if they played for >1
        "team": lambda x: "MULTI" if x.nunique() > 1 else x.iloc[0]
    }

    p_grouped = p.groupby("player", as_index=False).agg(agg_dict)

    # 6. Calculate True Weighted Pace
    # Formula: (Total Possessions / Total Minutes) * 48
    p_grouped["team_pace"] = (p_grouped["poss_contribution"] / p_grouped["mp"]) * 48.0
    p = p_grouped.drop(columns=["poss_contribution"])
    p["season"] = season

    # ==========================================
    # METRIC CALCULATION
    # ==========================================

    # Denominators
    P_self = p["fga"] + 0.44 * p["fta"] + TOV_W * p["tov"]
    Touches = P_self + p["ast"]

    valid = (P_self > 0) & (Touches > 0) & (p["mp"] > 0)
    p = p[valid].copy()

    P_self = P_self[valid]
    Touches = Touches[valid]

    # Possessions (re-calculated with Weighted Pace)
    team_poss = p["team_pace"] * (p["mp"] / 48.0)

    p["USG_T"] = P_self / team_poss
    p["TPM"] = Touches / team_poss

    # League Baselines
    # Since we removed duplicates via aggregation, these sums are mathematically correct
    total_minutes = p["mp"].sum()
    league_TPM = (p["TPM"] * p["mp"]).sum() / total_minutes
    league_USG_T = (p["USG_T"] * p["mp"]).sum() / total_minutes

    p["TPM_rel"] = p["TPM"] / max(league_TPM, 1e-9)
    p["USG_rel"] = p["USG_T"] / max(league_USG_T, 1e-9)

    # Efficiency
    p["EFF"] = p["pts"] / P_self

    # Passing
    self_share = P_self / Touches
    AST_W_eff = AST_W * (0.7 + 0.7 * self_share) # Scoring threats get assist bonus

    p["AST_rate"] = p["ast"] / Touches
    league_AST_rate = (p["AST_rate"] * p["mp"]).sum() / total_minutes
    p["AST_rate_rel"] = p["AST_rate"] / max(league_AST_rate, 1e-9)

    AST_quality = 1.0 + Q_PASS * (p["AST_rate_rel"] - 1.0)
    PASS_raw = AST_W_eff * AST_quality * p["ast"] / Touches

    # Usage-based Passing Damping
    # Downweights passing impact for very low-usage players
    USG_clamped = np.clip(p["USG_rel"], 0.6, 2.0)
    pass_scale = 0.6 + 0.8 * (USG_clamped - 0.6) / (2.0 - 0.6)
    p["PASS"] = PASS_raw * pass_scale

    # Core Value
    p["TVR_core"] = W_SCORING * p["EFF"] + W_PASSING * p["PASS"]

    # Engine Volume Adjustment
    engine_index = 0.5 * p["TPM_rel"] + 0.5 * p["USG_rel"]
    engine_index = np.clip(engine_index, 0.6, 2.0)

    vol_raw = 1.0 + B * np.log(engine_index)
    engine_tilt = 0.9 + 0.3 * (USG_clamped - 0.6) / (2.0 - 0.6)
    vol_factor = np.clip(vol_raw * engine_tilt, 1.0, VOL_CAP)
    p["Volume_Factor"] = vol_factor

    # Efficiency Gate
    # Only apply volume bonus if core efficiency is above the gate threshold
    league_TVR_core = (p["TVR_core"] * p["mp"]).sum() / total_minutes
    p["TVR_engine"] = p["TVR_core"].copy()

    elite = p["TVR_core"] >= (EFF_GATE * league_TVR_core)
    p.loc[elite, "TVR_engine"] = p.loc[elite, "TVR_core"] * p.loc[elite, "Volume_Factor"]

    # Final TVR+
    league_TVR_engine = (p["TVR_engine"] * p["mp"]).sum() / total_minutes
    p["TVR+"] = 100.0 * p["TVR_engine"] / max(league_TVR_engine, 1e-9)

    # oWAA
    p["oWAA"] = ((p["TVR+"] - 100.0) / 100.0) * (p["mp"] / 48.0)

    return p

# ======================================================================
# EXPORT
# ======================================================================

def export_season(season, df):
    if df is None or df.empty:
        return None

    df = round_columns(df)
    for c in COLS_EXPORT:
        if c not in df.columns:
            df[c] = np.nan

    prefix = f"{OUTPUT_DIR}/TVRplus_{season}"

    # All
    df[COLS_EXPORT].sort_values("TVR_engine", ascending=False)        .to_csv(f"{prefix}_all.csv", index=False)

    # 1k
    df[df["mp"] >= MIN_MINUTES_1K][COLS_EXPORT]        .sort_values("TVR_engine", ascending=False)        .to_csv(f"{prefix}_1kmin.csv", index=False)

    # 2k
    slice_2k = df[df["mp"] >= MIN_MINUTES_2K][COLS_EXPORT]        .sort_values("TVR+", ascending=False)
    slice_2k.to_csv(f"{prefix}_2kmin.csv", index=False)

    return slice_2k

def export_alltime(slices):
    if not slices:
        return
    alltime = pd.concat(slices, ignore_index=True)
    alltime = round_columns(alltime)

    top = alltime.nlargest(TOP_N_ALLTIME, "TVR+")[COLS_EXPORT]
    top.to_csv(f"{OUTPUT_DIR}/TVRplus_AllTime_Top{TOP_N_ALLTIME}.csv", index=False)

# ======================================================================
# CAREER VALUE
# ======================================================================

def export_career_offense(all_seasons):
    if all_seasons.empty:
        return

    df = all_seasons.copy()

    # Disambiguation
    df.loc[(df["player"]=="Johnny Davis") & (df["season"]<=1990), "player"] = "Johnny Davis (1978–1986)"
    df.loc[(df["player"]=="Johnny Davis") & (df["season"]>=2020), "player"] = "Johnny Davis (2020s)"

    df.loc[(df["player"]=="Gerald Henderson") & (df["season"]<=1992), "player"] = "Gerald Henderson Sr."
    df.loc[(df["player"]=="Gerald Henderson") & (df["season"]>=2009), "player"] = "Gerald Henderson Jr."

    df.loc[(df["player"]=="Bobby Jones") & (df["season"]<=1986), "player"] = "Bobby Jones (HOF)"
    df.loc[(df["player"]=="Bobby Jones") & (df["season"]>=2006), "player"] = "Bobby Jones (2000s)"

    if "oWAA" not in df.columns:
        df["oWAA"] = ((df["TVR+"] - 100.0) / 100.0) * (df["mp"] / 48.0)

    # Career calculation filter (>= 300 min seasons to reduce garbage time noise)
    df_career = df[df["mp"] >= 300].copy()

    # Top 250 Seasons
    s250 = df_career.nlargest(250, "oWAA")
    round_columns(s250)[["season","player","team","mp","TVR+","oWAA"]]        .to_csv(f"{OUTPUT_DIR}/top250_oWAA_seasons.csv", index=False)

    # Career Sums
    career = df_career.groupby("player", as_index=False)["oWAA"].sum()
    career.rename(columns={"oWAA": "career_oWAA"}, inplace=True)

    # Peak 6
    df_sorted = df_career.sort_values(["player", "oWAA"], ascending=[True, False])
    peak6 = df_sorted.groupby("player").head(6)                     .groupby("player", as_index=False)["oWAA"].sum()
    peak6.rename(columns={"oWAA": "oWAA6"}, inplace=True)

    # oJAWS
    ojaws = career.merge(peak6, on="player", how="inner")
    ojaws["oJAWS"] = 0.5 * (ojaws["career_oWAA"] + ojaws["oWAA6"])

    ojaws = round_columns(ojaws)
    ojaws.to_csv(f"{OUTPUT_DIR}/oJAWS_master.csv", index=False)

    top100 = ojaws.nlargest(100, "oJAWS")
    top100.to_csv(f"{OUTPUT_DIR}/top100_oJAWS.csv", index=False)

# ======================================================================
# MAIN PIPELINE
# ======================================================================

def main():
    players, seasons = load_players()
    teams = load_teams()

    def process(season):
        df = compute_season_tvr(season, players, teams)
        s2k = export_season(season, df)
        return df, s2k

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as pool:
        results = list(pool.map(process, seasons))

    all_dfs = [r[0] for r in results if r[0] is not None and not r[0].empty]
    all_s2k = [r[1] for r in results if r[1] is not None and not r[1].empty]

    if all_s2k:
        export_alltime(all_s2k)

    if all_dfs:
        full = pd.concat(all_dfs, ignore_index=True)
        full = round_columns(full)
        full.to_csv(f"{OUTPUT_DIR}/tvr_all_seasons_raw.csv", index=False)
        export_career_offense(full)

    logging.info("✓ TVR+ Pipeline Complete.")

if __name__ == "__main__":
    main()
