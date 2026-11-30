"""
v3: Claude reads the news of the week and scores the risk of a volatility shock.

Every Saturday:
  1. I download the financial headlines of the week (Monday to Friday) from GDELT, a free
     database that records news articles from all over the world, every 15 minutes.
  2. I send them to Claude (Anthropic API) with a frozen prompt. Claude answers in JSON:
     a score from 0 to 100, the 3 headlines that justify it, and one sentence.
  3. I ask 3 times and keep the median, because an LLM does not always answer the same way.
  4. Rule v3: short only if the curve is in contango AND the median score is below 60.

Why no backtest: Claude was trained on texts up to 2026. Shown the headlines of January
2018, it "knows" that the VIX doubled on 5 February. A backtest would measure its memory,
not its reading. Only scores computed after its training, in real time, are a fair test.

Run every Saturday in Google Colab (GDELT is free, the API key is in Colab "Secrets"):
    !pip install anthropic
    (paste this file in a cell, run it)  -> llm_score_YYYY-MM-DD.csv, to save in results/llm/
"""
import os
import sys
import time
import hashlib
import statistics
import pandas as pd
import requests
import anthropic
from pydantic import BaseModel, Field

# ---------------------------------------------------------------- frozen settings (RULES_v3.md)
MODEL = "claude-opus-5-5"      # a new model = a new version of the book (v4)
EFFORT = "medium"              # how hard the model thinks before answering
N_RUNS = 3                     # number of calls, I keep the median score
CUT = 60                       # short only if the median score is below 60
QUERY = ('(stocks OR "wall street" OR "federal reserve" OR economy OR inflation OR recession '
         'OR tariffs OR "interest rates" OR markets) sourcelang:english sourcecountry:US')
PER_DAY = 100                  # headlines per day, Monday to Friday -> up to 500 a week

PROMPT = """You are a risk manager at a hedge fund that is short VIX futures.
Below are the US financial news headlines of the past week (Monday to Friday), one per line.

Read them and estimate the risk that the VIX index jumps sharply (a volatility shock)
during the NEXT week. Base your answer only on these headlines, not on any memory of
what happened later.

Give:
- score: an integer from 0 (no sign of stress at all) to 100 (a shock is very likely)
- key_headlines: the 3 headlines that matter most for your score, copied exactly
- reason: one sentence that explains the score

Headlines:
{headlines}"""


class Score(BaseModel):
    """The answer Claude must return (the API checks it against this schema)."""
    score: int = Field(ge=0, le=100)
    key_headlines: list[str]
    reason: str


# ---------------------------------------------------------------- 1. the news of the week
def get_headlines(friday):
    """Headlines of Monday to Friday from the GDELT DOC API (free, no key)."""
    rows = []
    for day in pd.bdate_range(friday - pd.Timedelta(days=4), friday):
        params = {"query": QUERY, "mode": "artlist", "format": "json", "maxrecords": PER_DAY,
                  "sort": "hybridrel", "startdatetime": day.strftime("%Y%m%d000000"),
                  "enddatetime": day.strftime("%Y%m%d235959")}
        r = requests.get("https://api.gdeltproject.org/api/v2/doc/doc", params=params, timeout=60)
        for a in r.json().get("articles", []):
            rows.append({"date": day.date(), "title": a["title"].strip(), "domain": a["domain"], "url": a["url"]})
        time.sleep(6)                              # GDELT asks for one request every 5 seconds
    news = pd.DataFrame(rows).drop_duplicates("title")
    return news[news["title"].str.len() > 20]      # drop empty or broken titles


# ---------------------------------------------------------------- 2. Claude reads them
def ask_claude(client, headlines):
    """One call. Returns a Score, or None if the model refuses to answer."""
    response = client.messages.parse(
        model=MODEL,
        max_tokens=16000,
        output_config={"effort": EFFORT},
        messages=[{"role": "user", "content": PROMPT.format(headlines="\n".join(headlines))}],
        output_format=Score,
    )
    if response.stop_reason == "refusal":        # no fallback to another model: the model is frozen
        return None
    return response.parsed_output


def score_week(friday, client=None, news=None):
    friday = pd.Timestamp(friday)
    news = get_headlines(friday) if news is None else news
    news.to_csv(f"headlines_{friday:%Y-%m-%d}.csv", index=False)       # kept privately (not published)
    client = client or anthropic.Anthropic()                            # reads ANTHROPIC_API_KEY
    prompt_id = hashlib.sha256(PROMPT.encode()).hexdigest()[:12]        # proves the prompt never changed
    rows = []
    for run in range(1, N_RUNS + 1):
        s = ask_claude(client, list(news["title"]))
        rows.append({"friday": friday.date(), "run": run, "model": MODEL, "prompt_id": prompt_id,
                     "n_headlines": len(news), "score": s.score if s else None,
                     "key_headlines": " | ".join(s.key_headlines) if s else "",
                     "reason": s.reason if s else "refused"})
    out = pd.DataFrame(rows)
    out.to_csv(f"llm_score_{friday:%Y-%m-%d}.csv", index=False)
    return out


def median_score(scores):
    """Median of the valid answers. None if Claude refused every time (then I keep last week's position)."""
    valid = [s for s in scores if pd.notna(s)]
    return statistics.median(valid) if valid else None


if __name__ == "__main__":
    try:                                          # in Google Colab, the key lives in "Secrets"
        from google.colab import userdata
        os.environ["ANTHROPIC_API_KEY"] = userdata.get("ANTHROPIC_API_KEY")
    except ImportError:
        pass
    # the Friday of the week, given as argument or the last Friday before today
    friday = pd.Timestamp(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1][:2] == "20" \
        else pd.Timestamp.today().normalize() - pd.offsets.Week(weekday=4)
    out = score_week(friday)
    m = median_score(out["score"])
    print(out[["run", "score", "reason"]].to_string(index=False))
    print(f"\nMedian score for the week ending {friday:%d %B %Y}: {m}  ->  "
          f"{'calm news: v3 can be short' if m is not None and m < CUT else 'cash for v3 (or keep last week if no score)'}")
