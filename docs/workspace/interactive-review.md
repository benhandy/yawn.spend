# Review a bill in your browser

Run the commands in this guide from `yawn/`.

Open the generated **yawn-spend.html** directly in a browser. No server, account or network is required. For the homepage and recording use the [static profile](../site/demo-release.md). To build just the file from a checkout, run `python3 -m public.portable` and open `reports/yawn-spend.html`. Do not host the portable file as the site.

## Present one decision

1. Start with the February and March bills. Use **File totals [1]** to check the exports. Open **See providers**. South accounts for the increase. The other providers offset some of it.
2. Choose **See dates**. Compare the actual charges on **17 Mar [3]**. The bill shows a difference. Only a usage log and the agreed unit rate can resolve the question.
3. Return to the review and open the brief. It asks for dated evidence. Expand **Source records** for the references. The download and printout include those records. A01–A03 stay fixed across the fictional bills even if their order changes.
4. On return, choose **Mar → Apr**. The bill fell. Whether any action saved money remains open.

## Use only the relevant follow-up

Choose **Invoice check** when a reviewer needs to challenge a charge. For a workload decision choose **Agent capacity**. Choose **Try 900** to test the proposed daily volume, then **750 · Fits** for the highest tested pace within the allowance. These are separate examples with separate scopes. No provider setting changes.

Credit and capacity forecasts enter the brief only when selected. A shared link retains the comparison and step. Scenario changes stay in the current page. Reset closes the evidence and restores initial assumptions. Downloads remain on disk.

## Implementation and checks

The static build reads only fixed fixtures. The importer validates the bills and holds a deliberately modified copy. The existing planner computes nine rates and sixteen delays. The team calculator supplies 21 workload projections. JavaScript selects formatted results and chart paths. No browser pricing, uploads, tracking or account connections. A script failure leaves native evidence, the baseline projection and named static reports available. The bundled plan assumes a minimum workload of 360 credits a day. It cannot enforce a cap or send an alert.

Run the following with the [browser prerequisites](../home-film.md).

```sh
python3 -m unittest public.test_build public.test_pairs public.test_demand public.test_pace public.test_portable
python3 -m public.portable
node public/interactive.cjs
python3 -m public.rehearse
```

Set ENGINE to firefox or webkit for the interactive check. Pass a loopback review URL to exercise the served version. The offline ceiling is 230,000 bytes. The public first-load budget remains 320,000 bytes before video. Test copies and archives stay outside Git. Follow the [existing launch gates and rollback procedure](../site/demo-release.md).
