# Source map

Run development commands from this folder. From the checkout root, use `cd yawn`. The [team demo](../demo.py) also runs directly from the checkout root with `python3 demo.py`.

| Area | Files |
| --- | --- |
| Team workspace | [Routes](enterprise/urls.py) · [Pages](enterprise/templates/) · [Data model](enterprise/models.py) · [Migrations](enterprise/migrations/) |
| Website | [Build](public/build.py) · [Pages and film](public/) · [Homepage](web/home/) · [Design contract](../docs/home-film.md) |
| Bill review | [Offline analyzer](browserdesk/) · [Imports](evidence/) · [Local connections](connected/) · [Pilot](pilot/) |
| Dashboard | [Server](dashboard.py) · [Interface](web/) · [Forecast](forecast.py) · [Backtest](backtest.py) · [Planner](planner.py) |
| Decisions | [Recommendations](opportunities/) · [Decisions](decisions/) · [Approvals](shadow/) · [Scenarios](lab/) · [Risk](risk/) |
| Verification | [Tests](tests/) · [Examples](examples/) · [Benchmarks](benchmark/) · [Evaluations](evaluation/) · [Research](research/) |
| Build and release | [Scripts](scripts/) · [Infrastructure](infrastructure/) · [GitHub Actions](../.github/workflows/) |

## Local checks

```sh
python3 forecast.py --demo
python3 -m unittest discover -s tests/unit
```

For the [historical benchmark](../docs/research/billing-benchmark.md), run `bash scripts/benchmark_bills.sh` with a full Git history. It extracts the older source tree from the checkout root. The files under `benchmark/` include frozen instructions for that original layout.

The team demo still uses `private/team-demo/` and `.yawn-demo/` at the checkout root. Development commands run inside `yawn/` and use its own `private/` and `reports/` folders. Existing local files in the checkout root stay there. Back up any previous workspace with its matching code before switching versions.

[Guides](../docs/) · [Contributing](../.github/CONTRIBUTING.md)
