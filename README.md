# Daily Brew: Brew Buddy cost optimisation + order lookup tool

> Template. Fill every TODO with your own real results before submitting.

## Run it in under 5 minutes
```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env     # add GEMINI_API_KEY and model names
python baseline.py
python brewbuddy.py
python measure.py
```
Part C: TODO (one or two commands to start the order tool).

## Part B: results

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (INR) | Avg latency (s) | Good answers (of 15) |
|---|---|---|---|---|---|
| Baseline | TODO | TODO | TODO | TODO | TODO |
| Mine | TODO | TODO | TODO | TODO | TODO |

**Cost formula:** `(avg_input_tokens x input_price_per_M + avg_output_tokens x output_price_per_M) / 1,000,000 x USD_INR x 1000`
- Model(s) used: TODO
- Prices used and source/date: TODO
- USD to INR rate used: TODO
- How I graded: by hand against `eval/expected.md` (TODO: LLM judge if done)

### What I changed and why
TODO: which technique(s), why I chose them, which questions got better or worse, and what honest trade-offs showed up.

### Bonus: supporting a second country (Dubai)
TODO: short paragraph (shared base KB + per-country config for currency, delivery times, language).

## Part C: Where is my order?
TODO: what it does, how to run it.

**If we had 1 lakh orders, would search still be fast?** TODO (indexes on phone, AWB and order ID; why SQLite B-tree lookups stay fast).

## What I'd do next with another week
TODO
