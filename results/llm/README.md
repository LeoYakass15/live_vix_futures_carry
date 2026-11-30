# Claude scores, one file per week

`llm_score_YYYY-MM-DD.csv` (Friday of the week): the 3 answers of Claude for the v3 book
(score from 0 to 100, the 3 key headlines, one sentence), the model and the prompt
fingerprint (`prompt_id`). Written by `llm_filter.py` every Saturday and committed with the
positions, before Sunday midnight, Paris time. Files starting with `test_` do not count.
