# What changed on our cloud bill?

Run the commands in this guide from `yawn/`.

For a correction received after sharing May, follow [the issued brief exercise](issued-reviews.md). For a correction before closing May, use the steps below.

Run `python3 ../demo.py`. In **Cedar Research**, choose **Open monthly review**. The personal workspace is local and entirely fictional. Anyone on the machine can choose a role. Never load customer files.

1. Start **March baseline**. Confirm the scope and save. Under **New review** choose April. The two examples travel through the same isolated parser, preview and confirmation as selected files.
2. April’s three compressed parts report USD 189,000. The invoice says USD 196,240 before tax. The USD 7,240 gap needs investigation. Tax is another USD 15,699.20. Nothing here establishes an overcharge, outstanding balance, completeness or payment.
3. Open the month-to-month reference. March’s 31 × 4,000 became 15 × 5,500 plus 15 × 6,500 in April. Direct AI increased by 56,000. Infrastructure fell by 6,400 and unclassified costs fell by 100. The reported total rose by 49,500. Check SUB-16 quantity and unit price around April 16 before assigning a cause.
4. Select **AI vs Mar [3]**, switch to March in the evidence panel and press Escape. The first and last rows are shown up front. Expand the list to inspect the rest. Arrow keys inside the review, swipe or Next navigate chapters. Overview skips the tour. Print gives all chapters. Copying a review link grants no access. Sign out and choose **Review as read-only** to check the same sources.
5. In the fictional exercise the supplier issues a revised [control](../../yawn/evaluation/multi95/example/azure.json). Download the Azure invoice under **New review → Sample files and invoice correction**, then use **Correct invoice**. The new pretax control of 189,000 agrees. The earlier version remains in History. Never edit a source file to force agreement.
6. Save May to compare against revised April. The 31-day direct total is 186,500, up 6,500. Download the brief. The separate [daily monitor](../budget/budget-monitor.md) and [agent planner](../budget/agent-capacity.md) require their own inputs. Monthly costs never populate those tools.

For your own fictional exercises use [the delivery generator](deliveries.md). Select a closed-month report, all parts and the original manifest if split, and optionally one supported invoice API JSON or JSON.gz. Select up to 32 report parts plus their manifest and one invoice together in local mode. The local paired path requires JavaScript. The second source can also be added after saving. An unsupported invoice in a selection holds the entire preview. Check the export separately to preserve a reported observation. Partial PDFs, scanned images and account details inferred from amounts are never accepted controls. A selectable PDF can locate candidate lines only. Check the printed page and obtain a supported machine-readable document.

## Compatibility on this route

0 unavailable, 1 documented only, 2 tested with synthetic data, 3 observed on the pinned unmodified publisher example, 4 representative original-file workflow, 5 authorized customer evidence. Each number applies only to this route and that capability. Recognition of an unsupported shape is separate from validating invoice identity.

| Input | Recognize | Extract | Normalize | AI | Parts | Invoice ID | Reconcile | Forecast | Recurring | Narrative |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Azure MCA ActualCost with supported invoice |2|2|2|2|2|2|2|0|2|2|
| AWS finalized legacy CUR with supported summary |2|2|2|2|2|2|2|0|2|2|
| [AWS CUR 2.0 projected GZIP delivery](financial-intake.md) with supported summary |2|2|2|2|2|2|2|0|2|2|
| Microsoft EA ActualCost unit fixture |3|3|3|0|0|0|0|0|0|0|
| Microsoft Billing rebill example |0|0|0|0|0|0|0|0|0|0|
| OpenAI API, ChatGPT plans, Anthropic, GCP on this combined path |0|0|0|0|0|0|0|0|0|0|

There is **no verified matching original provider delivery and invoice**. Azure has the strongest public inputs we found. The [FinOps Toolkit assets](https://github.com/microsoft/finops-toolkit/tree/3c92cd11be4ae70d58646f7bd84a82f8f89c6cd6/src/powershell/Tests/Unit/assets) and [Billing 2024-04-01 invoice example](https://github.com/Azure/azure-rest-api-specs/blob/699b1cecd72ba8c3fb61586603b1225b0abfcb20/specification/billing/resource-manager/Microsoft.Billing/Billing/stable/2024-04-01/examples/invoicesGetByBillingAccount.json) were checked on 2026-12-25 UTC. Both repositories specify MIT. We use pinned public test assets for verification only and do not redistribute the documents. See [EA URLs and hashes](../../yawn/evaluation/files97/originals.py) and [invoice URL and hash](../../yawn/evaluation/review98/originals.py).

Before and after this change, the EA ActualCost example conserved all 11 rows across four accounts at USD 8.5450077867419368 including 3.25 in purchases. The amortized file held at a possible duplicate. There is no invoice ID or independently established cost basis. The September 2023 EA specimen cannot match the February 1–15, 2023 API example G123456789. The latter includes rebilling details. Its 33.99 subtotal plus 1 tax does not explain 7.53 total or 8.53 due under the supported model. Both the original wrapper and separately reserialized response body held. Neither was edited into agreement.

[Azure invoice access](https://learn.microsoft.com/en-us/azure/cost-management-billing/understand/download-azure-invoice), [AWS billing documents](https://docs.aws.amazon.com/awsaccountbilling/latest/aboutv2/getting-viewing-bill.html), [GCP cost table](https://docs.cloud.google.com/billing/docs/how-to/cost-table), [OpenAI API usage export](https://help.openai.com/en/articles/20001072-exporting-monthly-usage-details-from-the-api-usage-dashboard) and [Claude reporting](https://support.claude.com/en/articles/9534590-cost-and-usage-reporting-in-the-claude-console) inform the search. Documentation does not supply the missing pair. Keep the [other provider routes](provider-review.md) separate.

See [Azure file compatibility](azure-pair.md) for the six pinned invoice examples, hold recovery and exact quantity checks.

See [reading the review](../workspace/briefing.md) for the display rules and repeatable interface checks.

## Engineering contract

- `month_story.findings` consumes the existing classification and exact signed totals. Keyed findings determine the tour, overview, evidence filters and brief. Money stays in integer trillionths on supported profiles. Geometry and rounded percentages never control a decision. Two constant daily sequences need complete days, a single transition and at least three days each. A different price, model or workload cannot be inferred.
- Each saved monthly revision records its original prior key from now on. Default comparison uses the latest adjacent compatible revision. A changed baseline links back to the original. Older records lack original comparison metadata. Never backfill that history by guessing. A historical view cannot issue a new brief. A link pins the requested review, comparison and finding. If those controls no longer resolve, reopen History.
- Every evidence request repeats membership and workspace checks. The server resolves group keys against each revision separately. A hexadecimal bitmap locates contributing blocks of up to 250 rows. Older records fall back to sequential pages. No browser copy of the full ledger. Uploaded bytes are discarded. Keep original files for verification against filenames, member, local CSV row and SHA-256.
- Signed previews bind both sources, seat and generation. An invoice hold leaves the last accepted revision available. An explicitly confirmed correction can supersede a control. Replaying an older set of invoice totals after a reissue is held even if wrapped differently. An actual return to those terms needs independent review. Downloads recheck generation and the separate dated outlook. A stale or paused monitor cannot supply a current projection.
- No database migration beyond 0015. New keys are additive JSON. Quiesce writes and back up before rollback. Preserve current revisions for readback and replay deletion records after restoration. Old code cannot interpret new historical links. Session-bound previews expire across the change. No public assets change.

## Reproduce

Run the first two commands only to retrieve the pinned publisher specimens or read already cached copies. Use an empty disposable directory. All other financial replays are offline.

```sh
mkdir -p /tmp/yawn-specimens
python -m evaluation.files97.originals /tmp/yawn-specimens
python -m evaluation.review98.originals /tmp/yawn-specimens
python -m evaluation.review98.panel | diff - evaluation/review98/SHA256
python -m evaluation.review98.verify
(cd evaluation/review98/holdout && shasum -a 256 -c frozen.sha256)
PYTHONPATH=. python evaluation/review98/holdout/replay.py
```

The PostgreSQL tests exercise atomic pairing, superseded invoices, stale downloads, both periods, revoked reviewers and cross-workspace access. The offline demo gate exercises the full fictional journey and accessibility scans. Run `YAWN_SCALE_RESTORE=1 bash enterprise/rehearse.sh` with the repository's local verification prerequisites for the large restore exercise. See the [frozen rubric](../../yawn/evaluation/review98/rubric.md) and [simulated review](../../yawn/evaluation/review98/holdout/UX.md). No participant data or claims about time saved.
