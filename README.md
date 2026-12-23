# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/mark.svg"><img src="web/mark.svg" width="28" alt=""></picture> yawn.spend

After we rolled out ChatGPT across the company, the first sign we’d gone over budget was an overage notice at the end of the billing cycle.

By then, it was too late.

We built **yawn.spend** to see where our AI budget goes, forecast the bill and decide when to act.

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: no-preference)" srcset="docs/readme/mobile.webp">
  <source media="(prefers-reduced-motion: no-preference)" srcset="docs/readme/desktop.webp">
  <source media="(max-width: 700px)" srcset="public/mobile.webp">
  <img src="public/desktop.webp" width="100%" alt="Aster Studio, a fictional company, traces a $64,000 increase to provider charges and tests whether its plan covers 900 agent tasks a day.">
</picture>

[Aster Studio · 58s MP4](public/desktop.mp4) · [Mobile MP4](public/mobile.mp4) · [Read the walkthrough](docs/walkthrough.md)

## Where did the money go?

Compare two billing exports by provider and date. Trace a change to the original spreadsheet rows and download a brief for finance.

At Aster Studio, charges from one provider rose **$78,000**. Two others fell by **$14,000** combined. That accounts for the **$64,000** increase. To find out why, check usage and rates.

## Will we go over budget?

Use daily credit totals to forecast when you’ll run out. Test how many more tasks your agents can handle within the plan and what extra work could cost. You decide what to change. The forecast doesn’t enforce a spending limit.

## Try it locally

Run a fictional forecast with Python 3.10 or later. No account, API key or packages required.

```sh
git clone --depth 1 https://github.com/benhandy/yawn.spend.git
cd yawn.spend
python3 forecast.py --demo
```

The average so far fits the plan. At the pace of the last seven days, the team would exceed its allowance on **April 27**.

[Try the interactive forecast](docs/guide.md#open-the-local-dashboard) · [Run the workspace shown above](docs/business.md#start-on-a-trusted-single-user-machine)

## Your data

The offline tools process files on your computer. Use de-identified exports on a trusted machine. Saved reports and downloads can remain on disk. The separate team workspace is for fictional data only.

[Product guide](docs/guide.md) · [Supported files](docs/workspace.md#choose-the-evidence-you-have) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
