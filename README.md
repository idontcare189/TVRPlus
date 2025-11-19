TVR+ (Touch Value Rating Plus)

A public, reproducible offensive engine metric built entirely from box score data and team pace.

TVR+ measures how much value a player creates per touch, not per shot and not per minute. The idea is simple. Every offensive possession starts with someone doing something. Some players bend defenses, create shots, pass guys open, or simply force the defense to react. Others finish plays. TVR+ tries to separate real offensive engines from efficient passengers using nothing more than what is publicly available.

It starts with a box-only version of touches.
P_self is defined as FGA + 0.44 FTA + 0.7 TOV.
Touches are P_self + AST.
Using True Weighted Pace keeps league-relative baselines from getting distorted by split team seasons. Everything is expressed as rates per team possession so high and low pace environments are comparable.

TVR_core mixes scoring efficiency and passing value in a simple ratio.
EFF is points divided by P_self.
PASS is an assist quality term that scales with actual responsibility, so pure connectors do not get artificially boosted.
The final TVR score only grants volume value if a player clears a basic efficiency bar, which prevents empty high-usage years from overpowering the leaderboard.

When run across NBA history back to 1978, the results line up with what offensive load actually looks like. Curry 2016 lands at 162.2. Jokic 2023 sits at 158.3. CP3 2009 comes in at 157.7. These seasons felt like fully optimized engines in real time and they show up that way here. And the opposite is true as well. Boogie 2016 is a good example. Twenty seven a night, but only 95.3 in TVR+ once you look at value per touch instead of value per shot.

To check whether the metric was capturing real offensive signal and not just aesthetic choices, I validated it against RAPTOR-offense. For player seasons over one thousand minutes, TVR+ reaches a Pearson r of 0.727859. Even the engine-only subset sits at 0.702844. These are strong numbers for a box-only model and they match the idea that TVR+ is measuring the same underlying thing that impact metrics reward, just without tracking data or on/off inputs.

Every season since 1978 is included, along with peak seasons, oWAA, oJAWS, and all raw CSVs. Everything is transparent and reproducible.

If you want to explore the full dataset, generate visualizations, compare eras, or run further correlations with other offensive metrics like EPM, LEBRON, DRIP, or RAPM, you can pull everything directly from the repo.
