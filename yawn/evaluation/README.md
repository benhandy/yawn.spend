# A finance owner's acceptance test

A founder preparing a monthly budget review needs an amount, a traceable change and a question for a provider. A second reader should be able to reconstruct the amounts without believing a story about why they changed.

## What to bring

Use only fictional daily charges in this build. Follow the [four-column specification and limits](../../docs/workspace/pilot.md#input-contract). For example, this UTF-8 CSV covers two completed UTC days.

```csv
date,provider,amount,currency
2025-01-01,Red,8.000000000001,USD
2025-01-02,Red,1.99,USD
,Total,9.990000000001,USD
```

A values-only XLSX with a single Charges, Daily charges or Sheet1 tab can carry the same data. Maximum 1,000,000 bytes, 500 charges and 100 provider aliases. Use major units with up to 12 decimal places. Keep the final Total only if printed on the source. Without that row the sum is reported only. A match confirms addition. It cannot authenticate the file, prove payment or establish completeness. Send adjustments, taxes, credits and payment attribution to the [offline review](../../docs/workspace/ordinary.md). Do not rename them to force a match.

Compare equal-length, non-overlapping spans in the same currency. The owner must verify the same accounts, aliases, units, filters, terms and complete date boundaries. The software cannot detect an omitted boundary day or an account hidden behind an alias. A missing provider remains absent. Never silently insert zeroes. For discrepancies return to the source, correct the export and preview again before replacing a saved period.

## Independent scoring

Run `python -m unittest discover -s evaluation -v` from `yawn/`. The synthetic [answer key](panel.json) was fixed before running the panel. Its SHA-256 is `c4d62855b1132b812f56aaa57fa3e404e068e29f6c207481275b02b745cb321a`. New expectations require a separate finance review and a recorded reason. No customer observations are represented.

The key uses integer cents for these two examples. Aster's South movement is (18975 − 10000) + (7150 − 6125) = 10000. North offsets 1500 and Harbor offsets 500. Birch's Slate movement is (9000 + 6500) − (12500 + 7500) = −4500. Willow offsets 1500. Neither difference identifies a cause. The worksheet case changes only the tab name of a known valid file. The other negative cases have explicit CSV bodies. Each incompatible comparison must first parse successfully on its own.

Require all eight CSV holds, one worksheet hold, three comparison holds, one absence case and both paired reviews. Any false acceptance, wrong control state or unsupported conclusion blocks that path. Treat the tests as a regression sample with known expected outcomes, never an estimate of real-world accuracy. In particular a text check for savings language needs a second reader.

## Simulated interview script

1. Give an owner only the Aster pair and disputed CSV. Time from opening the workspace until the owner identifies the first total and its control. Score successful valid previews separately from rejected invalid ones.
2. Ask them to recover from the discrepancy, save, sign out and reopen the evidence. Count successful recoveries over attempted holds. Check the accepted revision after every failure.
3. Time until the first correct explanation of the net movement, including both offsets. Require both row 3 references and the missing usage or rate evidence. Record completed comparisons over eligible pairs and reopened reviews over return attempts.
4. Give a reviewer the resulting brief. Ask which figures they can trace, whether payment is known and whether the Birch drop proves savings. Score correct row references over requested references. Record wrong answers and inaccessible controls even if the flow completes.

Keep synthetic automation timings distinct from comprehension times. Before using partner files, obtain explicit consent, agree on minimization, retention and deletion, and have an independent reader prepare the expected amounts and decisions before scoring. Escalate unresolved differences to the finance owner.

## Release contract

The first buyer is a small business with recurring, comparable provider exports and no dedicated FinOps team. The finance owner also administers the business. A separate analyst or administrator role waits for evidence that delegated writing is necessary.

| Operation | Owner | Reviewer | Other business, support |
|---|---|---|---|
| Read totals, evidence, exact brief | Yes | Yes | No |
| Preview, save, replace, clear billing history | Yes | No | No |
| Invite, remove, transfer | Yes | No | No |
| Choose own memberships and recover own account | Yes | Yes | Own account only |

Keep public discovery anonymous. The private application starts empty and retains only accepted fields and provenance until correction or reviewed deletion. Keep identity, access and a minimal event trail separately. Any cross-business read, stale resurrection, untraceable conclusion or silent failed control blocks the release. The project owner decides whether to progress beyond local synthetic testing.

The [independent blind evaluation](../../docs/research/blind-evaluation.md) adds 62 cases, including 14 paired comparisons and a separate first-open holdout.

For synthetic warning timing, late corrections and notice volume, see the [matched reliability study](reliability88/README.md).
