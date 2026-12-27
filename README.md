# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/mark.svg"><img src="web/mark.svg" width="28" alt=""></picture> yawn.spend

We rolled out ChatGPT across our company. We found out we’d gone over budget when the end-of-cycle notice arrived.

We built **yawn.spend** to see where our AI budget goes and forecast the bill while there’s still time to act.

[Run the team demo](#run-the-demo) · Python 3.11–3.14 · Apple silicon or x86-64 Linux

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: no-preference)" srcset="docs/readme/mobile.webp">
  <source media="(prefers-reduced-motion: no-preference)" srcset="docs/readme/desktop.webp">
  <source media="(max-width: 700px)" srcset="public/mobile.webp">
  <img src="public/desktop.webp" width="100%" alt="Aster Studio, a fictional company, traces a $64,000 increase to provider charges and tests whether its plan covers 900 agent tasks a day.">
</picture>

[Read the walkthrough](docs/walkthrough.md) · 58s MP4 for [desktop](https://raw.githubusercontent.com/benhandy/yawn.spend/main/public/desktop.mp4) or [mobile](https://raw.githubusercontent.com/benhandy/yawn.spend/main/public/mobile.mp4)

## Where did the money go?

Compare two billing exports by provider and date. Trace a change to the original spreadsheet rows and download a brief for finance.

At Aster Studio, charges from one provider rose **$78,000**. Two others fell by **$14,000** combined. That accounts for the **$64,000** increase. To find out why, check usage and rates.

The next bill fell to **$291,000**. Open Aster Studio to see what changed.

## Will we go over budget?

Schedule a [local daily export](docs/budget-monitor.md#schedule-a-local-file) to see when spending or credit use could exceed your budget. Warnings appear in the workspace. With a task log, [estimate how many agent tasks fit your plan](docs/agent-capacity.md) and what extra work could cost. You decide what to change. The forecast doesn’t enforce a spending limit.

## Run the demo

Start with five fictional bills across two businesses. Fresh installs also include [Cedar’s two-cycle practice](docs/validation-guide.md). The first run needs internet access and Python with venv. The launcher sets up its own PostgreSQL. No Docker or account required.

```sh
git clone --depth 1 https://github.com/benhandy/yawn.spend.git
cd yawn.spend
python3 demo.py
```

For a [monthly cloud review](docs/monthly-review.md), choose **Cedar Research → Open monthly review**. Follow three fictional bills from source charges to an invoice gap and a corrected brief.
Choose **Compare bills** under Aster Studio. Select **Feb → Mar** to replay the $64,000 increase. Sign out to switch roles. Press Ctrl+C in the terminal to stop.

For a [three-bill review and overage forecast](docs/interactive-review.md) in your browser, run `python3 demo.py --tour` after cloning. For a quick terminal forecast, run `python3 forecast.py --demo`.

[Controlled local staging](docs/controlled-stage.md) · [Budget monitoring and warnings](docs/budget-monitor.md) · [Setup, supported systems and reset](docs/demo.md) · [Forecast guide](docs/guide.md#open-the-local-dashboard)

## Your data

The offline tools process files on your computer. Use de-identified exports on a trusted machine. Saved reports and downloads can remain on disk. The demo saves changes locally. Anyone on this computer can choose either role while it runs. Use fictional files only.

[Product guide](docs/guide.md) · [Supported files](docs/workspace.md#choose-the-evidence-you-have) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)
