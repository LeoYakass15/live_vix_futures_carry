# Rules of the live book v2: news filter with the EPU index (written on 30 November 2026)

v2 is a separate paper book of 1,000,000 USD. It runs next to v1 and never replaces it.
The v1 rules ([RULES.md](RULES.md)) apply, with one extra condition. If I change one rule,
the book becomes v4 and starts a new track record.

1. **Text index**: the daily Economic Policy Uncertainty index of Baker, Bloom and Davis (FRED: `USEPUINDXD`), downloaded by `live.py` every weekend.
2. **Smoothing**: average of the last 30 daily values.
3. **Publication delay**: for the Friday decision I use the 30-day average known on Wednesday (2 days before), as in the backtest.
4. **Filter**: short only if the curve is in contango (v1 signal) **and** the 30-day EPU is at or below **157**, its 80th percentile over 2006-2015. Above 157, the book is in cash.
5. **Choice made in advance**: 80th percentile and 30 days were chosen before running the backtest. The 6 versions tried are in `results/v2_trials_log.csv`.
6. **Everything else is v1**: same contract, same size (10% / volatility of the future), same Monday trade, same costs.
7. **First decision**: Friday 4 December 2026, traded on Monday 7 December 2026.
8. **What I expect**: the backtest says v2 does worse than v1 (section 8 of the README). I run it live anyway, because I declared it before seeing the result.
