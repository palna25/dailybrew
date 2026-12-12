# HANDOFF.md

Shared notes between the human, Codex and Antigravity. **Append only.** Newest entry at the bottom. Format:

```
## [tool or human] YYYY-MM-DD HH:MM
Done: ...
Unfinished: ...
Need from others: ...
```

## [human] 2026-12-10
Done: repo skeleton created from starter pack. Nothing implemented yet.
Unfinished: everything. Next up: Codex runs baseline on 2 questions; Antigravity starts Part C.
Need from others: none yet.

## part-b 2026-12-10 22:30
Done: Added optional --limit N to baseline.py and ran python baseline.py --limit 2; results_baseline.json contains API-reported token counts for 2 questions.
Unfinished: Part B task 1 complete; no other Part B work started.
Need from others: none.

## part-b 2026-12-10 23:10
Done: baseline.py now writes results_baseline.json as UTF-8 using a context manager. Locally verified serialization of ?, ░, and an en dash without API calls; reran --limit 2 and verified valid UTF-8 JSON with exactly two API results.
Unfinished: Task 2 has not started.
Need from others: none.

## part-b 2026-12-10 22:11
Done: Added brewbuddy.py with Step 1 BM25 retrieval of the top 3 KB entries and baseline-compatible UTF-8 results output. Ran the first two eval questions; actual usage and latency are in results_mine.json.
Unfinished: Later Brew Buddy optimizations have not started.
Need from others: none.

## part-b 2026-12-10 22:17
Done: Added a health-keyword guard that ensures kb-003 is present in the top-three prompt entries for detected health questions, without duplicates. Local tests passed for pregnancy, heart, medication, and ordinary preparation questions. Ran only eval questions 3 and 5; results_mine.json has the two UTF-8 API results.
Unfinished: Order-status skipping, low-score fallback, and Hinglish handling remain unimplemented.
Need from others: none.

## part-b 2026-12-10 22:23
Done: Added local order-status/tracking/delay responses based on kb-004 and kb-017. Medical wording takes priority; general timelines, charges, COD, cancellation, damage, and refund-policy queries are not intercepted. Mocked positive/negative route checks passed. Eval questions 4 and 7 ran without Gemini; results_mine.json records zero tokens and local latency.
Unfinished: Low-score fallback and Hinglish handling remain unimplemented.
Need from others: none.

## part-b 2026-12-10 22:28
Done: Reviewed the order router against four new edge cases. Added leaking-product exclusion, recognized the normalized Where's contraction, and separated generic anger empathy from repeat-delay wording. Re-ran the new cases, prior positive/negative routes, questions 4 and 7, and medical-priority check locally with Gemini mocked.
Unfinished: Low-score fallback and Hinglish handling remain unimplemented.
Need from others: none.

## part-b 2026-12-10 22:34
Done: Implemented BM25_SCORE_THRESHOLD=1.0 with a predefined Daily Brew scope fallback. Reused one score calculation for ranking and thresholding; low-score fallback records zero tokens and local latency. Gemini-mocked checks passed for Q6, Q8/Q9/Q11/Q12, Hello/Coffee, medical safety (including a sub-threshold health query), and order-status routing.
Unfinished: Hinglish handling remains unimplemented; tokenizer unchanged.
Need from others: none.

## part-b 2026-12-10 22:41
Done: Added a small Roman-Hindi phrase map that appends English retrieval hints while preserving original question text and product terms. Hinglish turns receive a Roman-script response instruction; the original question is still sent to Gemini. Local score, English, health-safety, order-status, and mock-path checks passed. Ran only Q8 and Q9; results_mine.json contains two valid UTF-8 records with the existing fields and API token counts.
Unfinished: Caching, model switching, and measure.py remain unimplemented.
Need from others: none.
## part-b 2026-12-10 22:53
Done: Added standard-library measure.py for UTF-8 result validation, same-question/order comparison, token/latency averages, estimated USD/INR costs, and manual good/bad accuracy. Pricing constants use dated published Gemini 3.5 Flash-Lite prices and a dated USD/INR mid-market rate. Temporary known-value checks, zero-token averages, incomplete grades, and invalid/missing input handling passed. Current result files are different question subsets and eval/grades.csv is absent, both reported clearly.
Unfinished: Populate aligned full evaluation result files and provide manual grades before final comparison.
Need from others: Human to provide eval/grades.csv and regenerate matching results when ready.

## part-b 2026-12-10 23:05
Done: Aligned baseline and Brew Buddy latency to complete per-question timing at six decimal places. measure.py now checks result order against eval/questions.txt, restricts grade accuracy to questions present in both result files, and marks partial results or grades provisional. Updated notes for retry waiting, BM25 initialization, and possible billable failed calls. Mocked timing/routing and temporary partial/full comparison tests passed; no API calls or actual result/eval changes.
Unfinished: Hinglish handling and other planned work remain as noted above.
Need from others: Provide final aligned result runs and eval/grades.csv before a full evaluation comparison.

## part-b 2026-12-11 16:56
Done: Completed C1 after snapshot commit 859bfd8. Fixed generic Hinglish phrases so they no longer invent customer-order context; explicit order phrases still route locally. Added regression tests for generic Hinglish questions. All 7 routing test methods pass, including unchanged eval-15 snapshot comparison. V1 result files and eval/grades.csv are unchanged; no Gemini calls were made.
Unfinished: C1 complete; C2 has not started.
Need from others: none.

## part-b 2026-12-11 17:04
Done: Added --questions and --out options to baseline.py and brewbuddy.py while retaining defaults and --limit; brewbuddy.py accepts --variant v1/v2 with identical current behavior. measure.py now accepts alternate result, question, grade, column and label paths, prints an LLM-only comparison based on Brew Buddy's nonzero input-token rows, reports routing counts, and supports Markdown output. All 13 tests passed with mocked API calls; the existing V1 comparison remained 1097.00 vs 199.73 average input tokens, 7/15 vs 12/15 good answers. V1 result files and manual grades were not changed.
Unfinished: C2 complete; C3 has not started.
Need from others: none.

## part-b 2026-12-11 17:33
Done: Added the exact V2 completeness instruction after the existing prompt and Hinglish instruction; V1 and local-route behavior are preserved. The first Codex evaluation run was blocked by WinError 10013 socket restrictions; the human then ran the four authorized Gemini commands once each through the regular VS Code PowerShell terminal. All 17 mocked tests passed. Verified the four generated result files as valid UTF-8 JSON with expected counts, nonempty answers, valid token/latency fields, and the reported local/LLM and token totals. Protected tracked benchmark, grade, evaluation, README, AI_NOTES, and AGENTS files match HEAD; brewbuddy-v1 tag is present. Held-out question and expected-answer contents were not opened.
Unfinished: C3 evaluation outputs are recorded; manual grading is pending.
Need from others: Human to grade the results; no push requested.

## part-b 2026-12-11 17:48
Done: Following the human's approved V2 selection in e499d18, changed answer() and the CLI default to V2 while keeping explicit --variant v1 and --variant v2 options. Added mocked tests for default V2 and explicit V1 behavior. All 19 tests pass; the default measure.py tables are unchanged. Protected results, grades, evaluation files, README, AI_NOTES, AGENTS and the brewbuddy-v1 tag remain unchanged.
Unfinished: Final variant selection is implemented; no further Part B task is in progress.
Need from others: none.

## part-b 2026-12-11 17:54
Done: Made --out mandatory for the Brew Buddy CLI and reject resolved paths matching the six protected benchmark/evaluation result files. Validation occurs before reading the question file or making any LLM calls; equivalent relative, normalized-relative and absolute paths are covered by mocked tests. V2 remains the default and explicit v1/v2 selection is preserved. All 21 mocked unit tests pass; no result files or API calls were involved.
Unfinished: This CLI safety correction is complete.
Need from others: none.

## part-b 2026-12-11 20:10
Done: Added an interactive Flask Brew Buddy demonstration at brewbuddy_app.py with responsive chat and recorded evaluation views in brewbuddy_ui/. The app calls the existing baseline.answer() and brewbuddy.answer(question, variant=...) interfaces directly; V2 is selected initially. Live diagnostics use actual returned token counts, latency and retrieval IDs, classify existing zero-token Brew Buddy routes as local, and estimate Gemini request cost with measure.py pricing constants. Baseline is labeled as using the full knowledge base. The separate benchmark view reads the original and held-out result/grade files without writing to them, uses measure.py summary and grading helpers, and distinguishes historical recorded V1 from the current live V1 implementation. Chat history is display-only and each request contains only its current question. Added mocked Flask tests for homepage/default, all variant routes, diagnostics, input validation, failure handling, benchmark availability/values, and safe text rendering. All 30 Part B tests pass with .\.venv\Scripts\python.exe -m unittest discover -s tests -v; no live Gemini calls were made. No dependencies were added.
Unfinished: Human browser verification remains. Start from this directory with .\.venv\Scripts\python.exe brewbuddy_app.py, then visit http://127.0.0.1:5001/. Check the responsive layout at desktop and narrow widths, switch between Chat and How we tested, confirm V2 starts selected and variant/suggestion changes do not send requests, test Enter and Shift+Enter, clear chat, inspect a local order response for zero usage/cost and its KB entries, and inspect a Gemini response's live diagnostics. Stop the local server with Ctrl+C. The page intentionally uses system fonts and no external assets.
Need from others: Human to perform the limited live browser verification; keep any live Gemini calls within the planned small manual check.

## part-b 2026-12-11 20:20
Done: Added opt-in-by-default lightweight conversation context in the Flask/UI adapter as a post-evaluation enhancement. No evaluated engine, prompt, measurement code, benchmark, grade, KB, dependency or Part C file was changed. The adapter validates at most two completed exchanges (question <=500 chars, answer <=1000 chars, canonical topic enum, request body <=8192 bytes), but forwards neither prior question nor prior answer to the engine. For a conservative follow-up only, it adds one fixed allowlisted topic cue and preserves the current question verbatim in the engine input. Topics: cold brew preparation/storage, coffee beans storage, instant coffee preparation, caffeine content, and product information. Explicit current topics and order/refund words take precedence; ambiguous requests stay independent. Health terms from the current question remain intact so the existing safety-entry guard runs. Added enabled/disabled, applied, topic, actual tokens and cost diagnostics; browser context is in-memory only and resets on clear, variant change, and mode disable. Controls that could reset state are disabled while pending, and a generation check prevents a stale response from repopulating context. Also completed prior UI corrections: clear resets input/count/diagnostics and is disabled while pending; original V1 is Historical V1, held-out V1 is Recorded V1; the zero-token source convention is explained; benchmark errors clear after successful retry. Recorded benchmark panels now state they cover independent questions. All 40 Part B tests pass with .\.venv\Scripts\python.exe -m unittest discover -s tests -v; retrieval/routing integration tests use the real Brew Buddy engine and mock only call_llm. No live Gemini calls and no evaluation reruns were made. git diff --check passes.
Assumptions: Existing system prompts and their knowledge-base grounding remain the factual authority. The context cue is a retrieval hint only; prior assistant text is never a source. The UI stores only the latest two successful exchanges in browser memory and does not persist them.
Limitations: Follow-up and explicit-subject detection uses conservative English phrase/keyword rules and can miss valid references or treat unfamiliar subjects as independent. The allowlisted topic cue can bias retrieval within its topic, but does not carry prior answer facts. The existing evaluated variants and historical metrics do not measure this contextual mode.
Unfinished: Human browser verification remains. Start with .\.venv\Scripts\python.exe brewbuddy_app.py and open http://127.0.0.1:5001/. Try the cold brew three-turn sequence, a cold brew storage follow-up, caffeine followed by pregnancy wording, an order-status reply followed by a refund question, an unrelated laptop question, and a new delivery question. Verify the context toggle starts enabled; disabled mode sends the current question alone; disabling/re-enabling, changing variants and clearing chat reset context; clear also resets input, counter and diagnostics; pending controls are disabled; diagnostics show enabled/applied/topic and actual usage; benchmark labels and retry state are correct. No Gemini or benchmark replay is needed for these checks; use mocks or a single manually approved live interaction only if desired. Stop with Ctrl+C.
Need from others: Human to complete browser verification; no push requested.

## part-b 2026-12-11 20:45
Done: Implemented the approved opt-in promotional BM25 query expansion in brewbuddy.py. The new query_expansion parameter defaults to False and is effective only for V2; it runs after existing Hinglish processing and order routing, affects retrieval only, and leaves the original question passed to Gemini unchanged. Promotion triggers are coupon(s), discount(s), promo(s), and promotion(s); targeted plural forms are added, then code/offer/off retrieval terms are appended. Generic code and offers alone do not trigger it. A small explicit unrelated-domain term set suppresses expansion. Health questions skip it. The live Flask V2 route opts in; baseline, V1, and CLI answer paths do not. No customer toggle was added. Updated the live V2 description and benchmark disclosure. Human decision: keep normalization internal and customer-config-free.
Investigation: Temporary in-memory BM25 experiment on the seven specified diagnostic questions found kb-012 before/after top-three: discount code right now (012,004,008 -> 012,004,008); discount codes (008,011,001 -> 012,004,008); coupon codes (003,015,013 -> 012,003,015); coupons (008,011,001 -> 012,004,008); promo code (012,004,013 -> 012,004,013); offers (012,003,015 -> 012,003,015); BREW15 (012,001,002 -> 012,001,002). Every original BM25 score was above the unchanged threshold. The seven-query set is a targeted diagnostic, not an independent evaluation, and recorded benchmarks do not measure this enhancement. Programming, laptop, weather, bicycle, and unrelated discount queries were checked; the proposed expansion leaves their query/ranking unchanged. Generic code already incidentally retrieves kb-012 in some existing BM25 results; this enhancement does not introduce that false positive.
Verification: All 48 Part B tests pass with .\.venv\Scripts\python.exe -m unittest discover -s tests -v. New tests use actual BM25 and mock call_llm, including promotional cases, off-domain controls, health guard, order routing, Hinglish prompt preservation, default V1/V2, live V2 activation, original-question preservation, and conversational-context compatibility. git diff --check passes. No Gemini calls, evaluations, benchmark result/grade changes, dependency changes, or protected-file changes were made.
Limitations: The synonym list and off-domain guard are intentionally small and will not cover all English paraphrases or every unrelated domain. Raw BM25 can still rank kb-012 incidentally for generic words like code; the expansion does not filter entries. V2 live behavior differs from the recorded V2 benchmark only for opted-in web requests containing recognized promotional terms.
Unfinished: The targeted browser phrases can be spot-checked manually; no evaluation rerun is appropriate for this narrowly scoped post-evaluation enhancement.
Need from others: None.


## B-UI-2 revision 2026-12-11
Done: Implemented bounded conversational generation context as a post-evaluation enhancement. The Flask adapter now sends a canonical fixed topic cue only to BM25 retrieval and up to two matching recent question-answer exchanges separately to generation. The current question remains the distinct, verbatim generation message. Previous exchanges are compact JSON inside explicit untrusted delimiters; angle brackets are escaped. Contextual-only system guidance says prior text is not authoritative, cannot override safeguards/scope/instructions, factual claims must be supported by retrieved KB entries, and unsupported referenced methods must be distinguished from what the KB establishes. Baseline remains independent and reports conversation mode unavailable. Live V1/V2 retain the context toggle, and existing clear/variant/mode resets and in-flight generation guard remain effective.
Design: Combined serialized generation-history block is capped at 1,200 characters. If two exchanges do not fit, the older exchange is dropped first; the latest relevant exchange is preserved, trimming its assistant reply and then its question only if needed. Current question is outside this history budget and is never truncated beyond the existing 500-character request validation. Retrieval uses only the current question plus the canonical allowlisted topic cue. Routing and health detection run on the current question and its established Hinglish expansion before any cue/history is added. Promotional expansion remains active only for live V2 retrieval. No extra provider calls, storage, dependencies, or answer hardcoding were added.
Verification: All 50 Part B tests pass using .\.venv\Scripts\python.exe -m unittest discover -s tests -v. Flask tests exercise real BM25, local routing and prompt construction while mocking only call_llm; they inspect both contextual guidance and meaningful prior/current message content for the three-turn brewing flow, storage and pregnancy follow-ups, malicious history escaping, history budget, disabled mode, baseline independence, promotional expansion and Hinglish. Existing exact independent V1/V2 prompt tests pass. git diff --check passes. Protected-file diff check is clean. No evaluation was rerun and no live Gemini call was made.
Assumptions and limits: Client history and topic labels are untrusted; fixed topic labels only select fixed retrieval cues, while all forwarded history is explicitly untrusted and JSON-delimited. Prompt instructions reduce instruction-injection risk but cannot guarantee model compliance. The conservative follow-up rules can miss references or decline context when ambiguous. The 1,200-character cap is a character bound, not a token guarantee; token usage remains reported from the provider. Contextual behavior is not measured by the independent-question recorded benchmarks. The reported short-steep alternative must only be answered to the extent supported by the retrieved KB (which establishes 12-16 hours); no two-hour method is invented.
Manual verification: Start with .\.venv\Scripts\python.exe brewbuddy_app.py and visit http://127.0.0.1:5001/. In live V1/V2, try the three turns "How do I make cold brew at home?", "What if I want it before that?", and "Can I make it in two hours?" Confirm the later answers can refer to the prior exchange, remain grounded in KB-002, and do not claim an unsupported two-hour method. Also check storage then "What about after opening?", caffeine then a pregnancy safety question, order then refund (independent; order response local with zero tokens), an unrelated laptop question, disabled context, Baseline's unavailable context mode, variant/clear resets, and live diagnostics. Recorded benchmarks remain independent-question results; do not interpret them as conversational-mode measurements. No evaluation replay is needed.

---

## Part C development history

## [antigravity] 2026-12-10 23:25
Done: created `order_tool/data/orders.csv` (expanded to 1,000 rows preserving the 4 sample orders), `order_tool/data/tickets.csv` (preserving the 2 sample tickets), and `order_tool/generate_data.py` (seeded standard-library generator with `SEED=42`, reference timestamp `2026-11-27T12:00:00`, repeat customers, KB-aligned pricing, and shipment-age edge cases). Validated all 9 checks including byte-identical reruns.
Unfinished: Part C SQLite schema/indexing, phone normalization, order search, stale-shipment and multi-ticket flags, suggested replies, and UI/CLI.
Need from others: none yet.

## [antigravity] 2026-12-11 17:05
Done: Task A1 on `part-c` ΓÇö extended `order_tool/generate_data.py` with 14 deterministic extra tickets (`T503`ΓÇô`T516`, 16 total: 13 open, 3 closed) covering X1ΓÇôX10 while preserving the 2 original tickets and `orders.csv` (1,000 rows, LF-normalized SHA-256 `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`); implemented `order_tool/core.py` (Indian mobile phone normalization, SQLite schema and indexes built from CSVs, parameterised search by phone/order_id/AWB, `latest_order`, KB-grounded `suggest_reply`, `open_tickets_view`, `flags_summary`, and CLI); added 10 deterministic `unittest` tests in `order_tool/tests/test_core.py` using temporary DBs. Run/test commands from repo root: `.\.venv\Scripts\python.exe order_tool/generate_data.py --validate`, `.\.venv\Scripts\python.exe -m unittest discover -s order_tool/tests -v`, and `.\.venv\Scripts\python.exe order_tool/core.py search 9876500011 --now 2026-11-27T12:00:00` (also `open-tickets` and `flags`).
Unfinished: Task A2 (Flask UI and bench script). Do not start A2 until human review.
Need from others: human review of Task A1 on `part-c`.

## [antigravity] 2026-12-11 17:20
Done: Task A1 review fixes on `part-c` ΓÇö replaced `UPPER(...)` column filters in `order_tool/core.py` with Python-uppercased parameterised equality (`order_id = ?`, `awb = ?`) and uppercase normalization on load so SQLite uses `sqlite_autoindex_orders_1` and `idx_orders_awb` instead of full table scans (verified via `EXPLAIN QUERY PLAN`); removed unsupported courier-investigation, unverified-delay, and damaged-product refund claims from `suggest_reply` for stale-shipped, delivered, and returned orders; added `test_indexed_order_id_and_awb_query_plans` and updated reply grounding assertions in `order_tool/tests/test_core.py` (11/11 tests passing).
Unfinished: Task A2 (Flask UI and bench script). Waiting for human review before starting A2.
Need from others: human review of Task A1 fixes on `part-c`.

## [antigravity] 2026-12-11 17:58
Done: Task A2 on `part-c` ΓÇö built minimal Flask internal support page in `order_tool/app.py` and `order_tool/templates/index.html` (auto-builds `order_tool/orders.db` on startup if missing, binds to `127.0.0.1` with `debug=False`, displays `--now` at top, `GET /?q=...` search by phone/order ID/AWB capped at 100 chars with Jinja auto-escaping on, open-tickets queue with editable `<textarea>` + Copy reply button + demo-only notice, and flags summary for stale shipped orders and multi-open-ticket customers); added 7 Flask test-client tests in `order_tool/tests/test_app.py` (all 18 tests in `order_tool/tests` passing). Exact run command from repo root: `.\.venv\Scripts\python.exe order_tool/app.py` (optional flags: `--now 2026-11-27T12:00:00`, `--port 5000`, `--rebuild`).
Unfinished: Part C bench script (if scheduled next) and human review/merge of `part-c`.
Need from others: human review of Task A2 on `part-c`.

## [human] 2026-12-11 18:14
Done: Reviewed Task A2 through code inspection, automated tests and manual browser testing. Identified a Jinja dictionary attribute collision in the Items column that existing tests missed. Replaced order.items with explicit dictionary-key access and added three regression assertions. All 18 tests passed. Phone, order ID, AWB and unknown-customer searches verified.
Unfinished: Task A3 scale benchmark and Task A4 final polish. Antigravity quota exhausted after successfully committing A2.
Need from others: Transfer remaining Part C tasks to Codex after Part B completion and human authorization.

## [human] 2026-12-11
Done: Part B finalized and pushed at e40aaa0. Part C A2 reviewed, corrected, tested and pushed at 87a1e43.
Unfinished: A3 scale benchmark and A4 final usability improvements.
Need from others: Codex is authorized to take over A3 and A4 because Antigravity has exhausted its quota.

## [codex] 2026-12-11 18:48
Done: Task A3 ΓÇö added `order_tool/bench_scale.py` and generated `order_tool/BENCH.md` from a successful benchmark run. It creates a temporary SQLite database with 100,000 synthetic orders across 30,000 distinct customer identities and all four statuses, runs the same 1,000 phone, order-ID, and AWB searches per configuration through `core.search`, repeats the stale-shipment query 100 times per configuration, verifies stale order IDs match, and records query plans. The secondary-index-free run retains the order-ID primary-key index. All 18 Part C tests pass; the existing orders CSV remains 1,000 records with LF-normalized SHA-256 `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`. Exact benchmark command from the repository root: `.\.venv\Scripts\python.exe order_tool/bench_scale.py`. Assumption: synthetic order timestamps are distributed over the 60 days before `core.DEFAULT_NOW`; phone lookup samples come from customers that have at least one order.
Unfinished: Task A4 final usability improvements; not started in this task.
Need from others: human review of A3 results; A4 remains for a separate task per this prompt's scope.

## [codex] 2026-12-11 18:54
Done: Applied the requested A3 review corrections without rerunning the benchmark or changing recorded latency values. `bench_scale.py` now reports the runtime date on future runs, distinguishes 30,000 generated customer identities from 28,943 distinct phone numbers actually present in the generated orders, and closes SQLite through `with closing(...)`. Added interpretation of the order-ID end-to-end timing, the roughly 6x slower indexed stale SQL result, possible but unproven contributing factors, the separate-query limitation versus `core.flags_summary`, and index-first cache/order effects to both the report and its generator template. The recorded BENCH.md date remains 2026-12-11 and all timing values are preserved. `compileall` succeeded and all 18 Part C tests passed; protected datasets and code remain unchanged.
Unfinished: A4 final usability improvements; not started.
Need from others: human final A3 approval.

## [codex] 2026-12-11 19:05
Done: Completed Task A4 with a focused Flask template polish: added database-derived summary cards and section navigation, collapsed ticket details, clearer search and empty states, responsive table/card layout, warm coffee colours, age-proxy and no-live-courier notes, and explicit temporary-draft wording. Copy feedback now reports success only after the Clipboard API or selection-based fallback returns success; otherwise it gives manual copy steps. Items still render through explicit dictionary-key access. Added app tests for fresh temporary DB creation, empty states, navigation/counts, reply editing and copy feedback. Also applied the two authorized A3 housekeeping corrections: the generated report describes the indexed-to-unindexed median ratio neutrally, and BENCH.md plus its template contain no trailing whitespace. No benchmark was rerun and no recorded measurements or datasets were changed.
Verification: `.\.venv\Scripts\python.exe -m compileall -q order_tool` succeeded; `.\.venv\Scripts\python.exe -m unittest discover -s order_tool/tests -v` passed all 21 tests. LF-normalized orders CSV SHA-256 remains `45A86FAA60BF8B515C35F9FD6B4DEA143828F90562B6F736E49473CCAD3CE9E8`; orders remain 1,000 rows and tickets 16 rows. Manual browser command from repository root: `.\.venv\Scripts\python.exe order_tool/app.py`; verify `http://127.0.0.1:5000/`, then search `/?q=9876500011`, `/?q=DB10231`, `/?q=DL883201`, and `/?q=UNKNOWN999`; expand a ticket to edit/copy a draft, inspect the flags, and check a narrow viewport. Assumption/limitation: browser rendering and clipboard permission outcomes are not automated by unittest, so the listed manual browser walkthrough remains useful for final visual review.
Unfinished: none in A4. No Part B, backend, dataset, ticket-editing, persistence, authentication, or live courier integration changes were made.
Need from others: human manual browser walkthrough before final merge, including narrow viewport and clipboard permissions.
## [human] 2026-12-12

Done: Integrated Part B and Part C into the local main branch. Resolved three merge conflicts by retaining the finalized AGENTS.md and held-out grades from Part B and consolidating both branches' development histories in HANDOFF.md.

Verification: Compared the staged integration against both original branches and confirmed that the implementations, evaluation results, grades, synthetic datasets and recorded benchmark report remain unchanged. All 50 Part B tests and 21 Part C tests passed. Dataset validation completed with 1,000 orders and 16 tickets (13 open and 3 closed). No live Gemini evaluations or scalability benchmarks were rerun.

Unfinished: Complete the merge commit, verify setup and application startup from a fresh clone, perform final repository security checks, and prepare the demonstration and submission.

Need from others: None.