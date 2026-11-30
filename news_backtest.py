"""
v2: can a news index protect the short VIX book?

The v1 rule (backtest.py) is short the front VIX future when the curve is in contango.
v2 adds a text filter: I stay in cash when the US press writes a lot about policy uncertainty.

The text index is the Economic Policy Uncertainty index of Baker, Bloom and Davis (2016),
daily version (FRED: USEPUINDXD). It is NLP in its simplest form: every day it counts the
US newspaper articles that contain the three words "economy", "uncertainty" and a policy word
(Fed, Congress, tariff, deficit, regulation...), scaled by the number of articles.

Rule v2: short only if contango AND the 30-day average of the EPU is below its 80th
percentile of 2006-2015. Everything else (size, contract, Monday trade, costs) is v1.

Honesty rules:
- FRED publishes the EPU 2 to 4 days late. On Saturday I only know Wednesday or Thursday,
  so the Friday signal uses the EPU known on Wednesday.
- The 6 versions I try are declared below before running. They add to the 27 trials of v1,
  so the Deflated Sharpe is computed on 33 trials.

Run:  python news_backtest.py   (after python backtest.py)
"""
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import backtest as bt

EPU_WINDOW = 30        # days in the moving average of the daily EPU (frozen, RULES_v2.md)
EPU_PERCENTILE = 0.80  # stay in cash above this percentile of 2006-2015 (frozen)
EPU_LAG_DAYS = 2       # the Friday signal uses the EPU of Wednesday (publication delay)
TRIALS = [(p, w) for p in [0.70, 0.80, 0.90] for w in [30, 90]]   # declared before running


def load_epu():
    """Daily EPU from FRED (free). Without internet, keep the old file."""
    try:
        pd.read_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=USEPUINDXD").to_csv("data/epu_fred.csv", index=False)
    except Exception as e:
        print("FRED not reached, I keep data/epu_fred.csv:", e)
    e = pd.read_csv("data/epu_fred.csv", index_col=0, parse_dates=True).iloc[:, 0]
    return pd.to_numeric(e, errors="coerce").dropna()


def epu_on_fridays(epu, fridays, window=EPU_WINDOW):
    """Moving average of the EPU, as known on each Friday (value of EPU_LAG_DAYS before)."""
    avg = epu.rolling(window).mean().dropna()
    return pd.Series([avg.asof(f - pd.Timedelta(days=EPU_LAG_DAYS)) for f in fridays], index=fridays)


def threshold(epu_fri, percentile=EPU_PERCENTILE):
    """The cut-off is measured on the in-sample period only."""
    return epu_fri.loc[bt.START:bt.IN_SAMPLE_END].quantile(percentile)


def run_v2(px, table, epu_fri, cut):
    """Same as v1, but the weight is set to 0 when the EPU is above the cut-off."""
    weight = bt.positions(table).where(epu_fri <= cut, 0.0)
    return bt.weekly(bt.daily_pnl(px, table, weight)), weight


if __name__ == "__main__":
    px, vix = bt.load_futures(), bt.load_vix()
    table = bt.weekly_table(px, vix)
    epu = load_epu()
    v1, w1 = bt.run(px, table)

    # 1. the 27 trials of v1 (same grid as backtest.py) + the 6 new ones
    sharpes = []
    tables = {w: bt.weekly_table(px, vix, w) for w in [10, 20, 60]}
    for th in [0.0, 0.02, 0.05]:
        for curve in ["ux2_ux1", "ux1_vix", "both"]:
            for window in [10, 20, 60]:
                p = bt.run(px, tables[window], threshold=th, curve=curve)[0].loc[:bt.IN_SAMPLE_END]
                sharpes.append(p.mean() / p.std())
    rows = []
    for pct, window in TRIALS:
        e = epu_on_fridays(epu, table.index, window)
        p = run_v2(px, table, e, threshold(e, pct))[0]
        s_is, s_oos = bt.stats(p.loc[:bt.IN_SAMPLE_END]), bt.stats(p.loc[bt.IN_SAMPLE_END:].iloc[1:])
        sharpes.append(p.loc[:bt.IN_SAMPLE_END].mean() / p.loc[:bt.IN_SAMPLE_END].std())
        rows.append({"epu_percentile": pct, "epu_window": window, "cut_off": round(threshold(e, pct), 1),
                     "sharpe_in_sample": round(s_is["Sharpe"], 3), "t_stat": round(s_is["t-stat"], 2),
                     "sharpe_out_of_sample": round(s_oos["Sharpe"], 3)})
    trials = pd.DataFrame(rows)
    trials.to_csv("results/v2_trials_log.csv", index=False)
    print("The 6 declared v2 trials:\n", trials, "\n")

    # 2. the pre-registered v2 rule
    epu_fri = epu_on_fridays(epu, table.index)
    cut = threshold(epu_fri)
    v2, w2 = run_v2(px, table, epu_fri, cut)
    summary = pd.DataFrame({"v1, in-sample": bt.stats(v1.loc[:bt.IN_SAMPLE_END]),
                            "v2, in-sample": bt.stats(v2.loc[:bt.IN_SAMPLE_END]),
                            "v1, out-of-sample": bt.stats(v1.loc[bt.IN_SAMPLE_END:].iloc[1:]),
                            "v2, out-of-sample": bt.stats(v2.loc[bt.IN_SAMPLE_END:].iloc[1:]),
                            "v1, 2006-2026": bt.stats(v1), "v2, 2006-2026": bt.stats(v2)})
    print(f"EPU cut-off: {cut:.0f} (80th percentile of the 30-day average, 2006-2015)\n")
    print(summary.round(3))
    summary.round(4).to_csv("results/v2_summary.csv")

    # 3. Deflated Sharpe on 33 trials
    sr0 = bt.lucky_sharpe(pd.Series(sharpes))
    v2_is = v2.loc[:bt.IN_SAMPLE_END]
    dsr = {"n_trials": len(sharpes), "lucky_sharpe_annual": sr0 * np.sqrt(52),
           "deflated_sharpe_v2_in_sample": bt.prob_sharpe(v2_is, sr0),
           "deflated_sharpe_v1_in_sample": bt.prob_sharpe(v1.loc[:bt.IN_SAMPLE_END], sr0)}
    print("\n", pd.Series(dsr).round(3))
    pd.Series(dsr).round(4).to_csv("results/v2_dsr.csv", header=False)

    # 4. how often the news filter says "cash", and what the EPU said before each crisis
    long_v1 = w1 < 0
    cut_weeks = long_v1 & (epu_fri > cut)
    for a, b in [(bt.START, bt.IN_SAMPLE_END), ("2016-01-01", None)]:
        k = cut_weeks.loc[a:b].sum() / long_v1.loc[a:b].sum()
        print(f"Short weeks of v1 cut by the EPU, {a[:4]}-{'2015' if b else '2026'}: {k:.0%}")
    crises = {"Lehman (Sep-Nov 2008)": ("2008-09-01", "2008-11-28"),
              "US downgrade (Aug 2011)": ("2011-07-25", "2011-08-26"),
              "China deval. (Aug 2015)": ("2015-08-17", "2015-09-04"),
              "Volmageddon (Feb 2018)": ("2018-01-29", "2018-02-16"),
              "Covid (Feb-Mar 2020)": ("2020-02-21", "2020-03-31"),
              "Yen carry (Aug 2024)": ("2024-07-29", "2024-08-16"),
              "Tariffs (Apr 2025)": ("2025-03-31", "2025-04-25")}
    rows = []
    for name, (a, b) in crises.items():
        before = epu_fri.loc[:a].iloc[-1]                  # EPU known on the Friday before the crisis
        rows.append({"Crisis": name, "EPU 30d the Friday before": round(before),
                     "Percentile (2006-2015)": f"{(epu_fri.loc[bt.START:bt.IN_SAMPLE_END] < before).mean():.0%}",
                     "v1": (1 + v1.loc[a:b]).prod() - 1, "v2": (1 + v2.loc[a:b]).prod() - 1})
    crisis = pd.DataFrame(rows).set_index("Crisis")
    print("\n", crisis.round(3))
    crisis.round(4).to_csv("results/v2_crashes.csv")
    pd.DataFrame({"v1": v1, "v2": v2}).to_csv("results/v2_weekly_pnl.csv", float_format="%.6f")
    pd.DataFrame({"epu_30d_known_friday": epu_fri.round(1), "v2_weight": w2.round(4)}).to_csv("results/v2_weekly_signals.csv")

    # 5. chart
    plt.rcParams.update({"axes.spines.top": False, "axes.spines.right": False, "axes.grid": True,
                         "grid.color": "#e6e6e3", "grid.linewidth": 0.8, "font.size": 10})
    fig, ax = plt.subplots(2, 1, figsize=(10, 6.5), sharex=True, gridspec_kw={"height_ratios": [3, 2]})
    ax[0].plot((1 + v1).cumprod(), color=bt.GREY, lw=1.5, label="v1: contango only")
    ax[0].plot((1 + v2).cumprod(), color=bt.BLUE, lw=2, label="v2: contango and calm news (EPU)")
    ax[0].axvspan(pd.Timestamp(bt.IN_SAMPLE_END), v1.index[-1], color=bt.GREY, alpha=0.12)
    ax[0].set_ylabel("Value of 1 invested in 2006"); ax[0].legend(frameon=False, loc="upper left")
    ax[0].set_title("Does a news filter protect the short VIX book?")
    e = epu_fri.loc[bt.START:]
    ax[1].plot(e.index, e, color=bt.GREY, lw=1)
    ax[1].axhline(cut, color=bt.ORANGE, ls="--", lw=1.5, label=f"Cut-off {cut:.0f}: cash above")
    for name, d in [("Feb 2018", "2018-01-26"), ("Aug 2024", "2024-07-26")]:
        v = e.asof(pd.Timestamp(d))
        ax[1].annotate(f"{name}: {v:.0f}", (pd.Timestamp(d), v), xytext=(pd.Timestamp(d), cut * 2.6), ha="center",
                       arrowprops={"arrowstyle": "->", "color": bt.ORANGE}, fontsize=9)
    ax[1].set_ylabel("EPU, 30-day average"); ax[1].legend(frameon=False, loc="upper left"); ax[1].set_xlabel("")
    plt.tight_layout(); plt.savefig("results/7_news_filter.png", dpi=130); plt.close()
