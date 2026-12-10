# AGENTS.md: Daily Brew take-home (Gutbasket Associate SE Internship)

Every AI tool working in this repo (Codex, Antigravity, Claude Code, Cursor) must read this file fully before touching anything. If your tool does not auto-load it, the human will paste it into your instructions.

## What this project is
A take-home assignment using a made-up coffee brand, "Daily Brew" (cold brew, beans, instant coffee). The assignment document is confidential: never copy its text into the repo, README, comments or commit messages. Describe things in our own words.

How we are scored: it runs and does what it says; numbers are honest and clearly measured; the human understands every choice; how well the AI tools were directed and checked; we built on the given starter code and data and added our own ideas. Quality beats quantity. A small thing done well beats a big thing half done.

## Scope
- **Part B (mandatory):** make the "Brew Buddy" customer assistant cheaper without making answers worse, and prove it with numbers (avg input tokens, avg output tokens, estimated cost per 1,000 questions in INR, avg latency, good answers out of 15).
- **Part C (our optional pick):** internal "Where is my order?" tool for the support team: search, suggested replies, flags.
- **Part A is NOT being built.** Do not build a product page.
- Deadline: Tuesday 15 December 2026. Total API spend must stay well under INR 200.

## Who owns what (stay in your lane)

| Area | Owner |
|---|---|
| `llm.py`, `baseline.py`, `brewbuddy.py`, `measure.py` (Part B code) | **Codex** |
| `order_tool/` (Part C) | **Antigravity** |
| `kb/`, `eval/` | **Human.** Tools may read, never edit. Propose changes in `HANDOFF.md`. |
| `AGENTS.md`, `README.md`, `AI_NOTES.md`, `ai-logs/` | **Human only** |
| `requirements.txt`, `.env.example` | Append-only for both tools (see rules) |

## Rules for working with more than one AI tool
1. **Stay in your lane.** Only edit files you own. If you need a change elsewhere, write the request in `HANDOFF.md` instead of editing.
2. **Branches.** Codex works on `part-b`. Antigravity works on `part-c`. Nobody commits to `main`; the human merges.
3. **Before you start:** run `git status` and `git branch`. Confirm you are on your branch with a clean tree. Read `HANDOFF.md`.
4. **Minimal diffs.** Do not reformat, rename, move, delete, or "clean up" code you were not asked to change. Do not add dependencies without saying so. If you think a refactor is needed, propose it in `HANDOFF.md`.
5. **Shared files are append-only.** In `requirements.txt` and `.env.example` add lines; never reorder or remove existing ones.
6. **Outputs are regenerated, not hand-edited.** `results_*.json` come from running the code.
7. **Small commits** with a prefix: `[codex] ...` or `[antigravity] ...`.
8. **Before ending a session,** append to `HANDOFF.md`: what you did, what is unfinished, and anything you need from the other tool or the human.
9. **If a task is ambiguous, ask.** Do not guess and build a lot on the guess.
10. **Explain your work** in 2 to 3 plain sentences after each change, and flag every assumption. The human must be able to defend this code in a live interview.
11. If the human tells you something you did was wrong, say so plainly. Do not defend it or quietly rewrite history; the human logs these in `AI_NOTES.md`.

## Part B rules
- `baseline.py` is the comparison point. It is the given starter; the only edit allowed is plugging in `call_llm` (done via `llm.py`) and the optional `--limit` flag. Never "improve" it.
- `brewbuddy.py` builds on top of the baseline. Planned techniques (implement in this order, measuring after each): (1) BM25 retrieval of the top 2 to 3 KB entries; (2) always include the health-safety entry (`kb-003`) when a question looks medical; (3) skip the LLM for order-status questions and reply with a fixed hand-over-to-support message; (4) if the best retrieval score is below a threshold, reply "not sure, connecting you to support" without an LLM call; (5) handle Hinglish (small synonym or keyword map, not a big model).
- Brew Buddy behaviour: answer ONLY from the knowledge base; never give medical advice; politely decline off-topic questions; empathise with angry customers then hand over to support; reply in the customer's language style (Hinglish in, Hinglish out).
- Measurement honesty: use the token counts returned by the API, never estimate them. Include thinking/reasoning tokens in output tokens (see `llm.py`). Compare baseline and ours on the same model when isolating the effect of retrieval. Do not count retry/rate-limit sleep time as latency if you can avoid it. The cost formula is `(input_tokens x input_price_per_M + output_tokens x output_price_per_M) / 1,000,000`, converted to INR and scaled to 1,000 questions. Record the price source, date and USD to INR rate used.
- Test on 1 to 2 questions first. Never loop the full eval repeatedly; API budget is limited.

## Part C rules
- Keep the 4 sample orders and 2 sample tickets exactly as given, and grow `orders.csv` to about 1,000 rows with a seeded (reproducible) generator script. Include realistic edge cases: customers with several orders, missing AWB on packed orders, orders at exactly 7 days.
- Use SQLite with indexes on `customer_phone`, `awb` and the `order_id` primary key. Normalise phone numbers (strip +91, spaces, dashes).
- "Now" must be a parameter (default today, overridable) so demo flags are reproducible. Flag: status `shipped`, created more than 7 days before "now", not delivered. Flag customers with more than 1 open ticket.
- Suggested reply per open ticket is based on the customer's latest order status (packed, shipped, delivered, returned) and must be editable before sending.
- Keep it simple: Flask plus one HTML page, or a CLI. No heavy frameworks.

## Code conventions
- Python 3.11+, standard library first, small functions, comments explain *why*.
- Secrets only in `.env` (gitignored). Never hardcode, print or log API keys. Keep `.env.example` current.
- No LangChain, no vector databases, no large dependencies.

## How to run
```
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env                                  # then add your Gemini key
python baseline.py            # writes results_baseline.json
python brewbuddy.py           # writes results_mine.json
python measure.py             # prints the comparison table
```
