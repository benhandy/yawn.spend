# Independent monthly review panel

Frozen before scoring against the new review. Fictional AI-authored examples, based on the public rules in docs/full-bill.md and docs/deliveries.md at a00c3e8. Only heading lists and the two older synthetic JSON shapes are reused. No application imports or observed product output supplied the answers.

From the checkout, run `python3 -m evaluation.review98.panel | diff - evaluation/review98/SHA256`. The digest covers each case name, both CSVs, invoice and sorted JSON answer, in order, each prefixed with its 8-byte big-endian length. Absent inputs have length zero. Preserve this panel and record first scores separately from reruns.

`cases()` yields name, current CSV, optional previous CSV, optional invoice JSON and answer. Inputs are bytes. The 62 cases include 26 accepted reviews, 20 valid reports with an invoice hold and 16 report holds. A hold means no partial result. A missing change or difference means withhold that statement. All money fields are exact USD strings or absent (None). Row 1 is the heading. AI references include explicitly observed zeros.

## Answer key and language checks

- April has 30 triples of USD 2 infrastructure, 10 direct usage and 3 unknown. Verify 60 + 300 + 90 = 450, every source record once and direct rows 3, 6, …, 90 before reordering. A plausible product name alone cannot establish direct AI use. No labeled rows differs from measured zero.
- March has 31 triples of 12, 8 and 3. Direct spending rises by 52 while the submitted total falls by 263. With the same April unit charges in March the direct total falls by 10 solely in the arithmetic of the longer prior period. Do not describe this as a cheaper rate or realized savings. With incomplete, different or nonadjacent scope, withhold the change.
- For a matching invoice, 450 before tax plus 37 tax gives 487. The comparison is pretax less submitted. A 413 pretax control has a gross amount of 450 but a difference of −37. A residual does not establish an error or its cause. Agreement does not prove authenticity, payment or completeness.
- Preserve separate postings even when +6 tax, −4.25 refund and −1.75 credit cancel exactly. Never use the net to infer ordinary usage or invoice eligibility. Unsupported cost basis, ambiguous repeats, conflicting identifiers and wrong currency must stay held at the relevant boundary.
- Inspect statements, export and evidence against these answers, including revision, row and amount. Reject causal claims, savings, personal attribution, provider enforcement or a current forecast inferred solely from these files.

This byte-level exercise cannot test missing manifest parts, superseded saved revisions, stale forecasts or permissions. Use delivery and persisted workspace checks separately. It provides no original provider or customer compatibility evidence.

Run `python -m evaluation.review98.verify`. Initial comparison scored 46/62.
All 16 rejected files returned the expected hold, but the scorer omitted the
empty list of references on rejection. Explicitly return an empty list on this
path. No application, fixture, tolerance or answer-key change. Rerun 62/62.
