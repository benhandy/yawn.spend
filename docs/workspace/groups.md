# Check more than one repeated charge

Run the commands in this guide from `yawn/`.

The [single-pair workflow](source-review.md) still applies when just two rows match. For multiple groups or three or more copies, both the original and replacement exports must supply a matching printed Total. Use fictional data in the local workspace.

1. Save the [baseline](../../yawn/evaluation/groups/baseline.csv). Upload the [held bill](../../yawn/evaluation/groups/ambiguous.csv).
2. Review the [fictional source references](../../yawn/evaluation/groups/README.md) outside the application. Count distinct postings within each group. The counts are 1 for Pine, 2 for Oak and 2 for Ash. Never infer the counts from the total. Leave the entire check unresolved if any source reference is unclear.
3. Confirm the counts and try the [wrong file](../../yawn/evaluation/groups/wrong.csv). Although its printed total matches, an unrelated charge moved. Return to the original check. Request the [corrected source](../../yawn/evaluation/groups/corrected.csv), confirm the decisions again, then inspect the preview before saving.
4. The earlier USD 60 bill becomes USD 66. Ash increased by 8 while Pine decreased by 2. Open the evidence and check all three mappings. The brief records the owner's counts and original and current row numbers. It cannot authenticate the ledger or establish why usage changed.

## Boundaries

Each group contains 2–9 equal positive charges with matching date, currency and alias. The local worksheet accepts up to eight groups. It preserves the order of groups in the scoped hold and stores one count per group in the existing temporary choice field. The service checks all decisions together. Each retained group must match its own row in the new export at exactly the original amount times the confirmed count. Every unrelated row must remain unchanged, allowing reordering and decimal padding. Controls must agree exactly. Zero amounts, excessive groups and impossible one-to-one mappings require separate source investigation. No partial acceptance, automatic editing or choice inferred from the control is possible.

The temporary encrypted case contains the group values, source coordinates, control amount and a fingerprint of unrelated rows. It follows the same expiry, access and purge rules as a single-pair check. The accepted revision stores only the prior format, row mappings and owner counts in addition to ordinary accepted evidence. Audit action repeat.groups marks a grouped decision. Use a compatible renderer for retained decisions. A legacy single-pair renderer cannot interpret grouped citations.

Run `python -m unittest evaluation.groups.test_controls` for the sealed fixture checks and `python -m enterprise test enterprise.test_multigroup enterprise.test_duplicates` against disposable PostgreSQL for the application checks.
