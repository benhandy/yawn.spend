# Aster Studio · enterprise v1

A fictional finance team compares reported charges from the same three providers
across consecutive four-week billing periods. All figures are in USD. Every
provider has one charge on each of the 28 days. The file has a header, 84
charges and a printed Total on row 86. The workbook has one Charges sheet.

## Expected results

These are the design controls, fixed independently of the importer and report.
The dates are in 2026.

| Provider | 1–28 Feb · previous.csv | 1–28 Mar · current.xlsx | Change | 29 Mar–25 Apr · next.csv |
| --- | ---: | ---: | ---: | ---: |
| South | 122,000 | 200,000 | +78,000 | 177,000 |
| North | 76,000 | 67,000 | −9,000 | 68,000 |
| Harbor | 50,000 | 45,000 | −5,000 | 46,000 |
| **Total** | **248,000** | **312,000** | **+64,000** | **291,000** |

North and Harbor offset 14,000 of South’s increase. Start the investigation
with South’s Tuesdays. The dates are matched by their position in each period.

| Row in both files | Day of February and March | February | March | Change |
| ---: | ---: | ---: | ---: | ---: |
| 8 | 3 | 5,700 | 12,200 | +6,500 |
| 29 | 10 | 6,100 | 15,600 | +9,500 |
| 50 | 17 | 5,200 | 23,200 | +18,000 |
| 71 | 24 | 6,400 | 15,400 | +9,000 |
| **All four Tuesdays** | | **23,400** | **66,400** | **+43,000** |

South’s other days account for the remaining 35,000. Check usage records and
effective rates for 17 March against 17 February. The exports cannot identify
a workload, prove a cause or authenticate the source. A separate capacity
scenario cannot establish which charges came from agents. The next cycle
falls by 21,000 (−23,000 + 1,000 + 1,000). That alone does not prove savings.

## Reproduce

From the repository root, run `python -m scripts.aster_enterprise` to recreate
the three files. The generator sets the four South Tuesday charges and
allocates each remaining provider balance by daily weights. Weekends are
quieter, with smaller swings for Harbor. Cumulative integer-cent allocation
preserves each balance exactly. No private files or product calculations
enter the generator.

Run `python -m unittest enterprise.test_aster` in the enterprise environment.
The independent check reads the source CSV and worksheet cells directly and
recomputes the controls with Decimal. The application check exercises the
isolated import worker’s parser, comparison and exported brief. The original
small Aster examples in `examples/pilot` are a separate historical fixture.
