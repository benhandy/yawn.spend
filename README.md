# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/mark.svg"><img src="web/mark.svg" width="28" alt=""></picture> yawn.spend

We rolled out ChatGPT across our company. We found out we’d gone over budget when the end-of-cycle notice arrived.

We built **yawn.spend** to see where our AI budget goes and forecast the bill while there’s still time to act.

[Try the forecast](#try-the-forecast) · [Run a fictional bill review](docs/business.md#start-on-a-trusted-single-user-machine)

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: no-preference)" srcset="docs/readme/mobile.webp">
  <source media="(prefers-reduced-motion: no-preference)" srcset="docs/readme/desktop.webp">
  <source media="(max-width: 700px)" srcset="public/mobile.webp">
  <img src="public/desktop.webp" width="100%" alt="Aster Studio, a fictional company, traces a $64,000 increase to provider charges and tests whether its plan covers 900 agent tasks a day.">
</picture>

[Read the walkthrough](docs/walkthrough.md) · Download the 58s demo for [desktop](public/desktop.mp4?raw=true) or [mobile](public/mobile.mp4?raw=true)

## Where did the money go?

Compare two billing exports by provider and date. Trace a change to the original spreadsheet rows and download a brief for finance.

At Aster Studio, charges from one provider rose **$78,000**. Two others fell by **$14,000** combined. That accounts for the **$64,000** increase. To find out why, check usage and rates.

## Will we go over budget?

Use daily credit totals to forecast when you’ll run out. With a task log, [test how many more agent tasks fit your plan](docs/agent-capacity.md) and what extra work could cost. You decide what to change. The forecast doesn’t enforce a spending limit.

## Try the forecast

Run a separate example in your terminal with Python 3.10 or later. No account, API key or extra packages required.

```sh
git clone --depth 1 https://github.com/benhandy/yawn.spend.git
cd yawn.spend
python3 forecast.py --demo
```

The average so far fits the plan. At the pace of the last seven days, the team would exceed its allowance on **April 27**.

[Try the interactive forecast](docs/guide.md#open-the-local-dashboard) to see how long the team can wait to act.

## Your data

The offline tools process files on your computer. Use de-identified exports on a trusted machine. Saved reports and downloads can remain on disk. The [team workspace in the recording](docs/business.md) is for fictional data only.

[Product guide](docs/guide.md) · [Supported files](docs/workspace.md#choose-the-evidence-you-have) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
