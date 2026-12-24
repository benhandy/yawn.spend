# Matched review packets

Facilitator only. Keep the [study cards](../../docs/productivity82/cards.md), keys, other forms and future files out of sight. The participant archive is a preparation bundle. Giving out the whole archive would reveal later periods.

## Reproduce

From the repository root use the pinned enterprise environment, with the same bundled spreadsheet runtime as [the original workbook](../workbook81/README.md).

```sh
python3 evaluation/workbook82/forms.py
PATH="$PWD/.venv/bin:$PATH" bash evaluation/workbook82/run.sh ../../outputs/study-forms 2026-12-24
```

The first command uses only the standard library. It checks the independently specified cases against the locked reference amounts. The second requires a new output directory and regenerates the entire exercise, including the original workbook checks. For a rolling rehearsal replace the reference date with the actual UTC day before preparing all arms. Never change the clock or mix dates. Retain the dated first review for the repeat exercise.

## Prepare each method

1. Assign a different folder A–D to each method using the frozen allocation. Use fresh working copies. Supply the same prior evidence in previous.csv and cedar-1.csv. Count work done in advance. For the spreadsheet, supply participant.xlsx with the two prior closes already loaded. Use the same starting history for the other arms.
2. Release current.xlsx and cedar-2.csv through cedar-5.csv in the prescribed order. Release next.csv only at repeat. Do not stack Cedar files. The unchanged spreadsheet stores each version in its own block. Its START.HERE sheet gives the ranges.
3. The facilitator archive contains keys.json, separate native reference cards and worked views from loading the participant workbook. Supply each matching text card only with the corresponding Cedar file in the native and combined arms. These cards simulate recorded totals against a 90% threshold. No notification timing or provider performance is measured.
4. Compare the independent key against the response. Aster totals and changes are in period order. The matched subtotal always follows the first comparison’s leading provider and weekday. The four source row numbers include the header in row 1. The largest matched increase among those four rows can only support a question about usage or rates. Cedar has one account, a $180,000 budget and 30 UTC days. The two estimates extend the mean of all complete days and the mean of the latest seven days. Compare only these common estimates across methods.

## What was checked

Four forms preserve the number of days, providers, evidence versions, material decisions and tasks. The lead, weekday, largest source row, totals, repeated date and revision vary. Two corrections raise spend and two lower it. Every form has a material increase, a subsequent decrease and a silent recorded threshold alongside projected risk. These shared patterns can still teach participants what to look for. Require exact amounts and traceable sources. Report order effects. Equal human difficulty remains unverified.

The builder reopens the saved participant workbook independently for each form. It checks the prior-only state, both comparisons, supplier changes, weekday group, missing days, duplicate hold, threshold states, forecast totals and revised day. The final check reads all released bills through the product parsers and compares them to the frozen amounts. The workbook and application agree on the shared calculations in this synthetic panel. Native Excel behaviour and human productivity were not tested.
