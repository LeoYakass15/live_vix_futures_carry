# Rules of the live book v3: Claude reads the news (written on 30 November 2026)

v3 is a separate paper book of 1,000,000 USD. It runs next to v1 and v2 and never replaces
them. The v1 rules ([RULES.md](RULES.md)) apply, with one extra condition. If I change one
rule (model, prompt, source, cut-off), the book becomes v4 and starts a new track record.

1. **News**: the headlines of Monday to Friday from the GDELT DOC API, with the query written in `llm_filter.py` (US sources, English, 100 headlines per day, duplicates removed).
2. **Model**: `claude-opus-5-5` (Anthropic API), effort "medium". If Anthropic retires this model, the book stops and v4 starts with a new one.
3. **Prompt**: the text `PROMPT` in `llm_filter.py`, word for word. Its fingerprint (`prompt_id` in each score file) must stay `730cf4fa7ee8`.
4. **Answer**: JSON checked against a fixed schema: a score from 0 to 100, the 3 key headlines, one sentence.
5. **Three answers, one score**: I ask 3 times and keep the median of the valid answers.
6. **Filter**: short only if the curve is in contango (v1 signal) **and** the median score is below **60**. Otherwise cash.
7. **Missing score**: if GDELT or the API fails, or if Claude refuses all 3 times, v3 is in cash that week, and LIVE.md says why. No fallback to another model.
8. **No backtest**: Claude was trained on texts up to 2026 and knows what happened after each past headline. The cut-off of 60 is set in advance, without looking at any score.
9. **Archive**: every week, `results/llm/llm_score_YYYY-MM-DD.csv` (3 scores, key headlines, reasons) is committed with the positions, before Sunday midnight, Paris time.
10. **Everything else is v1**: same contract, same size, same Monday trade, same costs.
11. **First decision**: Friday 11 December 2026, traded on Monday 14 December 2026.
12. **Test run**: the weekend of 5 December is a technical test of the script; its score is saved as `results/llm/test_llm_score_2026-12-04.csv` and does not count.
