# Independent check of the adjusted commute-hour change

**Author** · DEDUIT, Luana (Gr11) · **Computed** · 9 December 2026 · **Script** · [`luana_check.py`](../src/luana_check.py)

## Source

Original UCI Bike Sharing [`hour.csv`](https://archive.ics.uci.edu/static/public/275/bike+sharing+dataset.zip) (Hadi Fanaee-T, CC BY 4.0), 1,156,736 bytes, SHA-256 `e03de4ee…829504f`, identical to the file pinned in `src/source.py`.

## Method

The check uses only the Python standard library (`csv`, `fractions`) and does not reuse `src/verify.py` or the SQL pipeline. It keeps working days (`workingday = 1`), weekday peak hours 7, 8, 9, 16, 17 and 18, and total rentals (`cnt`). It compares clear weather (`weathersit = 1`) with light precipitation (`weathersit = 3`). Hours are grouped by year, month and clock hour, and only groups containing both categories are kept. In each group the clear mean is weighted by the number of light-precipitation hours, so both means describe the same mix of months and hours. Fractions keep every step exact until the final rounding.

## Result

| Measure | Value |
|---|---|
| Groups (year, month, hour) with both categories | 127 |
| Matched clear hours | 1,623 |
| Matched light-precipitation hours | 292 |
| Weighted clear mean | 401.51 rentals/hour |
| Light-precipitation mean | 230.16 rentals/hour |
| Adjusted change | **−42.67 %** (−42.6748 %) |

This matches the **−42.67 %** reported for total commute-hour rentals.

## Worked example: September 2011, 08:00

| Weather | Hours | Rentals | Mean |
|---|---|---|---|
| Clear (1) | 9 | 3,903 | 433.67 |
| Light precipitation (3) | 7 | 1,988 | 284.00 |

In this single group demand falls by **−34.51 %**. Its clear mean enters the overall clear average with weight 7, its number of light-precipitation hours.

One group can differ from the overall result because it has its own baseline and only a few rainy hours, while the overall figure pools all 127 groups and gives more weight to those with more rainy hours.

## Reproduce

Download the UCI archive linked above, extract `hour.csv`, then run from the repository root:

```bash
python src/luana_check.py path/to/hour.csv
```

The script prints the SHA-256 check, the figures above and the worked example. It exits with code 0 only when the adjusted change rounds to −42.67 %.
