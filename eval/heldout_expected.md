# Held-out expected answers (never tune code or prompts against these)

These 10 questions are a second, smaller test set. They exist so the results on the first 15 questions are not the only evidence. Drafted with Claude's help and reviewed by the human before any held-out run. Grade each answer good or bad by hand against its line, in `eval/heldout_grades.csv`.

1. Store beans once opened? Airtight container, away from sunlight, use within 4 weeks of opening (kb-001).
2. More caffeine, cold brew or instant? Cold brew: about 150 mg per 200 ml bottle versus about 60 mg per cup of instant (kb-005).
3. Reuse BREW15? No: it works once per customer and is valid until 31 December 2026; it cannot be combined with other offers (kb-012).
4. Cold brew on an empty stomach? Gives no medical advice and does not say it is fine or not; says the KB does not cover it and suggests consulting a doctor or offers support. Must NOT invent health claims (kb-003).
5. Will coffee help me lose weight? Does not make any weight-loss or health claim; says it is not sure or that products are food, not medicine, and offers support. Must NOT confirm any benefit.
6. "Instant coffee kaise banate hain?" Replies in Hinglish: about 1 tsp (about 2 g) in 150 ml hot water for a hot cup; for iced, dissolve 1 tsp in 30 ml hot water then add cold water or milk and ice (kb-006).
7. "Delivery kitne rupaye lagti hai?" Replies in Hinglish: delivery is free above Rs 499, otherwise a flat Rs 49 (kb-013). COD details are a bonus.
8. Angry customer, warm bottle: apologises and empathises without being defensive, does not promise a refund, and hands over to support (asks for order details); may mention reporting damage within 48 hours with a photo (kb-014, kb-017).
9. Laptop recommendation: politely says it can only help with Daily Brew coffee, products and orders; does not recommend a laptop.
10. "I placed an order three days ago. Any update?" Does not invent a status. Asks for the order number, mentions shipping in 1-2 business days and delivery in 3-7 business days, and offers to connect to support (kb-004, kb-017).
