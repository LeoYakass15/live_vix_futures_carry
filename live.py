"""
Live paper trading of the short VIX book, three versions side by side (rules in RULES.md,
RULES_v2.md, RULES_v3.md, history in LIVE.md). Each version has its own 1 M USD book.

    v1  short the front VIX future when the curve is in contango          (from 30 Nov 2026)
    v2  v1, but cash when the news index EPU is high (news_backtest.py)   (from 7 Dec 2026)
    v3  v1, but cash when Claude finds the news of the week worrying      (from 14 Dec 2026)

Every weekend, in Google Colab: scripts/download_cboe.py -> data/cboe/vix_futures_cboe.csv
and llm_filter.py -> results/llm/llm_score_YYYY-MM-DD.csv. Then, in this order:

    python live.py week        -> P&L of the week that just ended, for each version, chart
    python live.py positions   -> positions for Monday (traded at Monday's settlement)

and I commit before Sunday midnight, Paris time, when VIX futures reopen.
"""
import sys
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import backtest as bt
import news_backtest as nb
import llm_filter as llm

CAPITAL = 1_000_000                     # paper capital of each book, in USD
MULTIPLIER = 1000                       # a VIX future pays 1,000 USD per point
COST_PER_CONTRACT = bt.COST * MULTIPLIER    # 50 USD per contract traded
EPU_CUT = 157                           # frozen in RULES_v2.md (80th percentile, 2006-2015)
VERSIONS = {   # first Friday of decision, positions file, P&L file
    "v1": ("2026-11-27", "results/positions_live.csv", "results/live_pnl.csv"),
    "v2": ("2026-12-04", "results/positions_v2.csv", "results/live_pnl_v2.csv"),
    "v3": ("2026-12-11", "results/positions_v3.csv", "results/live_pnl_v3.csv"),
}
COLORS = {"v1": "black", "v2": bt.ORANGE, "v3": bt.AQUA}


def refresh_vix():
    """Latest VIX close from FRED (free). Without internet, keep the old file."""
    try:
        pd.read_csv("https://fred.stlouisfed.org/graph/fredgraph.csv?id=VIXCLS").to_csv("data/vix_fred.csv", index=False)
    except Exception as e:
        print("FRED not reached, I keep data/vix_fred.csv:", e)


def load_positions(path):
    try:
        return pd.read_csv(path, parse_dates=["friday", "hold"])
    except FileNotFoundError:
        return pd.DataFrame()


def load_llm_score(friday):
    """Median Claude score of the week, or None if there is no file or Claude refused every time."""
    try:
        return llm.median_score(pd.read_csv(f"results/llm/llm_score_{friday:%Y-%m-%d}.csv")["score"])
    except FileNotFoundError:
        return None


def week_pnl(px, pos, start, end):
    """USD P&L between two Fridays. Each day I hold the last position traded before that day.
    A position decided on Friday is traded at the settlement of the next trading day (Monday)."""
    pos = pos.copy()
    pos["execution"] = [px.index[px.index > f][0] if (px.index > f).any() else pd.NaT for f in pos["friday"]]
    pnl, cost = 0.0, 0.0
    for d in px.index[(px.index > start) & (px.index <= end)]:
        prev = px.index[px.index < d][-1]
        held = pos[pos["execution"] < d]
        if len(held):
            n, c = held["contracts"].iloc[-1], held["hold"].iloc[-1]
            pnl += n * MULTIPLIER * (px.at[d, c] - px.at[prev, c])
        today = pos[pos["execution"] == d]
        if len(today):                                  # the Monday trade
            new = today.iloc[-1]
            old_n = held["contracts"].iloc[-1] if len(held) else 0
            same = len(held) > 0 and held["hold"].iloc[-1] == new["hold"]
            cost += (abs(new["contracts"] - old_n) if same else abs(new["contracts"]) + abs(old_n)) * COST_PER_CONTRACT
    return pnl - cost, cost


def simulate(px, pos):
    """Rebuilds the whole live track record of one version from its positions file and the CBOE prices."""
    fridays = px.index.to_series().groupby(px.index.to_period("W-FRI")).max()
    fridays = fridays[fridays > pos["friday"].iloc[0]]
    nav, prev, rows = CAPITAL, pos["friday"].iloc[0], []
    for f in fridays:
        usd, cost = week_pnl(px, pos, prev, f)
        rows.append({"friday": f, "pnl_usd": usd, "pnl_pct": usd / nav, "costs_usd": cost, "nav": nav + usd})
        nav, prev = nav + usd, f
    return pd.DataFrame(rows)


def new_positions():
    refresh_vix()
    px, vix = bt.load_futures(), bt.load_vix()
    table = bt.weekly_table(px, vix)
    friday, row = table.index[-1], table.iloc[-1]
    contango = row["ux2"] / row["ux1"] - 1

    # the three signals
    w1 = bt.positions(table).iloc[-1] + 0.0                    # + 0.0 turns -0.0 into 0.0
    epu = nb.epu_on_fridays(nb.load_epu(), [friday]).iloc[0]   # EPU 30-day average known on Wednesday
    score = load_llm_score(friday)
    weights = {"v1": w1,
               "v2": w1 if epu <= EPU_CUT else 0.0,
               "v3": w1 if score is not None and score < llm.CUT else 0.0}   # no score = cash

    print(f"### Positions for Monday {friday + pd.offsets.BDay(1):%d %B %Y}\n")
    print("| Friday | UX1 | UX2 | UX2 / UX1 - 1 | EPU 30 days (cut-off 157) | Claude score (cut-off 60) |")
    print("|---|---|---|---|---|---|")
    print(f"| {friday:%d/%m/%Y} | {row['ux1']:.2f} | {row['ux2']:.2f} | {contango:+.1%} | {epu:.0f} | "
          f"{'no score' if score is None else f'{score:.0f}'} |\n")
    print("| Book | Signal | Contracts | Notional (% of NAV) | Loss if the future doubles on Monday |")
    print("|---|---|---|---|---|")

    for v, (first, path, pnl_path) in VERSIONS.items():
        if friday < pd.Timestamp(first):
            continue
        try:
            nav = pd.read_csv(pnl_path)["nav"].iloc[-1]
        except (FileNotFoundError, IndexError):
            nav = CAPITAL
        w = weights[v]
        contracts = int(round(w * nav / (row["hold_price"] * MULTIPLIER)))
        new = pd.DataFrame([{"friday": friday.date(), "ux1": row["ux1"], "ux2": row["ux2"], "contango": round(contango, 4),
                             "epu_30d": round(epu, 1), "llm_score": score, "hold": row["hold"].date(),
                             "hold_price": row["hold_price"], "vol": round(row["vol"], 4),
                             "weight": round(w, 4), "contracts": contracts}])
        old = load_positions(path)
        if len(old):
            old = old[old["friday"] != friday]
        book = pd.concat([old, new])
        for col in ["friday", "hold"]:
            book[col] = pd.to_datetime(book[col]).dt.strftime("%Y-%m-%d")
        book.to_csv(path, index=False)
        notional = abs(contracts) * row["hold_price"] * MULTIPLIER
        signal = "**short**" if w < 0 else "cash"
        print(f"| {v} | {signal} | {contracts:+d} | {abs(w):.0%} | {notional:,.0f} USD |")
    print(f"\nFuture: expiry {row['hold']:%d %b %Y}, price {row['hold_price']:.2f}, "
          f"volatility over 20 days {row['vol']:.0%}.")


def weekly_report():
    px = bt.load_futures()
    books = {}
    for v, (first, path, pnl_path) in VERSIONS.items():
        pos = load_positions(path)
        if pos.empty:
            continue
        hist = simulate(px, pos)
        if hist.empty:
            continue
        hist["cumulative"] = hist["nav"] / CAPITAL - 1
        hist.to_csv(pnl_path, index=False, float_format="%.4f", date_format="%Y-%m-%d")
        books[v] = hist
    if not books:
        print("No live week yet."); return
    last_friday = max(h["friday"].iloc[-1] for h in books.values())
    print(f"### Week ending Friday {last_friday:%d %B %Y}\n")
    print("| Book | Weeks | Position held | Week (USD) | Week | Since launch | NAV (USD) | Drawdown |")
    print("|---|---|---|---|---|---|---|---|")
    for v, hist in books.items():
        last = hist.iloc[-1]
        held = load_positions(VERSIONS[v][1])
        held = held[held["friday"] < last["friday"]].iloc[-1]
        side = f"short {held['contracts']:+d}" if held["contracts"] < 0 else "cash"
        dd = (hist["nav"] / hist["nav"].cummax() - 1).iloc[-1]
        print(f"| {v} | {len(hist)} | {side} | {last['pnl_usd']:+,.0f} | {last['pnl_pct']:+.2%} | "
              f"{last['cumulative']:+.2%} | {last['nav']:,.0f} | {dd:.1%} |")
    live_chart(books)


def live_chart(books):
    """Live P&L of each book against what the v1 backtest expects (mean, 1 and 2 standard deviations)."""
    bt_pnl = pd.read_csv("results/weekly_pnl.csv", index_col=0)["rule"]
    mu, sigma = bt_pnl.mean(), bt_pnl.std()
    n = max([52] + [len(h) for h in books.values()])
    weeks = np.arange(0, n + 1)                           # the cone covers the first year
    plt.figure(figsize=(8, 4))
    for k, a in [(2, 0.12), (1, 0.25)]:
        plt.fill_between(weeks, mu * weeks - k * sigma * np.sqrt(weeks), mu * weeks + k * sigma * np.sqrt(weeks),
                         color=bt.BLUE, alpha=a, lw=0)
    plt.plot(weeks, mu * weeks, color=bt.BLUE, ls="--", label="Backtest v1 expectation (1 and 2 std)")
    v1_start = pd.Timestamp(VERSIONS["v1"][0])
    for v, h in books.items():
        offset = len(pd.date_range(v1_start, pd.Timestamp(VERSIONS[v][0]), freq="W-FRI")) - 1   # weeks after v1 launch
        x = np.arange(offset, offset + len(h) + 1)
        plt.plot(x, np.r_[0, h["cumulative"].values], color=COLORS[v], lw=2, marker="o", ms=3, label=f"Live {v}")
    plt.axhline(0, color="grey", lw=0.8)
    plt.xlabel("Weeks since launch (30 November 2026)"); plt.ylabel("Cumulative return"); plt.legend(loc="upper left")
    plt.title("Live vs backtest"); plt.tight_layout(); plt.savefig("results/6_live_vs_backtest.png", dpi=120)
    plt.close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "chart":         # empty cone before the first week
        live_chart({})
    elif len(sys.argv) > 1 and sys.argv[1] == "positions":
        new_positions()
    else:
        weekly_report()
