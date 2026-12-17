# Monthly Groundwater Forecast Feasibility Audit

## Scope and source

This audit covers the entire Rajasthan monthly-named source file, not only Ajmer:

`data/raw/groundwater/rajasthan_gw_manual_monthly_2011_2024.csv`

The source was read without modification. Its `Date` field was parsed using the observed `%d-%m-%Y` format. `Water Level` values were treated as numeric only when finite. No unit or sign convention was inferred.

The filename does not establish monthly sampling. The file contains **162,144 records**, **28 unique valid observation dates** across the dataset, from **2011-05-30 to 2024-11-10**. The median interval between the network-wide distinct observation dates is **164 days** and the maximum is **202 days**. Thus, source coverage is irregular and close to two network observation rounds per year, rather than monthly observations.

## Well identity caveat

The source has no explicit monitoring-well ID. For these calculations only, an inferred well candidate is defined by the exact numeric `Latitude`, exact numeric `Longitude`, and normalized `Type of Well`. This is a reproducible grouping key, not a source-issued identifier or proof that all records in a group refer to one physical well. **8,740** such candidates can be formed; **14,073 records** lack coordinates or well type and cannot safely be assigned to one. Observations are not merged across inferred keys.

The accompanying [per-well calculation table](forecast-feasibility-wells.csv) gives each inferred key's source record count, dated and valid observation counts, missing measurement percentage, date range, and median/minimum/maximum valid-observation interval in days. It contains **8,740 rows**. The interval calculations use unique dates with finite measurements, so multiple rows on one date do not count as separate time steps.

## Coverage and per-well intervals

| Metric | Result |
| --- | ---: |
| Source records with a parsed date | 162,144 (100%) |
| Unique network-wide observation dates | 28 |
| Inferred coordinate/type well candidates | 8,740 |
| Candidates with at least two valid observation dates | 8,481 |
| Maximum unique valid dates for any inferred well | 26 |

Across the **8,481** candidates with calculable intervals, the distribution of well-specific interval statistics is:

| Per-well interval statistic | Median across wells (days) | Minimum across wells (days) | Maximum across wells (days) |
| --- | ---: | ---: | ---: |
| Median interval | 164 | 164 | 4,182 |
| Minimum interval | 164 | 164 | 4,182 |
| Maximum interval | 202 | 164 | 4,383 |

These are distributions across wells; the linked CSV contains the actual interval statistics for each inferred well. Long gaps are retained and reported, not filled or regularized.

## Observation counts and missing measurements

Counts below use **unique dated observations with finite `Water Level` values** per inferred well; repeated rows on the same date do not increase the threshold count.

| Minimum valid observations per well | Number of inferred wells |
| ---: | ---: |
| 6 | 7,108 |
| 12 | 5,850 |
| 24 | 3,489 |
| 36 | 0 |

No `Water Level` blanks, nonnumeric values, or non-finite values were found in this source: overall missing measurement percentage is **0.000%**, and the per-well missing percentage is **0.000% for all 8,740 identified candidates**. Records that lack identity fields remain in the source-wide record count; their missing `Water Level` status is included in the same source-wide calculation.

## Coordinate and identifier consistency

The coordinate/type key appears on multiple source records for **8,481 inferred candidates**, covering **147,812 source records**. These are repeat records for the same inferred coordinates/type combination across dates, not a count of confirmed duplicate measurements or a stable well registry.

To examine possible changes, administrative labels were normalized from `Agency`, `Block`, `Grampanchayat`, and `Village` and compared with dates and coordinate pairs:

- **1,453** administrative-label combinations have more than one coordinate pair in the source. For **375**, the different pairs occur on different dates without multiple pairs on the same date; these are possible coordinate-change cases, but the labels may still represent distinct wells.
- The other **1,078** combinations include multiple coordinate pairs on at least one date, which is consistent with an administrative label covering multiple locations and cannot be read as a well moving.
- **1,014** administrative-label combinations have more than one `Type of Well`; **74** show type variation across dates without multiple types on the same date, while **940** have multiple types recorded on at least one date.
- **28** coordinate/type candidates have more than one administrative label across their source records.

The source cannot establish that coordinates or a well identifier changed for the same physical well. It has no explicit well identifier, and administrative labels can cover multiple wells. Stable source IDs or field verification are needed to resolve these cases.

**Implication for the current model integration specification:** its monthly key is Village plus Block. Across the complete source, **1,525** Village + Block combinations have multiple coordinate pairs and **1,129** have multiple pairs recorded on at least one date. Within Ajmer, which the current prediction API filters to, **58** combinations have multiple coordinate pairs; **53** have multiple pairs on the same date and another **5** show different pairs on separate dates. Village plus Block therefore does not guarantee a single well even in the pilot API. Keep monthly prediction disabled until the request and history filter use a stable source well ID or an explicitly disambiguated identity that includes coordinates and well type. Village plus Block alone must not be used to assemble a monthly model history.

## Six- and twelve-month evaluation screen

A model-independent walk-forward *eligibility screen* was calculated per inferred well. A forecast origin must have at least six prior valid dated observations for the six-month screen, or twelve for the twelve-month screen. A later valid observation within **30 days** of the calendar target date is counted as a possible evaluation target. History is restricted to dates at or before each origin. Candidate pairs may overlap and are not independent test samples.

| Horizon | Minimum prior valid observations | Wells with at least one eligible origin/target pair | Eligible pairs |
| --- | ---: | ---: | ---: |
| 6 months | 6 | 6,938 | 97,763 |
| 12 months | 12 | 5,578 | 54,780 |

**Conclusion:** Both six- and twelve-month horizons appear reasonably evaluable in retrospective, per-well walk-forward experiments. This conclusion is based on observed candidate pairs, not on a trained model or performance results. The six-month screen is close to the observed 164–202-day network interval; twelve months generally spans approximately two such observation rounds. The irregular dates mean evaluation must match each forecast origin to a documented target-date tolerance and report unmatched horizons. A chronological holdout should keep each well separate, avoid overlapping train/test leakage, and use only pre-origin observations as inputs. Since no well has 36 valid observations, history depth is still limited for complex models and long validation sequences.

The checks support feasibility screening only. They do not establish that a chosen model will work, that observed values have a particular physical unit or sign interpretation, or that a trend constitutes groundwater decline. No model was trained and no predictions or accuracy claims were generated.

## Reproduction and tests

The calculations are implemented in `backend/forecast_feasibility.py`; automated fixture tests are in `backend/tests/test_forecast_feasibility.py`. Run the complete backend suite with:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s backend\tests -v
```
