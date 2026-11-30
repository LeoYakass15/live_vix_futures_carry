# Short VIX Futures: 20-Year Backtest, AI News Filter and Live Track Record

I test one of the most crowded trades in hedge funds: **selling VIX futures to collect the
volatility risk premium**. Most of the time the VIX futures curve slopes up, and a short
position earns money every week as the future slides down to the spot VIX. Once in a while
the VIX doubles in a day and the trade loses years of gains.

Four questions drive the project:
1. **Is the Sharpe real, or a mirage of rare crashes?** I answer with the t-stat, the skewness and the Deflated Sharpe Ratio, and I log every version I try.
2. **Does a curve filter protect against crashes?** I compare the rule with a book that is always short, crisis by crisis.
3. **Can AI read the news before a crash?** I test a classic NLP index (EPU) over 20 years, and I let a large language model (Claude) read the headlines of every week, live.
4. **Does it survive in real time?** From 30 November 2026, I run 1 million USD paper books and publish them every weekend, before the market opens ([LIVE.md](LIVE.md)).

| After costs, weekly trading | 2006-2015 (in-sample) | 2016-2026 (out-of-sample) | 2006-2026 |
|---|---|---|---|
| Return per year | 5.4% | -0.1% | 2.5% |
| Volatility | 14.7% | 22.5% | 19.2% |
| **Sharpe** | **0.37** | **-0.01** | **0.13** |
| t-stat | 1.2 | 0.0 | 0.6 |
| Max drawdown | -35% | -62% | -67% |
| Skew | -1.4 | -8.4 | -7.4 |

## 1. The strategy

Every Friday, at the CBOE settlement:
- **Signal**: if the 2nd VIX future is above the 1st (UX2 > UX1, contango), I am short the front future next week. If not, I stay in cash.
- **Contract**: the 1st future, or the 2nd if the 1st expires before the next Friday.
- **Size**: notional = 10% / volatility of that future over the last 20 days, capped at 100% of capital.
- **Timing**: the trade is done at **Monday's settlement**. This is what I can do live: I get the Friday prices at the weekend, commit the position on Sunday, and trade on Monday. No look-ahead.
- **Costs**: one tick (0.05 point, 50 USD) per contract traded; a roll counts as two trades.

**Why should it work?** The VIX measures the volatility the market expects on the S&P 500
over the next 30 days. Investors pay to be protected against a crash, so the futures usually
trade **above** the spot VIX: the curve is in **contango** on 82% of Fridays since 2006. As
a future gets closer to expiry, it converges to the spot, and the short earns this slide.
The seller is an insurer: many small premiums, and a big claim in a crisis. When the market
panics, the curve inverts (**backwardation**): the fear is now, so the near future jumps
above the next one. That is the moment to step aside.

![Term structure](results/3_term_structure.png)

## 2. Data

- **Backtest and live**: [CBOE](https://www.cboe.com/us/futures/market_statistics/historical_data/), the daily settlement of every VIX future since 2004 (276 contracts). Free and public. I rebuild the 1st and 2nd futures (UX1, UX2) myself.
- **Other series**: VIX index (FRED), S&P 500 (Yahoo and FRED).
- **Text data**: the daily Economic Policy Uncertainty index (FRED, since 1985) and the news headlines of the GDELT project (free, every 15 minutes), read by Claude through the Anthropic API.
- **Checks with Bloomberg**: my UX1 and UX2 match the Bloomberg generic futures to the cent in February 2018, March 2020 and August 2024 (for example UX1 = 27.175 and UX2 = 20.425 on 9 February 2018). My long front future also has a 0.91 monthly correlation with the S&P 500 VIX Short-Term Futures index (SPVXSTR), the index behind the VIX ETPs.
- **Two fixes**: before March 2007 the CBOE quoted the futures at 10 times the VIX, so I divide by 10; in early 2013 some CBOE files show a settlement of 0, so I use the close.
- Raw prices are not published (licence).

## 3. Backtest

![Equity curve](results/1_equity_curve.png)

- **2006-2017**: the trade works. The filter keeps the book out of most of 2008 and 2011. On 26 January 2018 the track record shows a Sharpe of 0.41 and a worst week of -23%.
- **5 February 2018 ("Volmageddon")**: the VIX doubles in one day and the XIV, a 1.9 billion USD short VIX ETP, is liquidated. My book loses **51% in one week**.
- **2018-2026**: the trade earns again, but never recovers the loss.

![Crashes](results/5_crashes.png)

The filter does its job **when the crisis is slow**: in 2008, 2011 and 2020 the curve inverts
while the VIX is still rising, and the book is in cash for most of the damage (-6% vs -21%
for a book that is always short in 2008). It is useless **when the shock comes from a calm
market**. In February 2018 the curve inverts on Friday 2 February (15.63 > 14.98), so the
signal is right, but I only trade at Monday's close: UX1 is at 33.2, and the short opened
at 13.5 has lost 146%.

## 4. Is the Sharpe real?

![Weekly returns](results/4_weekly_returns.png)

A normal law would never produce a -51% week with 19% annual volatility. The weekly returns
have a **skew of -7.4** and a **kurtosis of 133** (3 for a normal law): the profile of
selling insurance.

| Measure | Question | Formula | My result |
|---|---|---|---|
| Sharpe | How much return per unit of risk? | mean / std × √52 | 0.37 (2006-2015) |
| t-stat | Could the true mean be zero? | Sharpe × √years | 1.2 |
| Deflated Sharpe | Same, knowing I tried 27 versions and the returns have fat tails | Bailey and Lopez de Prado (2014) | **0.63** |

**t-stat.** Above 2, a result is unlikely to be chance. Even in-sample the rule is at 1.2:
ten years of a Sharpe of 0.37 cannot be told apart from zero.

**Deflated Sharpe Ratio.** I try 27 versions on 2006-2015 only: contango threshold (0%, 2%,
5%) × how contango is measured (UX2 vs UX1, UX1 vs spot VIX, both) × volatility window (10,
20, 60 days). All of them are in [`results/trials_log.csv`](results/trials_log.csv). The best
of 27 useless strategies would show a Sharpe of **0.25** by luck. My rule shows 0.37, only
slightly better. The fat-tail correction is small here (0.88 to 0.87), because the formula
multiplies the skew by the Sharpe, and the Sharpe is already small. The result is a
probability of **0.63** that the true Sharpe is positive, far from the 0.95 target.
**The rule does not pass.**

![Trials](results/2_trials.png)

The rule I fixed in advance (orange) ranks 4th out of 27. The best trial (Sharpe 0.43) uses a
60-day volatility window. I do not switch to it: choosing the best trial after the fact is
exactly what the Deflated Sharpe punishes.

## 5. Is it a new alpha?

I regress the weekly P&L on the weekly return of the S&P 500:

| Regression | Alpha per year | t-stat | Beta S&P 500 | t-stat | R² |
|---|---|---|---|---|---|
| S&P 500 | **-2.0%** | -0.5 | **0.45** | 15.0 | 17% |

Short VIX is mostly a leveraged long position in stocks that loses more than stocks in a
crash. Once the equity exposure is removed, nothing is left. For a hedge fund, the premium
is real, but it pays for a risk that any equity investor already holds.

## 6. The cost of trading once a week

| 2006-2026 | Traded at Monday's settlement (live) | Traded at Friday's settlement |
|---|---|---|
| Sharpe | 0.13 | **0.34** |
| Max drawdown | -67% | -29% |
| February 2018 | -56% | -11% |

The same rule, traded at the Friday settlement, has more than twice the Sharpe. I cannot
trade on Friday live, because I only get the prices after the close, so this column only
measures what the weekend delay costs. A desk runs this trade daily, with stop-losses.

**The trap of volatility targeting.** The size is 10% divided by recent volatility. Before a
shock the market is calm, recent volatility is low, so the position is **at its biggest**:
39% of capital at the end of January 2018, 61% in August 2017. The book targets 10%
volatility and ends with 19%, because the risk of this trade is not in its recent volatility.

## 7. Can AI read the news before a crash?

The filter of section 3 reads prices. A trader also reads the news. I test two ways to turn
text into a signal, and I keep both honest.

### v2: a word count (classic NLP), backtested over 20 years

The **Economic Policy Uncertainty index** (Baker, Bloom and Davis, 2016) is the simplest form
of NLP: every day it counts the US newspaper articles that contain "economy", "uncertainty"
and a policy word (Fed, Congress, tariff...). Rule v2: short only if the curve is in contango
**and** the 30-day average of the EPU is below 157, its 80th percentile over 2006-2015. The
Friday signal uses the EPU known on Wednesday, because FRED publishes it 2 to 4 days late.

![News filter](results/7_news_filter.png)

| After costs | v1 (prices only) | v2 (prices + EPU) |
|---|---|---|
| Sharpe 2006-2015 (in-sample) | 0.37 | **0.01** |
| Sharpe 2016-2026 (out-of-sample) | -0.01 | **-0.12** |
| Max drawdown 2006-2026 | -67% | -70% |
| Weeks in the market (2006-2026) | 88% | 69% |
| Deflated Sharpe (33 trials) | 0.56 | **0.17** |

**The news filter makes things worse.** Two reasons:
- **It cuts the best weeks.** The 238 short weeks it removes earned a Sharpe of 1.3 in v1. When the press is worried, investors pay more for protection, so the premium is fatter. Selling insurance when people are scared is exactly how the seller gets paid.
- **It misses the crashes.** The Friday before Volmageddon, the EPU was at 118 (62nd percentile). Before the yen carry crash of August 2024, at 148 (77th). These shocks came from positioning (short-vol ETPs, the yen carry trade), not from politics, so the newspapers did not see them.

A third problem shows up after 2016: the EPU drifts upward (median 96 before 2016, 127
after), and it has been above 157 every Friday since November 2024. A fixed cut-off keeps v2
in cash for two years. The 6 versions I tried (cut-off 70th, 80th or 90th percentile,
30 or 90 days) are in [`results/v2_trials_log.csv`](results/v2_trials_log.csv): none passes.
I still run v2 live, because I declared it before seeing the result ([RULES_v2.md](RULES_v2.md)).

### v3: a large language model reads the headlines, live only

A word count does not understand a sentence. "Fed calms markets" and "Fed shocks markets"
both count as policy news. An LLM reads the meaning. Every Saturday,
[`llm_filter.py`](llm_filter.py) does five things:

1. **Collects the news**: up to 500 US financial headlines of the week from GDELT (100 per day, duplicates removed).
2. **Asks Claude** (`claude-opus-5-5`, Anthropic API) with a fixed prompt: *"You are a risk manager at a hedge fund that is short VIX futures. Estimate the risk that the VIX jumps sharply next week. Base your answer only on these headlines."*
3. **Forces a structured answer**: the API checks the reply against a schema (score from 0 to 100, the 3 key headlines, one sentence). No free text to parse, and every score is explained by the headlines it relies on.
4. **Asks 3 times, keeps the median**: an LLM does not always give the same answer to the same question. The median of 3 makes the signal stable.
5. **Archives everything**: the 3 scores, the headlines Claude cites and its reason are committed every week in [`results/llm/`](results/llm/), with a fingerprint of the prompt (`prompt_id`) that proves I never changed it.

Rule v3: short only if the curve is in contango **and** the median score is below 60
([RULES_v3.md](RULES_v3.md)). It costs less than 1 USD a week.

**Why there is no backtest for v3.** Claude was trained on texts written up to 2026. Shown
the headlines of late January 2018, it "knows" that the VIX doubled on 5 February. A high score
could come from its memory, not from its reading. This look-ahead bias cannot be removed, even
by hiding the dates and the names. A backtest of an LLM on news it has already read measures
what it remembers, not what it understands. The only fair test is forward: scores computed
in real time, on news the model has never seen, with the model, the prompt and the cut-off
frozen in advance. This is why v3 lives only in the live section.

**Other choices.** The model is fixed: if Anthropic retires it, the book stops and a v4 starts.
If Claude refuses to answer, or if the news source fails, v3 is in cash that week. I do not
switch to another model, because that would change the rule.

## 8. Live track record

Three books run side by side, each with 1,000,000 USD and frozen rules: v1 ([RULES.md](RULES.md)),
v2 ([RULES_v2.md](RULES_v2.md)) from 7 December 2026 and v3 ([RULES_v3.md](RULES_v3.md)) from
14 December 2026. Every weekend I download the CBOE settlements of Friday and the Claude
score, compute the P&L of the week and the positions for Monday, and commit them
**before Sunday midnight, Paris time**, when VIX futures reopen. The commit time stamp
proves the position was chosen before the market moved. At the end of each month, I add a
short letter to investors.

| Since launch (30 Nov 2026) | |
|---|---|
| Weeks | 0 |
| Cumulative P&L | - |
| NAV (start 1,000,000 USD) | - |
| Worst week | - |

**First position (Friday 27 November 2026)**: UX1 22.84 > UX2 22.79, the curve is in slight
backwardation (-0.2%), so the book is **in cash** for the week of 30 November.

![Live vs backtest](results/6_live_vs_backtest.png)

The shaded cone is what the backtest expects over the first year; the black line is the live
book, added every week. After a few weeks a t-stat means nothing: three months at a Sharpe
of 0.4 give t = 0.2. The real question is whether the live P&L stays inside the range the
backtest expects.

**Latest week and full history:** [LIVE.md](LIVE.md).

## How to run

```
pip install -r requirements.txt
python scripts/download_cboe.py   # every weekend (Google Colab): CBOE settlements -> data/cboe/
python llm_filter.py              # every weekend (Google Colab, needs ANTHROPIC_API_KEY): Claude score -> results/llm/
python backtest.py                # v1 backtest, statistics and charts in results/
python news_backtest.py           # v2 backtest (EPU news filter)
python live.py week               # every weekend: P&L of the week, for each book
python live.py positions          # every weekend: positions for Monday
```

References: Whaley (2013), *Trading Volatility: At What Cost?* Simon and Campasano (2014),
*The VIX Futures Basis: Evidence and Trading Strategies*. Bailey and Lopez de Prado (2014),
*The Deflated Sharpe Ratio*. Baker, Bloom and Davis (2016), *Measuring Economic Policy
Uncertainty*. Harvey, Liu and Zhu (2016), *...and the Cross-Section of Expected
Returns*. Moreira and Muir (2017), *Volatility-Managed Portfolios*.
