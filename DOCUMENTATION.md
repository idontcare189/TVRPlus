# TVR+ Technical Documentation

## 1. Data Inputs

TVR+ is computed from two CSV inputs:

### 1.1 Player Totals (`Player Totals.csv`)

Required columns (case-insensitive after loading):

- `player`: player name
- `season`: numeric season (e.g. 2022)
- `team`: team abbreviation (PHX, DEN, TOT, etc.)
- `g`, `mp`: games, minutes
- `pts`, `ast`, `tov`: points, assists, turnovers
- `fga`, `fta`: field-goal and free-throw attempts
- `lg` (optional): league (used to filter non-NBA rows)

TVR+ **removes** pre-aggregated rows like `TOT`, `2TM`, `3TM`, etc. and reconstructs
full seasons from team-level splits.

### 1.2 Team Summaries (`Team Summaries.csv`)

Required columns:

- `season`: numeric season
- `abbreviation`: team abbreviation
- `pace`: possessions per 48 minutes

Pace is used to set each player's possession environment.

---

## 2. Core Constructions

### 2.1 Self-Possessions

Self-possessions (P_self) approximate how many possessions a player directly uses:

\[
  P_{self} = FGA + 0.44 \cdot FTA + TOV_W \cdot TOV
\]

with:

- \(TOV_W = 0.7\)

This treats turnovers as less than a full lost possession, reflecting the fact
that high-usage creators naturally accumulate more turnovers.

### 2.2 Touches

Touches are approximated as:

\[
  Touches = P_{self} + AST
\]

This is a standard simplification: every assist implies at least one meaningful
offensive touch that did not end in a self-possession.

### 2.3 Team Possessions and Pace

For each player/team stint, we compute a **possessions contribution**:

\[
  poss\_contribution = team\_pace \times (MP / 48)
\]

For players traded midseason, we group all stints and compute **True Weighted Pace**:

\[
  team\_pace\_{weighted} = \frac{\sum poss\_contribution}{\sum MP} \times 48
\]

That yields a single player-season row with:

- Total minutes and box stats
- A pace value consistent with the exact mix of environments

Team possessions for that player are then:

\[
  team\_poss = team\_pace\_{weighted} \times (MP / 48)
\]

---

## 3. Usage and Touch Rate

### 3.1 Usage per Team Possession (USG_T)

\[
  USG_T = \frac{P_{self}}{team\_poss}
\]

This is analogous to usage rate but uses the possession model above.

### 3.2 Touches per Team Possession (TPM)

\[
  TPM = \frac{Touches}{team\_poss}
\]

### 3.3 Relative Metrics

For each season, we compute minutes-weighted league averages:

- \(league\_TPM\)
- \(league\_USG_T\)

Then:

\[
  TPM_{rel} = \frac{TPM}{league\_{TPM}}, \quad
  USG_{rel} = \frac{USG_T}{league\_{USG_T}}
\]

These are the core "engine" descriptors: how involved a player is compared to league norms.

---

## 4. Efficiency and Passing

### 4.1 Scoring Efficiency (EFF)

\[
  EFF = \frac{PTS}{P_{self}}
\]

This is points per self-possession.

### 4.2 Passing Construction

First we define:

- Self-share:

  \[
    self\_share = \frac{P_{self}}{Touches}
  \]

- Assist rate:

  \[
    AST\_rate = \frac{AST}{Touches}
  \]

We compute league-average \(AST\_rate\) and a relative version:

\[
  AST\_rate_{rel} = \frac{AST\_rate}{league\_{AST\_rate}}
\]

Then:

- Baseline assist value per assist:

  \[
    AST\_W\_{eff} = AST_W \cdot (0.7 + 0.7 \cdot self\_share)
  \]

  where `AST_W = 1.5`.

- Assist quality multiplier:

  \[
    AST\_quality = 1 + Q\_PASS \cdot (AST\_rate_{rel} - 1)
  \]

  where `Q_PASS = 0.25`.

Raw passing value:

\[
  PASS_{raw} = AST\_W\_{eff} \cdot AST\_quality \cdot \frac{AST}{Touches}
\]

### 4.3 Usage-Based Passing Damping

To prevent low-usage "connectors" from looking like engines via pure passing:

- Clamp relative usage:

  \[
    USG_{clamped} = clip(USG_{rel}, 0.6, 2.0)
  \]

- Compute scaling:

  \[
    pass\_scale = 0.6 + 0.8 \cdot \frac{USG_{clamped} - 0.6}{2.0 - 0.6}
  \]

Final passing value:

\[
  PASS = PASS_{raw} \cdot pass\_scale
\]

---

## 5. Core TVR Value

TVR_core is defined as a blend of scoring efficiency and passing value:

\[
  TVR_{core} = W\_{SCORING} \cdot EFF + W\_{PASSING} \cdot PASS
\]

with:

- `W_SCORING = 0.75`
- `W_PASSING = 0.25`

This leans toward efficiency while still rewarding impact passing.

---

## 6. Volume and Engine Adjustment

### 6.1 Engine Index

We define an engine index combining touches and usage:

\[
  engine\_index = 0.5 \cdot TPM_{rel} + 0.5 \cdot USG_{rel}
\]

Clamped to \([0.6, 2.0]\).

### 6.2 Volume Factor

Raw volume factor:

\[
  vol\_{raw} = 1 + B \cdot \ln(engine\_index)
\]

where `B = 0.6`.

Engine tilt:

\[
  engine\_tilt = 0.9 + 0.3 \cdot \frac{USG_{clamped} - 0.6}{2.0 - 0.6}
\]

Combined and capped:

\[
  Volume\_Factor = clip(vol\_{raw} \cdot engine\_tilt, 1.0, VOL\_CAP)
\]

with `VOL_CAP = 1.30`.

### 6.3 Efficiency Gate

We compute the league-average core value:

\[
  league\_{TVR\_core} = \frac{\sum (TVR_{core} \cdot MP)}{\sum MP}
\]

A player only receives the volume bonus if:

\[
  TVR_{core} \ge EFF\_GATE \cdot league\_{TVR\_core}
\]

with `EFF_GATE = 1.05`.

Then:

- If the player is **elite** (passes the gate):

  \[
    TVR_{engine} = TVR_{core} \cdot Volume\_Factor
  \]

- Otherwise:

  \[
    TVR_{engine} = TVR_{core}
  \]

---

## 7. TVR+ Scaling

Finally, TVR+ is scaled relative to the league environment:

- Compute league-average engine value:

  \[
    league\_{TVR\_engine} = \frac{\sum (TVR_{engine} \cdot MP)}{\sum MP}
  \]

- Define:

  \[
    TVR^+ = 100 \cdot \frac{TVR_{engine}}{league\_{TVR\_engine}}
  \]

So:

- `TVR+ = 100` → league-average offensive engine
- `TVR+ = 115` → about 15% better offensive engine performance than league average
- `TVR+ = 85`  → about 15% worse

---

## 8. oWAA: Offensive Wins Above Average

For each season, we compute a simple offensive Wins Above Average:

\[
  oWAA = \frac{TVR^+ - 100}{100} \cdot \frac{MP}{48}
\]

This approximates how many wins of offensive value a player provided above a
league-average offensive engine, scaled by playing time.

---

## 9. oJAWS: Career + Peak Blend

For career value, we:

1. Filter seasons to `MP >= 300` for career accumulation.
2. Sum oWAA across all such seasons:

   \[
     career\_oWAA = \sum oWAA
   \]

3. Take the best 6 seasons by oWAA:

   \[
     oWAA6 = \sum_{top\ 6} oWAA
   \]

4. Define offensive JAWS:

   \[
     oJAWS = 0.5 \cdot (career\_oWAA + oWAA6)
   \]

This mirrors baseball's JAWS idea for Hall-of-Fame style discussions but is
explicitly **offense-only**.

---

## 10. Outputs

The pipeline writes:

- Per-season files:
  - `TVRplus_<season>_all.csv`
  - `TVRplus_<season>_1kmin.csv`
  - `TVRplus_<season>_2kmin.csv`
- All-time:
  - `TVRplus_AllTime_Top250.csv`  (by TVR+)
- Raw:
  - `tvr_all_seasons_raw.csv`
- Career:
  - `top250_oWAA_seasons.csv`
  - `oJAWS_master.csv`
  - `top100_oJAWS.csv`

All numeric fields are rounded for readability using `round_columns()`.

---

## 11. License

This project is released under the MIT License.
