# A team review on your computer

From the [project checkout](../README.md#run-the-team-demo), run `python3 demo.py` as a regular user. The first launch downloads pinned packages from PyPI and a PostgreSQL bundle from Maven Central. Allow about 1 GB of free space during setup. Subsequent launches use the same local installation, even offline. No Docker, Java or existing database is used.

## Choose a starting point

| Command | What opens | Requirements |
| --- | --- | --- |
| `python3 demo.py` | Team workspace with owner and reviewer access | Standard CPython 3.11–3.14 with venv, pip and a current patch release. Apple silicon macOS with sandbox-exec or glibc x86-64 Linux with libseccomp.so.2. |
| `python3 demo.py --tour` | Read-only Aster review with source rows, downloadable briefs and an interactive workload forecast | Python 3.10+, standard library only. No accounts, installs or uploads. |
| `python3 yawn/forecast.py --demo` | Separate April credit forecast in the terminal | Python 3.10+, standard library only. |

Use the tour on Intel Macs and Windows (`py demo.py --tour` on Windows). The full launcher requires a supported parser sandbox and matching binary wheels. Windows users can try the Linux path in a compatible WSL2 environment. CI exercises the read-only tour on native Windows and Intel Mac runners. WSL2 has not been exercised. If Python is missing, [install Python](https://www.python.org/downloads/) first. Run on a trusted single-user computer only.

## Continue a public comparison locally

Start the team demo with `python3 demo.py`. In a second terminal with the public build dependencies installed, run `cd yawn` and then `python3 -m public.serve --team-port PORT`, replacing PORT with the port printed by the team demo. Open [the local review](http://127.0.0.1:8770/review.html). Choose a comparison and select **Continue with Aster** below the brief. Only a fictional pair number crosses between the apps. Select an Aster role to reopen the matching exports. If the original bills are unavailable, check the workspace notice before continuing.

## Follow the money

1. Choose **Compare bills** for Aster Studio. The latest bill fell from $312,000 to $291,000. South fell $23,000 while Harbor and North rose $1,000 each. Trace the figures to row 50 before asking for usage and rate records. The exports alone cannot explain why spending fell.
2. Select **Feb → Mar** for [the $64,000 increase in the film](site/walkthrough.md). Download the brief. Names are replaced with provider numbers. The source rows remain.
3. In **Agent capacity**, try Aster Studio and raise the daily workload by 50%. At 900 tasks a day, the model projects a possible $2,400 overage. This separate estimate never changes a bill.
4. Under **Add or correct a bill**, download the first practice CSV. Preview it alone. A one-cent mismatch holds the import. Return to the workspace and preview the corrected CSV. Confirm the scope only after checking it. Saving adds a fourth period.
5. Sign out. Try Aster’s reviewer or switch to Birch Works to see a separate review in euros. The shortcuts use generated local identities. Removing access or changing their credentials can disable a shortcut.

## Stop, return or start over

Press Ctrl+C in the original terminal. Reopen with the same command. Reviews persist, sessions expire and the address can change. Append `--no-browser` to print the address without opening a tab.

- `python3 demo.py --reset` permanently removes this checkout’s demo data, including accounts, billing history, plans, local mail and deletion receipts. The next launch recreates the original five bills offline.
- `python3 demo.py --clean` also removes the downloaded runtime. The next full launch requires the network.
- Both commands require a stopped demo. They leave other workspaces and browser downloads alone. Keep fictional files separate. Never commit private state.

## When setup stops

- **Network, wheel or certificate error.** Check connectivity, available space, system time and the selected Python version. On Linux check your distribution’s venv package. Retry the same command. Never disable certificate or checksum verification.
- **No browser.** Open the printed loopback link on the same machine. The launcher asks the OS for a free port. A second launch in the same checkout stops before changing files.
- **Interrupted first run.** Retry the command. An incomplete Python environment is rebuilt and unfinished database setup can resume. If the launcher is killed, a separate guard stops its database and releases the checkout lock. Wait a few seconds and retry. After an abrupt machine shutdown a stale PostgreSQL PID file can block launch. Check `private/team-demo/startup.log`. Never delete a PID file or stop an unknown database. If uncertain, leave this checkout intact and try a clean checkout.
- **Upgrade.** Rerun after updating a trusted checkout. A new interpreter or package lock builds a separate environment. Additive migrations run on startup. Incompatible PostgreSQL data and mismatched deletion ledgers stop startup. Keep the old checkout for any review you still need. A fresh clone starts independently.

## Boundaries and maintenance

The launcher uses [hash-checked wheels](https://pip.pypa.io/en/stable/topics/secure-installs/) and a [Zonky PostgreSQL test distribution](https://github.com/zonkyio/embedded-postgres-binaries) pinned by version and SHA-256. Python applies the [data extraction filter](https://docs.python.org/3/library/tarfile.html#extraction-filters). No installer scripts or system services are required. Keep `yawn/enterprise/demo.lock` aligned with `yawn/enterprise/requirements.txt` and review upstream artifacts before changing hashes.

Runtime files stay in `.yawn-demo/`. Demo data stays in `private/team-demo/`. PostgreSQL uses a private Unix socket with [TCP disabled](https://www.postgresql.org/docs/18/runtime-config-connection.html). The HTTP server binds to 127.0.0.1. Anyone with local access can choose a demo owner. Loopback does not authenticate the person at the keyboard. Use fictional data only.

The demo uses the existing tenant policies, application role, importer, evidence and session handling. Its URL table is configured only in the dedicated launcher. The [empty local workspace](workspace/business.md), [private runtime](operations/runtime.md) and [standalone public sample](site/demo-release.md) remain separate. Never host the demo launcher.

For a clean end-to-end exercise run `cd yawn` and then `python3 scripts/check_demo.py` with the [browser test dependencies](../.github/workflows/offline.yml) installed. It tests committed files in a temporary checkout, with an empty PATH for the launcher. It does not touch your workspace.

## Review more than one account

Use a fresh disposable checkout for the new examples. Existing installations retain their accounts and never refill deleted data. Study mode omits these examples.

- **Orbit → Check three accounts** shows the near-term Production risk, a Research gap and an Operations credit balance. Choose Production, then Recorded [1] to check the daily charges. Use Workspaces to return. Research → Schedule updates opens the [daily folder setup](budget/budget-monitor.md). These examples use dates relative to first launch. As time advances, the data becomes stale unless more files arrive.
- **Orbit → Review two accounts** uses a separate reviewer identity. Operations stays private. The reviewer can read accepted figures, never the local publisher path or approval controls.
- **Juniper → Check a past decision** opens an AWS invoice. Expand Trace the decision to the bill. The original USD 240,000 outlook, a +100 correction and −200 later variance explain USD 239,900 of recorded usage. The pretax invoice is 2,500 higher. Tax adds 19,392. The resulting USD 261,792 says nothing about whether the plan happened, a payment cleared or money was saved.
- **Juniper → Read the invoice check** uses a different read-only seat. The source is a fictional, fixed April 2025 export from the repository. This check does not contact the provider.

Sign out before changing identities. Demo users are locally accessible to anyone using the computer. Keep real billing exports out of this environment.
