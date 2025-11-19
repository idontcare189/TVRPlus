# TVR+ (Touch Value Rating Plus)

TVR+ is a box-score based offensive engine metric built to answer a really simple question:

> Who should actually have the ball?

I got tired of the only useful public-ish offensive metrics being either:
- Black-box impact models with proprietary inputs (RAPTOR, LEBRON, etc.), or
- Old standbys like PER / OBPM that still reward volume even when the efficiency isn't there.

TVR+ is meant to sit in between:
- Uses **only public box-score data** and team pace.
- Tries to behave more like **modern impact models** than like PER/BPM.
- Explicitly focuses on **offensive engines**, not low-usage role guys.

It does that by:
- Estimating how often a player **creates a possession for himself** (shots, free throws, creation-weighted turnovers).
- Estimating how often he **touches** the ball.
- Evaluating **how much value he generates per self-possession and per touch**.
- Scaling that by how much he actually drives the offense relative to his team and league.

TVR+ is normalized so that:
- **100 = league-average offensive engine** in that season.
- Values above/below 100 are **percentage differences** from that average.

This repository includes:
- A full pipeline to compute TVR+ (and career metrics) from Basketball-Reference style data.
- Clear documentation of the math and data handling.
- Predefined outputs for per-season and all-time lists.
