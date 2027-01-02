# Frozen delivery evaluation

An independent AI evaluator prepared these fictional inputs and answers from the [existing cost contract](../../docs/full-bill.md), earlier public examples, [Microsoft's manifest example](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-improved-exports#file-partitioning-for-large-datasets) and [AWS report version conventions](https://docs.aws.amazon.com/cur/latest/userguide/understanding-report-versions.html). The evaluator did not inspect the new reader or score it. No live account, customer data, genuine provider file or participant study is represented.

Run `python -m evaluation.files97.panel` from the repository root. Compare its output to `SHA256` before scoring. The digest covers length-prefixed IDs, sorted JSON answers, file counts and ordered filename and byte pairs. The reference environment used CPython 3.13.2 and zlib 1.2.12. If a compressor change alters the bytes, check the environment before scoring. Preserve the original digest and first score. Subsequent runs are regression checks.

## Fixed denominators

| Scope | Eligible for independent comparison | Report only | Must hold | Total |
|---|---:|---:|---:|---:|
| Azure MCA | 240 | 120 | 504 | 864 |
| AWS legacy CUR | 200 | 160 | 504 | 864 |
| Both | 440 | 280 | 1,008 | 1,728 |

Every submission is byte-distinct. Eight calendar months include both February lengths and year rollover. Each provider has nine financial schedules in each month, delivered as CSV, GZIP, ZIP, a GZIP manifest set and a second manifest set (plain Azure CSV or zipped AWS CSV). All 720 eligible cases count toward supported import success. The 288 eligible manifest deliveries contain two through five parts. These controlled variations are correlated. Their frequency says nothing about market prevalence.

Each `cases()` item contains an ID, ordered filename-to-bytes dictionary and either a required hold (`None`) or required result. Integer trillionths times planned event counts determine expected USD before serialization. An independent check reread the eligible files to verify counts and signed sums. Grade provider, row count, exact total, direct AI, infrastructure (`other`), unclassified (`unknown`), separate postings (`exception`) and comparison eligibility. An eligible scope still needs independent invoice evidence. A manifest can account for listed parts without proving origin, latest version or completeness of all provider usage. Single files carry no partition completeness guarantee.

- Baseline and correction share identity and schedule, with a USD 0.125 difference on the final AI day. Other schedules cover infrastructure alone, ambiguous AI-like products, separate accounts with equal and zero rates, intermittent usage, midmonth rollout, high precision, refunds and AWS credits. Pricing text in metadata cannot turn unrelated usage into AI.
- 320 financial holds vary conflicting accounts and invoices, ambiguous or missing amounts, adjustments, unrecognized financial fields, incompatible periods and currencies, missing identifiers and repeated charges. The 608 delivery holds cover missing, repeated, malformed, extra and mismatched manifest components and mixed revisions. Another 80 archive holds cover extra members, nesting and incomplete streams.
- Count every rejected eligible case as a false rejection and every ingested hold as a false acceptance. Also report incorrect interpretations of eligible files separately. A failure to return a result due to an exception or timeout is a failure, never a correct hold.

Measure original-file compatibility, invoice pairing, revision history, large loads, browser completion and operational recovery separately. This panel tests accounting and file grouping within one submission. It cannot verify those other outcomes or prove row-level classification accuracy from totals alone.
