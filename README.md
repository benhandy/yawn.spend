# <picture><source media="(prefers-color-scheme: dark)" srcset="docs/readme/mark.svg"><img src="web/mark.svg" width="28" alt=""></picture> yawn.spend

We rolled out ChatGPT across our company. We found out we’d gone over budget when the end-of-cycle notice arrived.

We built **yawn.spend** to see where our AI budget goes and forecast the bill while there’s still time to act.

[Try the fictional demo](https://yawn-spend-demo.pages.dev/) · No account or installation

<picture>
  <source media="(max-width: 700px) and (prefers-reduced-motion: no-preference)" srcset="docs/readme/mobile.webp">
  <source media="(prefers-reduced-motion: no-preference)" srcset="docs/readme/desktop.webp">
  <source media="(max-width: 700px)" srcset="public/mobile.webp">
  <img src="public/desktop.webp" width="100%" alt="Aster Studio, a fictional company, traces a $64,000 increase to provider charges and tests whether its plan covers 900 agent tasks a day.">
</picture>

[Read the walkthrough](docs/walkthrough.md) · 58s MP4 for [desktop](https://raw.githubusercontent.com/benhandy/yawn.spend/main/public/desktop.mp4) or [mobile](https://raw.githubusercontent.com/benhandy/yawn.spend/main/public/mobile.mp4)

## Review a bill on your computer

[Build the offline analyzer](docs/on-device.md) for a local rehearsal with fictional files. Check one export against a budget or compare two equal-length periods with the same scope. Follow the largest change to the original rows, download a short finance brief and save the source files for next time.

The public demo accepts no files. The analyzer runs in one tab without an account or uploads. Saved copies are unencrypted. Clear removes the open review. Downloads stay on disk.

## Track a budget over time

The browser review is a snapshot. For ongoing monitoring, [schedule local updates](docs/budget-monitor.md#schedule-a-local-file) from an export. [Check how much agent work fits](docs/agent-capacity.md) before adding a batch. Forecasts cannot enforce limits.

## Run the team demo

For the team workspace, use Apple silicon or x86-64 Linux. The first run needs internet access and Python 3.11–3.14 with venv. The launcher sets up its own PostgreSQL. No Docker or account required.

```sh
git clone --depth 1 https://github.com/benhandy/yawn.spend.git
cd yawn.spend
python3 demo.py
```

[Close three months with an independent reviewer](docs/period-close.md) and preserve each decision when a bill changes. See the [supported deliveries](docs/financial-intake.md) and [operations runbook](docs/close-operations.md).

Choose **Open review desk** at Cedar Research to [issue a brief and revisit a corrected comparison](docs/issued-reviews.md). Use [Cases](docs/cases.md) to assign a question and record a reviewer’s conclusion.

For a shorter practice run, choose **Compare bills** at Aster Studio. Follow the change to a charge, then open the brief. Sign out to switch roles. Press Ctrl+C in the terminal to stop.

For a [read-only browser tour](docs/interactive-review.md), run `python3 demo.py --tour` instead. For a terminal forecast, run `python3 forecast.py --demo`.

[Monthly cloud review](docs/monthly-review.md) · [Two-cycle practice](docs/validation-guide.md) · [Controlled local staging](docs/controlled-stage.md) · [Budget monitoring and warnings](docs/budget-monitor.md) · [Setup, supported systems and reset](docs/demo.md) · [Forecast guide](docs/guide.md#open-the-local-dashboard)

The team demo saves changes locally. Anyone on this computer can choose either role while it runs. Use fictional files only.

[Product guide](docs/guide.md) · [Supported files](docs/workspace.md#choose-the-evidence-you-have) · [Contributing](CONTRIBUTING.md) · [MIT license](LICENSE)

## Review a full year

[Trace twelve decisions and inspect corrections](docs/year-review.md) · [Verify a supplier delivery](docs/supplier-cycle.md) · [Release gates](docs/year-acceptance.md)

[Annual release decision](docs/year-decision.md) · [Identity and departure](docs/identity-check.md) · [Continuity and recovery](docs/year-operations.md)
