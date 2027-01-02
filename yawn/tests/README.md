# Tests

From `yawn/`, run the [Python suite](unit/) with `python3 -m unittest discover -s tests/unit`.

For the [browser tests](browser/), follow the [setup instructions](../../.github/CONTRIBUTING.md#reproduce-the-release-checks) and run `bash scripts/verify.sh`. The script tests committed files in a temporary directory.

The [team workspace](../enterprise/), [offline analyzer](../browserdesk/) and [public site](../public/) keep their own tests alongside the code. See the [workflow](../../.github/workflows/offline.yml) for the commands and dependencies.
