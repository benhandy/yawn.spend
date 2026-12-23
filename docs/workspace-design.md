# The private workspace

Use the [local setup](enterprise-release.md) with fictional data. The public hero and offline pilot have their own contracts. Enterprise templates take precedence only under the enterprise Django settings.

## Review a bill

Sign in, open or create a business, then choose **Spending**. The business, workspace number and role identify the active account. **Workspaces** switches businesses. Owners can manage access in **Team** or rehearse the separate **Pilot** feed. Reviewers can inspect saved evidence and see a shared capacity plan. The owner controls brief downloads.

1. Use **Download Aster’s first CSV** in an empty workspace and open **Download fictional exports** for the next two [Aster bills](../examples/enterprise-v1/README.md). **Explore a worked example** opens a separate read-only review without importing anything. The original small example remains available at `/practice/original/` after signing in as an owner.
2. Preview the first CSV. Check source rows and confirm scope before saving. A missing printed total leaves the arithmetic unverified. When replacing a period, read the warning about lost evidence and follow-ups. A held upload leaves saved periods alone. For a missing day or conflicting total, check the ledger and use **Choose the corrected file** to start a fresh preview. Leave the period unresolved when records are incomplete.
3. Add the second workbook. The first finding, period totals and provider table explain the net movement. **Trace the figures** goes to the matched charges when available. Expand the original rows to audit the printed totals. The numbers cannot establish cause, payment, ownership or savings.
4. Download the brief for the displayed revisions. The key by the download identifies the first provider and any matched source rows. Numbers are local to each review and can change with another pair. A successful cross-check identifies the selected provider’s number, including ties. Ask a reviewer to cross-check the provider change. Use **Plan follow-up** to record a question, then add the third CSV to inspect the subsequent period. Open **Saved periods** to revisit a single bill or choose another pair.
5. **Agent capacity** uses a separate allowance and log of comparable tasks. The comparison links to a clearly labelled fictional exercise after the evidence. Use the navigation to reopen a saved plan. A scenario can inform a workload decision. It cannot identify what caused a bill to change.

## Design rules

- Keep one dark next action for each task. Secondary actions use text, with native links for navigation and buttons for state changes. File preparation, storage, sample files and historical imports use keyboard-accessible disclosures. Keep checks, warnings, cancellation and irreversible confirmations visible.
- Use Inter on warm paper with the original black mark. The shared pilot stylesheet supplies the typeface, palette, focus outlines and form controls. Enterprise-specific changes live in `enterprise/history.css`. Use an 8px base for spacing with 4px half steps, a 1180px maximum measure and two equal columns. At 850px and below the mobile layout follows the reading order. Keep the session controls separate from the workspace destinations.
- Give each page one heading. Use tabular digits, right-aligned amounts and visible units. Group thousands in summaries and omit only redundant .00 on four or more whole digits. Signed amounts retain their sign. Source tables and downloaded figures keep the original engine precision. Never convert an amount through a binary float.
- The optional matched pair comes from the existing financial engine’s chosen comparison. Show the excerpt only when exactly one row on each side supports it. When several postings make up a day, show the original explanation with the complete evidence instead. Preserve the distinction between an absent provider and a confirmed zero.
- Browser checks are advisory. Keep failed checks near the selected file with a route to correction. Pending imports can be reopened from **Recent imports** within the confirmation window. Do not replace accessible notices with colour alone.

## Checks for future changes

Run the [enterprise verification script](../enterprise/verify.sh) from a clean disposable environment. The original review, revised Aster sample, matched dates, split postings and precision checks live in [first review](../enterprise/test_first_review.py), [period tests](../enterprise/test_periods.py) and [brief handoff](../enterprise/test_spend_handoff.py). Inspect desktop and mobile captures of the empty, preview, comparison and expanded evidence states. Check keyboard focus through the file shortcut, role restrictions, long labels, 200% text, reduced motion and all required confirmations. Recheck film framing whenever the workspace changes. Scripted walkthroughs and axe scans cannot establish usability with customers or full accessibility conformance.
