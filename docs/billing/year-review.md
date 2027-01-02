# A year of AI spend

Run the commands in this guide from `yawn/`.

From **Review desk → Year in review**, choose a provider and the last month. Each row opens the matching close and the right column links its source revision. The teal bars show months below the owner target and amber indicates spending above it. Text reports the exact amount. Click **Since the original closes** after reissue to see which decisions changed. These figures have no payment or savings authority.

A year requires twelve consecutive closed months for the same provider, billing identity, cost basis, service and meter scope, with identified direct AI charges and checked issue text. AWS also requires an explicit invoicing entity on the export matching the invoice. A missing or disputed month withholds the aggregate. A changed set of accounts, services or meters blocks a like-for-like year. If any owner target is absent, withhold the annual variance. Targets do not set a spending cap. A revision never adds another month. The twelve initial closes and their corrections are separate decisions.

Owners can save a sensitive, timestamped JSON snapshot. This is a derived view, not a new signoff. Match each decision to the close receipt, the referenced text digest and the [monthly records archive](period-close.md). Recheck current status at the desk. The snapshot is a local copy and cannot recall an earlier download. Use the [supplier check](supplier-cycle.md) for source custody. Reviewer access to the page does not grant an export.

## Exercise with fictional records only

Start a separate fresh disposable demo as described in [demo setup](../demo.md). Use the locked verification dependencies in the workflow, including Playwright, axe-core and the chosen browser. Set DEMO to the loopback address ending in /demo/. Use an empty scratch directory outside the source tree.

```sh
umask 077
run=$(mktemp -d)
python3 -m evaluation.year_close.fixtures "$run/controls"
node enterprise/month_end.cjs "$DEMO" "$run/controls" "$run/receipts" chromium year
python3 -m evaluation.year_close.verify "$run/controls" "$run/receipts"
```

Use another fresh demo for each engine. For an open April request use year-seed in place of year. Only the full year run emits the final archive. The independent verifier checks this particular synthetic exercise. Do not pass untrusted archives to a test helper.

The expected initial year has USD 1,605,050 direct AI, 1,712,250 recorded and 136,980 tax. A January invoice revision increases tax by 125 and returns January and February. The April correction moves 1,500 out of direct AI, returning April and May. The pretax total stays fixed. The final direct amount exceeds owner targets by 4,650. The twelve original texts are still available. These generated source files have no externally verified supplier.
