# Testing an offline interpretation

The optional [proposal reader](../../yawn/evidence/proposals.py) tests whether a suggested table layout helps with a small invoice CSV. Workspace never calls it. There is no provider client, network endpoint, credential, account operation or payment action. A local program can pass a saved interpretation to the reader as data.

## Try a saved example

Run the following from `yawn/`. The [public fixtures](../../yawn/tests/unit/test_proposals.py) include a two-row heading, two line charges and an explicit USD 11.75 balance.

```sh
python3 -m unittest discover -s tests/unit -p test_proposals.py
PYTHONPATH=tests python3 - <<'PY'
from test_proposals import CSV, SAVED
from evidence.proposals import assess, search
result = assess(CSV, SAVED)
print(result.reason, result.finding)
assert result == search(CSV)
PY
```

The adapter accepts one ASCII JSON object of at most 1,024 bytes. These are the complete version 1 fields for that fixture.

```json
{
  "version": 1,
  "source": "bf27a58bbaed0c39cb2b73dd06dea1ef1414f5df783ccb50ea13de0f197282d1",
  "headers": [1, 2],
  "records": [3, 4],
  "columns": {
    "A": "invoice", "B": "line", "C": "service", "D": "currency",
    "E": "amount", "F": "total", "G": "due"
  }
}
```

The digest covers the exact input bytes using SHA-256. It binds the coordinates to a particular input without authenticating its issuer. Row ranges are inclusive and start at one. Together they must cover the entire file. Each column must appear exactly once, with a distinct role supported by its complete header. Optional roles are `account`, `paid` and `disputed`. Duplicate keys, free text, amounts, confidence scores, actions, partial tables and additional fields cannot produce findings.

## Verification and limits

Use a rectangular ASCII CSV up to 4,096 bytes with LF line endings, including a final LF. The experiment supports one invoice, one or two header rows, one to forty records and up to ten columns. It requires unique line IDs, recognized service descriptions, positive two-decimal charges, repeated consistent controls and a stated USD, EUR or GBP currency. A payment needs an account and an explicit application to this invoice. The small vocabulary deliberately excludes unfamiliar descriptions, taxes, discounts, formulas, quotations and notes. The [ordinary reader](../../yawn/evidence/ordinary.py) supports a wider range of documents.

Both functions keep the original review. An existing question, discrepancy, partial result, dispute or verification blocks additional interpretation. When eligible, only the headings change. The original rows pass in order to the same deterministic financial review. Only a verified result matching the source currency, row count, total, payment, balance and dispute status can produce a finding. The finding retains original row and column references. No projected preview or follow-up document is exposed.

Inspect `result.original`, `result.finding` and `result.reason`. A declined proposal leaves the finding empty. Out-of-bounds or malformed CSV can raise `Rejected` before review. The control function `search` tries both possible header depths and requires exactly one supported layout. It never runs automatically after a declined proposal.

## What the experiment shows

On a disclosed replay of fourteen synthetic files, the baseline and candidate readers each resolved two of eight positive examples. Saved interpretations from a separate offline agent and bounded search each resolved the same six. All four approaches withheld the six negative examples and asked zero questions. Neither assisted approach could verify one valid service description or establish the meaning of one unusual header.

This reread used an existing vocabulary and previously seen files. It gives no estimate of accuracy on unfamiliar vendors. The public tests additionally rotate the columns and change one line by a cent. Those tests establish specific invariants within the supported format. The replay measured no model generation time or cost. There was no incremental benefit from the agent over bounded search, so both experiments remain opt-in.
