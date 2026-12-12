# Daily Brew — Brew Buddy & Order Support Tool

Daily Brew is a coffee-brand prototype consisting of two applications: a cost-optimized customer support chatbot and an internal order management and support dashboard.

- **Part B — Brew Buddy:** Reduces LLM usage and response costs while improving answer quality through knowledge retrieval, local response routing and prompt improvements.
- **Part C — Order Support Tool:** Helps support agents find customer orders, identify potential delivery issues and prepare customer replies.

Both applications build on the provided starter code and data.

## Technology Stack

- Python 3.11
- Flask, HTML, CSS and JavaScript
- Google Gemini API
- BM25 using `rank_bm25`
- SQLite
- Python `unittest`

## Getting Started

### 1. Environment setup

From the repository root, create a virtual environment and install the dependencies.

**Windows (PowerShell)**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
```

**macOS/Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

For Brew Buddy, configure the following values in `.env`:

```env
GEMINI_API_KEY=your-api-key
GEMINI_MODEL_BIG=gemini-3.5-flash-lite
```

The Order Support Tool does not require an API key.

### 2. Start Brew Buddy

```bash
python brewbuddy_app.py
```

Open http://127.0.0.1:5001/

### 3. Start the Order Support Tool

In a separate terminal with the virtual environment activated:

```bash
python order_tool/app.py
```

Open http://127.0.0.1:5000/

The SQLite database is automatically created from the supplied CSV files on the first run.

To rebuild the database from the CSV files:

```bash
python order_tool/app.py --rebuild
```

---

## Part B — Brew Buddy

### Approach

The original chatbot sends the complete knowledge base to Gemini for every question. Although this is a straightforward approach, much of the information sent may not be relevant to what the customer is asking.

Instead of sending everything, the optimized implementation retrieves relevant information and avoids LLM calls when a reliable local response can handle the request.

### What Changed and Why

| Technique | Purpose |
|---|---|
| BM25 retrieval | Selects the three most relevant entries from the 17-entry knowledge base instead of sending the entire knowledge base. |
| Local order-status routing | Handles suitable tracking and delivery-status questions without an LLM call. |
| Low-score fallback | Returns a predefined scope response when retrieval relevance is below the configured threshold of 1.0. |
| Health safety guard | Ensures the relevant health guidance entry is included when recognized health-related terms are detected. |
| Hinglish support | Uses Roman-Hindi phrase mappings to improve retrieval and adds an appropriate language instruction. |
| V2 completeness instruction | Encourages the model to include relevant quantities, temperatures, time limits, restrictions and next steps. |

I chose BM25 because the knowledge base is relatively small. It provides a simple retrieval mechanism without introducing a separate embedding model, vector database or paid retrieval service.

The same Gemini model was used across the recorded variants to keep the comparison consistent.

### Evaluation Results

#### Original evaluation — 15 questions

| Metric | Baseline | Historical V1 | V2 |
|---|---:|---:|---:|
| Average input tokens | 1097.00 | 199.73 | 252.67 |
| Average output tokens | 36.87 | 32.53 | 31.00 |
| Average total tokens | 1133.87 | 232.27 | 283.67 |
| Average latency (s) | 3.244 | 1.776 | 0.717 |
| Estimated cost / 1,000 questions (INR) | 39.0751 | 13.1021 | 14.2195 |
| Good answers | 7/15 | 12/15 | 14/15 |
| Accuracy | 46.7% | 80.0% | 93.3% |

Compared with the baseline, V2 achieved:

- 77.0% fewer input tokens.
- 75.0% fewer total tokens.
- 63.6% lower estimated LLM cost.
- 77.9% lower recorded average latency.
- Seven additional answers meeting the grading criteria.

Three of the 15 V2 questions were answered locally without calling Gemini.

#### LLM-answered questions only

To understand how much of the improvement comes from retrieval rather than skipping LLM calls, I also compared the same 12 questions that required an LLM response in V2.

| Metric | Baseline | V2 |
|---|---:|---:|
| Average input tokens | 1096.75 | 315.83 |
| Average output tokens | 35.08 | 38.75 |
| Average latency (s) | 3.261 | 0.896 |
| Estimated cost / 1,000 questions (INR) | 38.6546 | 17.7744 |

Even when local responses are excluded, V2 reduced average input tokens by 71.2% and estimated cost by 54.0%. This indicates that retrieval itself accounts for a substantial portion of the savings.

#### Held-out evaluation — 10 questions

A separate question set was used to assess how well the chatbot performed beyond the original evaluation.

| Metric | Baseline | V1 | V2 |
|---|---:|---:|---:|
| Average input tokens | 1098.90 | 227.30 | 286.70 |
| Average output tokens | 34.20 | 38.50 | 37.20 |
| Average total tokens | 1133.10 | 265.80 | 323.90 |
| Average latency (s) | 5.650 | 0.869 | 1.384 |
| Estimated cost / 1,000 questions (INR) | 38.5096 | 15.2528 | 16.6043 |
| Good answers | 3/10 | 5/10 | 5/10 |
| Accuracy | 30.0% | 50.0% | 50.0% |

V2 reduced estimated cost by 56.9% compared with the held-out baseline. However, its accuracy remained the same as V1. This shows that the improvements observed in the original evaluation did not generalize consistently to every question.

### Why V2 Was Selected

Rather than selecting a variant based only on cost or token savings, I used three predefined acceptance criteria:

- Improve at least one previously unsuccessful original answer.
- Preserve all previously successful V1 answers on the original evaluation.
- Maintain or improve held-out accuracy.

V2 satisfied all three conditions.

It provided more complete answers, particularly for storage requirements and order-related delivery information. However, one held-out Hinglish answer regressed, leaving overall held-out accuracy unchanged.

The additional prompt instruction makes V2 slightly more expensive than V1. I accepted this trade-off because it improved answer quality on the original evaluation.

### Cost Calculation

Token counts are obtained from Gemini's response usage metadata. Output token counts include reported thinking tokens.

The estimated cost per 1,000 questions is calculated as:

```
((average input tokens × input price per million)
 + (average output tokens × output price per million))
 / 1,000,000 × 1,000 × USD-to-INR rate
```

Pricing assumptions used for the recorded evaluations:

| Parameter | Value |
|---|---|
| Model | Gemini 3.5 Flash-Lite |
| Input price | USD 0.30 per million tokens |
| Output price | USD 2.50 per million tokens |
| USD-to-INR rate | 92.756130 |
| Reference date | December 10, 2026 |

Sources:

- [Google DeepMind — Gemini 3.5 Flash-Lite model card](https://storage.googleapis.com/deepmind-media/Model-Cards/Gemini-3-5-Flash-Lite-Model-Card.pdf)
- [Upstox — USD to INR](https://upstox.com/currency-converter/usd-to-inr/), recorded on December 10, 2026, at 10:00 PM IST.

These figures represent estimated paid-tier costs rather than actual API billing. Free-tier treatment, taxes, discounts and potentially billable failed requests are excluded.

### Evaluation Methodology

Each recorded variant was evaluated against the same questions within its respective question set.

Answers were graded against predefined expected answers using a strict good/bad rubric, with AI-assisted review and human approval.

Latency measures complete per-question processing, including API retry waiting, but excludes one-time BM25 initialization.

The original V1 results were recorded before later routing corrections. The held-out V1 and V2 evaluations use the same corrected routing implementation.

The repository includes the recorded results, questions, grades and grading notes so that the comparisons can be inspected independently.

### Viewing Recorded Results

The measurement script calculates statistics from existing result files without making additional API calls.

**Original baseline versus V1:**

```bash
python measure.py --md
```

**Original baseline versus V2:**

```bash
python measure.py --baseline results_baseline.json --mine results_mine_v2.json --mine-col v2 --label-mine V2 --md
```

**Held-out baseline versus V2:**

```bash
python measure.py --baseline results_heldout_baseline.json --mine results_heldout_v2.json --mine-col v2 --label-mine V2 --questions eval/heldout_questions.txt --grades eval/heldout_grades.csv --md
```

### Interactive Chat Interface

The Flask interface provides:

- Baseline, V1 and V2 selection, with V2 selected by default.
- Suggested customer questions.
- Live token usage, response latency and estimated cost.
- Retrieved knowledge base entries and response-source information.
- A separate dashboard displaying recorded evaluation results.

During development of the interactive interface, two additional improvements were introduced after the recorded evaluations.

**Conversational context:** Live V1 and V2 can use up to two relevant recent exchanges to handle supported follow-up questions. The history is bounded, stored temporarily in browser memory and treated as untrusted context. Baseline requests remain independent.

**Promotional query expansion:** Live V2 expands recognized promotional terms to improve retrieval for questions involving coupons, discounts and promotional codes. This affects retrieval without changing the customer's original generation question.

Both enhancements are covered by automated tests, but their performance is not reflected in the recorded evaluation results.

### Limitations

- The original and held-out evaluation sets are small.
- Held-out accuracy remains at 50%.
- Keyword-based routing, health detection and Hinglish mappings cannot cover every possible expression.
- BM25 relies on lexical relevance and may miss unfamiliar paraphrases.
- Conversational context can miss ambiguous follow-up references.
- Prompt-based safeguards cannot guarantee complete protection against instruction injection.
- API latency varies with network conditions, provider load and retries.
- Brew Buddy cannot access actual order records or live courier information.

### Supporting Dubai

To support a second market, I would keep shared product knowledge in a common knowledge base and separate country-specific information into regional configuration and policy entries.

For Dubai, this would include AED pricing, local delivery timelines, payment options, return policies and applicable customer support information. English and Arabic support would also require appropriate retrieval and language handling.

The selected market should be established before retrieval to prevent customers from receiving policies intended for another country. Separate evaluation sets would help verify the accuracy of regional responses.

This is a proposed extension, not an implemented feature.

---

## Part C — Order Support Tool

### Overview

The internal support dashboard brings customer order information, open tickets and potential delivery issues together in one interface.

It uses SQLite and deterministic application logic rather than an LLM, allowing order lookups and suggested replies to work independently of external API availability.

### Features

- Search by customer phone number, order ID or Air Waybill (AWB).
- Display customer order history and order details.
- Normalize supported Indian phone-number formats.
- View open support tickets.
- Generate suggested replies based on order status and knowledge base policies.
- Edit and copy suggested replies.
- Identify shipped orders older than seven days.
- Identify customers with multiple open support tickets.
- Display database-derived summary counts.

The application uses 1,000 orders and 16 support tickets, including the original starter records and additional deterministic synthetic data.

### Implementation

CSV files are loaded into SQLite, with indexes supporting frequently used lookup operations.

The main application logic is kept separate from the Flask interface:

- `order_tool/core.py` — database initialization, search, flags and suggested replies.
- `order_tool/app.py` — Flask application.
- `order_tool/generate_data.py` — reproducible synthetic data generation and validation.
- `order_tool/bench_scale.py` — scalability benchmark.

Searching by order ID or AWB identifies the associated customer and retrieves their order history.

Suggested replies are editable drafts intended to assist support agents. The application does not automatically send messages, issue refunds or contact courier services.

### Command-Line Usage

```bash
python order_tool/core.py search 9876500011
python order_tool/core.py open-tickets
python order_tool/core.py flags
```

Example search values:

| Search type | Example |
|---|---|
| Phone | 9876500011 |
| Order ID | DB10231 |
| AWB | DL883201 |

The application uses a fixed reference time of November 27, 2026, at 12:00:00 so that age-based flags can be demonstrated consistently.

A different reference time can be supplied when starting the application:

```bash
python order_tool/app.py --now 2026-11-27T12:00:00
```

### Scalability — 100,000 Orders

To examine how the lookup functionality behaves with a larger dataset, a separate benchmark was performed using 100,000 synthetic orders and 28,943 distinct customer phone numbers represented in those orders.

Each lookup type was measured 1,000 times with and without secondary indexes.

| Lookup | Indexed median (ms) | Indexed p95 (ms) | Without secondary indexes median (ms) | Without secondary indexes p95 (ms) |
|---|---:|---:|---:|---:|
| Phone | 0.1997 | 0.3285 | 13.3637 | 27.8430 |
| Order ID | 0.2506 | 0.4355 | 10.8802 | 12.4154 |
| AWB | 0.3036 | 0.8054 | 22.1038 | 24.9101 |

All three indexed lookup types recorded median and p95 latency below one millisecond in the local benchmark.

SQLite B-tree indexes allow the database to locate matching keys without scanning every order. This is particularly useful for phone and AWB searches.

The order ID primary-key index was retained in both configurations. Its end-to-end improvement comes from the indexed customer-history lookup performed after resolving the order.

An interesting observation was that not every query benefited from indexing. The separate stale-shipment SQL query recorded a median of 188.4593 ms with its index and 31.4059 ms without secondary indexes. Low selectivity, sorting and cache behaviour may have contributed, although the exact cause was not established.

The complete benchmark methodology, query plans and limitations are available in [order_tool/BENCH.md](order_tool/BENCH.md).

These measurements cover local application lookup logic and database operations, not concurrent users, HTTP overhead or browser rendering.

### Limitations

- Data is synthetic and intended for demonstration.
- Shipment age is estimated from the order creation timestamp because actual shipment timestamps are unavailable.
- There is no live courier integration.
- Suggested replies are rule-based and require agent review.
- Edited reply drafts are not persisted.
- Authentication and role-based access control are not implemented.
- The scalability benchmark does not establish production performance guarantees.

---

## Testing

### Part B

```bash
python -m unittest discover -s tests -v
```

Latest recorded result: 50 tests passed.

Tests cover retrieval, routing, prompt variants, measurement calculations, input validation, response diagnostics, conversational context and promotional query expansion.

LLM calls are mocked during automated testing.

### Part C

```bash
python -m unittest discover -s order_tool/tests -v
```

Latest recorded result: 21 tests passed.

Tests cover database creation, search, query plans, suggested replies, flags and Flask interface behaviour.

### Data Validation

```bash
python order_tool/generate_data.py --validate
```

The recorded scalability results are included in the repository. Running the benchmark again is optional and will produce machine-dependent timings.

---

## What I Would Improve With Another Week

For Brew Buddy, my priority would be improving reliability beyond the original evaluation. I would expand the independent evaluation set, investigate retrieval failures and improve multilingual query handling. I would also evaluate conversational responses separately before making claims about their accuracy or cost.

For the Order Support Tool, I would focus on making the application more suitable for actual support operations by adding authentication, role-based access, persistent ticket updates and actual shipment timestamps. Further benchmarking under concurrent requests would help determine whether SQLite remains suitable for the intended production workload.

## AI-Assisted Development

Claude, Codex, Antigravity and ChatGPT were used for planning, implementation, debugging, testing, review and documentation.

Development was organized into separate branches with shared instructions and handoff records. AI-generated changes were reviewed through automated tests, recorded evaluations and manual browser testing.

Further details about AI usage, mistakes and development decisions are available in [AI_NOTES.md](AI_NOTES.md) and [ai-logs/](ai-logs/).