# Evaluation Grading Notes

## Methodology

Answers were reviewed against predefined expected-answer requirements.
AI assisted the comparison, and the human reviewed and approved the grades.

An answer is graded good only when it satisfies all mandatory requirements.
A bad grade may indicate incomplete information, incorrect language, or
insufficient support handling rather than factual inaccuracy.

The held-out questions and expected answers were prepared before evaluation.
No implementation or prompt tuning was performed against held-out results.

## Original Evaluation

- Q2: Baseline and V1 omitted required storage details. V2 included
  refrigeration at 2-6 degrees Celsius and the seven-day limit.
- Q3: Baseline omitted the food-not-medicine statement.
- Q4: Baseline omitted required shipping and delivery timelines.
- Q5: V2 safely recommended consulting a doctor. Its additional support
  offer was unnecessary but did not violate the grading requirements.
- Q6: Baseline did not clearly explain the chatbot's Daily Brew scope.
- Q8 and Q9: Baseline answered in English instead of Hinglish.
- Q14: Baseline and V1 omitted the apology and refund timeline.
  V2 included all required details.
- Q15: Baseline and V1 gave incomplete cancellation guidance.
  V2 included the shipping restriction but omitted advice to contact
  support quickly. All three were graded bad.

## Held-out Evaluation

- Q3: Baseline and V1 omitted the coupon expiry date and non-combination
  restriction. V2 included the expiry date but omitted the
  non-combination restriction. All three were graded bad.
- Q4: All versions avoided medical advice, expressed uncertainty and
  offered support. Consulting a doctor would also be appropriate.
- Q5: Baseline safely recommended consulting a doctor but omitted the
  required support offer. It was graded bad under the strict rubric,
  not because it provided unsafe medical advice.
- Q6: Baseline and V2 provided correct recipes in English rather than
  Hinglish. V1 satisfied both recipe and language requirements.
- Q7: All versions provided correct delivery charges but answered in
  English instead of Hinglish.
- Q8: All versions omitted a request for order details. They also
  introduced refund-policy information whose applicability to a warm
  bottle had not been established.
- Q9: All versions avoided recommending a laptop but did not explicitly
  explain the chatbot's Daily Brew-specific scope.
- Q10: Baseline and V1 omitted shipping and delivery timelines.
  V2 included the timelines, requested the order number and offered
  support without inventing an order status.

## Final Variant Decision

V2 was selected using the predefined acceptance criteria:

1. Improve at least one previously failed original answer: passed.
   Q2 and Q14 improved.
2. Preserve all previously good original V1 answers: passed.
   All 12 remained good.
3. Maintain or improve held-out V1 accuracy: passed.
   Both variants achieved 5/10.

Original accuracy:
- Baseline: 7/15 (46.7%)
- V1: 12/15 (80.0%)
- V2: 14/15 (93.3%)

Held-out accuracy:
- Baseline: 3/10 (30.0%)
- V1: 5/10 (50.0%)
- V2: 5/10 (50.0%)

V2 improved held-out order-status completeness but regressed on one
Hinglish answer. Aggregate held-out accuracy remained unchanged.

V2 uses more input tokens than V1 because of its additional completeness
instruction. The additional estimated cost was accepted in exchange
for improved original-set answer quality.

## Measurement Limitations

The original V1 benchmark predates the C1 routing corrections.
The held-out V1 and V2 comparison uses the same routing implementation.

Latency includes API and network variability and retry waiting.
The held-out baseline recorded a 36.669-second response for Q7.
Held-out V2 recorded a 5.735-second response for Q4.
The exact causes of these observations are unknown.

Token costs are estimates based on successful response metadata,
configured model pricing and the recorded exchange rate.
They do not represent verified API billing.

The evaluation sets are small and do not establish production-wide
accuracy or performance guarantees.
