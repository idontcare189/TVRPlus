TVR+ (Touch Value Rating Plus)

A public, fully reproducible metric for offensive engine value derived from box score data and team pace.

TVR+ estimates how much value a player generates per touch, independent of tracking data, lineup-based impact models, or proprietary priors. It is designed to quantify on-ball offensive responsibility and efficiency in a way that is historically stable and computationally transparent.

Overview

TVR+ is built on two core components:

Self-possessions (P_self)

FGA \;+\; 0.44 FTA \;+\; 0.7 TOV

Touches (box-only)

P_{\text{self}} + AST

All player rates are normalized using True Weighted Pace so multi-team seasons do not distort league-relative baselines.

A passing value term and an efficiency component form the core engine score. Volume value applies only after clearing an efficiency threshold, preventing low-quality high-usage seasons from inflating results.

For full formulas and detailed methodology, see the documentation included in the repository.

Validation

TVR+ was validated against RAPTOR-offense, a widely used black-box offensive impact model.

For player seasons above 1000 minutes, TVR+ correlates with RAPTOR-offense at:

r = 0.727859

Engine-only subset:

r = 0.702844

These correlations indicate that TVR+ captures the same underlying offensive creation signal that tracking-enhanced, on/off-based models reward, while relying exclusively on box score inputs.

Repository Contents

TVR+ results for all seasons since 1978

League-relative values

oWAA (Offensive Wins Above Average)

oJAWS (career/peak composite)

Full season exports

Correlation summary

Documentation


All datasets are structured for easy merging with other public metrics (EPM, LEBRON, DRIP, RAPM, luck-adjusted on/off).
