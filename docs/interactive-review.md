# What should we change before the bill closes?

Baseline 893d0ff. This is an engineering assessment using fictional records.

* Founders and CFOs can already see a $64,000 increase. They need to know whether waiting another week will cost money. Surface the existing credit planner next to the review, with a separate contract and date. There is no invoice budget in the three exports.
* Controllers can trace March to rows. Give the third bill the same treatment and let them see why even a cent can stop acceptance.
* Administrators and IT can identify the day to investigate. Procurement still needs dated usage and contract rates to distinguish price from volume. Preserve that uncertainty in the export.
* Operations can estimate credit demand but can easily mistake supported tasks for requested tasks. Show the difference in both planners.
* Engineering and security reviewers need a portable example with a closed inventory. A public review cannot prove identity, tenant controls or delivery of alerts.

Prioritize these decisions over adding more destinations. A visitor should be able to compare any two bills, test a delayed intervention, change task volume and take away the selected numbers without uploading anything. Keep the full team workflow separate.

## Run a two-minute review

Open the generated **yawn-spend.html** directly in a browser. No server, account or network is required. For the homepage and recording use the [static profile](demo-release.md). To build just the file from a checkout, run `python3 -m public.portable` and open `reports/yawn-spend.html`. Do not host the portable file as the site.

1. Open South. The two Tuesday charges on row 50 differ by $18,000. They explain part of the $78,000 change. Ask for dated usage and contract rates.
2. Switch to Mar → Apr. The $21,000 decrease leaves the third bill $43,000 above February. Check Feb → Apr. Open the one-cent question to see why a changed total would block a replacement.
3. Choose Forecast. The separate April 2025 plan has 6,400 credits left for 16 days. At 520 per day the first excess occurs on 27 April. Compare **400 today** with **400 in a week**. Waiting uses an extra 840 credits at $0.06 each.
4. Choose Agent tasks and **Try +50%**. The separate 2026 workload needs 10,800 tasks. Only 9,200 fit. Check the task log, then test +25%.
5. Download or print the brief. Codes A01–A03 stay fixed across fictional reports even when contribution order changes. Reset closes evidence and restores initial assumptions. Downloads remain on disk. Comparison links retain the pair, not scenario settings. A new browser session starts with the default scenarios.

## Implementation and checks

The static build reads only fixed fixtures. The importer validates the bills and holds a deliberately modified copy. The existing planner computes nine rates and sixteen delays. The team calculator supplies 21 workload projections. JavaScript selects formatted results and chart paths. No browser pricing, uploads, tracking or account connections. A script failure leaves native evidence, the baseline projection and named static reports available. The bundled plan assumes a minimum workload of 360 credits a day. It cannot enforce a cap or send an alert.

Run the following with the [browser prerequisites](home-film.md).

```sh
python3 -m unittest public.test_build public.test_pairs public.test_demand public.test_pace public.test_portable
python3 -m public.portable
node public/interactive.cjs
python3 -m public.rehearse
```

Set ENGINE to firefox or webkit for the interactive check. Pass a loopback review URL to exercise the served version. The offline ceiling is 230,000 bytes. The public first-load budget remains 320,000 bytes before video. Test copies and archives stay outside Git. Follow the [existing launch gates and rollback procedure](demo-release.md).
