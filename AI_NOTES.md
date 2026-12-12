# AI_NOTES.md

## How I used AI

I used AI tools throughout the project for planning, implementation, debugging, testing and technical review.

- **Claude:** Initial architecture, project planning, starter files, knowledge-base content, evaluation questions and technical review.
- **Codex:** Chatbot implementation, retrieval optimization, evaluation scripts, interactive chatbot interface and later Part C improvements.
- **Antigravity:** Synthetic data generation, SQLite integration, order lookup, operational flags and the initial support dashboard.
- **ChatGPT:** Prompt refinement, implementation guidance, debugging, reviewing generated code and test results, and documentation.

I used separate Git branches and defined responsibilities in `AGENTS.md` to prevent the tools from unnecessarily modifying each other's work. I reviewed outputs, ran tests, tested functionality through the browser and requested corrections before proceeding with subsequent tasks.

## Running log

The following entries are compiled from issues recorded during development in the AI conversations and project handoff notes. They were not entered into this file at the time of discovery.

| Date | Tool | What happened | How I caught it | Fix |
|---|---|---|---|---|
| 2026-12-10 | Codex | Order-status routing intercepted leaking-product complaints and missed certain tracking questions. | Manual review and edge-case testing. | Refined routing phrases, exclusions and apology wording. |
| 2026-12-11 | Antigravity | Order ID and AWB lookups bypassed existing SQLite indexes. | AI-assisted technical review and query-plan inspection. | Normalized identifiers before querying and used direct equality comparisons. |
| 2026-12-11 | Antigravity | The dashboard displayed a dictionary method instead of product descriptions. | Manual browser testing. | Corrected Jinja dictionary access and added a regression test. |
| 2026-12-11 | Codex | Ordinary coupon questions failed to retrieve the relevant knowledge-base entry. | Manual chatbot testing followed by retrieval diagnostics. | Added controlled promotional vocabulary expansion. |
| 2026-12-11 | Codex | Follow-up questions remained unclear despite the initial conversational context implementation. | Manual multi-turn chatbot testing. | Separated retrieval context from response-generation history. |

## Final write-up

### Mistake 1: Incorrect product descriptions in the support dashboard

- **What the AI did:** Antigravity generated a Jinja template that accessed product information using `order.items`. Since `order` was a dictionary, Jinja resolved this to the dictionary's `items` method instead of the stored product description.
- **How I caught it:** While testing the support dashboard in the browser, I noticed that the Items column displayed a method representation rather than the actual products ordered by the customer.
- **How I fixed it:** With debugging assistance, I corrected the template to use `order["items"]`. A regression test was also added to check that actual product descriptions appeared in the rendered page.

This issue showed me that passing automated tests does not necessarily mean that everything displayed in the interface is correct.

### Mistake 2: Promotional questions failed to retrieve relevant information

- **What the AI did:** The BM25 retrieval implementation relied primarily on matching words between the question and the knowledge base. It did not adequately account for common promotional terms such as coupon and discount.
- **How I caught it:** While testing Brew Buddy through the browser, I asked ordinary questions about coupons and discount codes. The chatbot struggled to answer them even though the relevant promotional information was already present in `kb-012`. I requested a retrieval-level investigation to understand why.
- **How I fixed it:** I approved a controlled vocabulary expansion that normalizes common promotional terms and adds related retrieval words such as code, offer and off. This affects retrieval only and preserves the original question for response generation. Local diagnostics confirmed that the previously missed promotional queries retrieved `kb-012`.

The change was enabled only for live V2 requests. The recorded evaluation results were preserved, and the improvement was not presented as a new benchmark result.

### Mistake 3: Incomplete conversational context

- **What the AI did:** The initial conversational context implementation used a short topic cue to retrieve relevant knowledge-base entries for follow-up questions. However, it did not provide the model with enough information about the previous exchange to understand what the user was referring to.
- **How I caught it:** During browser testing, I asked how to prepare cold brew and then followed up with questions such as "What if I want it before that?" and "Can I make it in two hours?" The chatbot still struggled to understand the reference to the previously mentioned preparation time, even after conversational context had been implemented.
- **How I fixed it:** I requested an investigation instead of simply increasing the amount of context. The investigation showed that the relevant knowledge-base entry was being retrieved, but the response-generation prompt lacked the previous exchange. I approved a revised approach that separates retrieval cues from generation history and includes up to two relevant exchanges within a 1,200-character limit.

The revised implementation preserves the original question, treats previous responses as untrusted conversational context and retains the existing safety and routing rules. Automated regression tests verified the revised prompt construction without additional API calls.

## One decision I made against the AI's suggestion

- **What the AI suggested:** During the promotional retrieval improvement, Codex suggested making query expansion optional, with the possibility of exposing it as a separate option in the web interface.
- **What I did instead:** I decided not to introduce another customer-facing toggle. Promotional vocabulary expansion was enabled internally for live V2 requests while keeping the existing evaluation behaviour unchanged.
- **Why:** Customers should not need to understand or configure retrieval techniques to ask ordinary questions about discounts or coupons. I wanted the interface to remain simple while keeping the retrieval improvement controlled and preserving the recorded benchmarks.

## Development records

Selected AI development transcripts are available in [`ai-logs/`](ai-logs/). They contain implementation discussions, review feedback, corrections and verification results.

These are curated excerpts rather than complete raw conversations. Confidential information, unnecessary tool output and unrelated material have been omitted or redacted. ChatGPT was also used throughout development, but its available conversation export was incomplete and has not been reconstructed.

The recorded evaluation results and scalability measurements were preserved during the final documentation and interface improvements.
