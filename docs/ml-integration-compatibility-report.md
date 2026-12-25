# ML integration compatibility audit

**Audit type:** read-only compatibility review  
**Audit date:** 18 December 2026  
**Package inspected:** `D:\Projects\Aqual\AquaPredict-AI-main\`  
**Recommendation:** **NO-GO for production integration**

## Executive finding

The package is now present, so the previous package-location blocker is resolved. Stage 1 has since confirmed that both v3 JSON models load in an isolated Python 3.14.10 / XGBoost 3.4.1 environment and expose the expected ordered feature metadata and objective. This establishes deserialization only; it does not establish inference parity or production compatibility. The package still omits its curated data, split data, predictions, dependency lock, and fixed inference sample; the app and teammate use different ID algorithms after well-type recovery/coordinate edits; and the event-based H1/H2 targets do not match the current API's one-output-per-step contract. Recommendation remains **NO-GO** for production integration.

No model was retrained and no prediction was generated. Application code, raw groundwater CSVs, and model files were not modified. This is the only documentation change; the separate `.ml-audit-venv` was created as requested.

## Audit scope and evidence

Inspected `ML_FINAL_RESULTS.md`, v3 reports and diagnostics, both v3 JSON model files, source preparation and identity scripts, temporal feature/split/filter scripts, training/evaluation/reproducibility scripts, the existing application registry/contract/API, the monthly source schema, and `docs/forecast-feasibility.md`.

| Artifact/check | Finding |
|---|---|
| Package files | Present under `AquaPredict-AI-main`; package contains scripts/reports/models. It has no `data/` directory, dependency/lock specification, or sample inference input/output. |
| H1 v3 model | `models/v3/xgboost_horizon_1_v3.json`, 871,022 bytes; SHA-256 `7961E572D9A8A732435F800387B5C5BACFEB624551814B6CA2A2070CA82ABF80`. |
| H2 v3 model | `models/v3/xgboost_horizon_2_v3.json`, 764,736 bytes; SHA-256 `34CA5CDD3CD9BCC1E68277DF8F3D72BCEE0BD14A959F69908E2963D3DF51F520`. |
| JSON structure | Both parse as JSON and expose XGBoost model version `3.4.1`, objective `reg:squarederror`, ordered feature names/types and model parameters. This is structural inspection only. |
| Runtime loading at initial audit | XGBoost was absent from the existing environment; this was resolved for Stage 1 by creating a separate audit environment. See the Stage 1 section below. |
| Application environment | Python 3.14.10, pandas 3.1.2 were available for read-only source/count inspection. |
| Reproducibility | The supplied audit script expects split/test inputs and saved predictions not included in the package. It was not run. Training/evaluation scripts that write artifacts were not executed. |

## Existing application baseline

The monthly CSV is `data/raw/groundwater/rajasthan_gw_manual_monthly_2011_2024.csv`; its source header is `STATE, District, Block, Grampanchayat, Village , Hyd_Formation, Latitude, Longitude, RL (m), Depth_bgl, Aquifer Type, Type of Well, Agency, Date, Water Level`. There is no official well ID field. Dates are parsed as `%d-%m-%Y`. The raw `Water Level` unit and sign/measurement semantics are not specified.

The app registry in `backend/well_registry.py` infers `mwell_<24 hex>` from exact parsed latitude/longitude float values and normalized uppercase/trimmed `Type of Well`. It retains source attributes, marks IDs inferred, and flags identity conflicts for review. Current monthly prediction requests in `backend/prediction_contract.py` use this registered ID, target `water_level`, and unit `source_unit_unspecified`; the API remains pending without a registered model and rejects review-required identities.

`docs/forecast-feasibility.md` reports 162,144 statewide records, 28 network-wide unique dates from 2011-05-30 through 2024-11-10, and 8,740 exact-coordinate/type candidate keys. These 8,740 are statewide, not Ajmer well count. The audit found 476 Ajmer keys under the teammate's raw coordinate/type scope as well; historical feasibility counts are not model test results.

## Compatibility findings

### Identity and 476 versus 8,740

The counts do not indicate a 476-to-8,740 mismatch in like-for-like scope. Recounting the unchanged monthly source gives 8,740 statewide exact coordinate/type keys and 476 Ajmer exact coordinate/type keys. The teammate's 476 is an Ajmer-only provisional identity count; the application's 8,740 is statewide. The teammate's preparation excludes 10 unresolved well-type records from forecast construction, but its report still describes 476 provisional wells at the curation stage.

The IDs themselves are not directly interchangeable:

- The app hashes exact parsed coordinates and normalized type into opaque `mwell_...` IDs.
- Teammate IDs are readable `AJM_{lat:.6f}_{lon:.6f}_{TYPE}` strings, using coordinates after type recovery and coordinate correction.
- On unchanged Ajmer source rows, six-decimal coordinate/type grouping gives 476 keys and no distinct exact coordinate pairs collapse into one rounded key. This supports building a raw-key crosswalk for unchanged records, but does not validate the teammate's corrected/recovered identities.
- The package contains no per-row source lineage or crosswalk from its 476 IDs to app `mwell_...` IDs. Direct mapping therefore remains unverified. Fuzzy village/block matching is not an acceptable substitute.

The app registry recomputation over Ajmer has 476 IDs, of which 396 are `inferred_unambiguous` and 80 are `review_required`; the API rejects the latter. The teammate's pipeline appears to use provisional IDs for the Ajmer set after its recovery process, without demonstrating that those 80 app-review cases were resolved under an approved identity policy. Even equal counts cannot prove entity equivalence.

The package's preparation logic does introduce identity assumptions requiring review:

- Well types are recovered based on historical coordinate/type records and stricter village/block/formation/depth conditions; block aliases are applied.
- Two hardcoded depth-based overrides assign `DW` for NEEMERA (BARLI) and KIRAP; the source has differing depth values at the same coordinate.
- Two RAMGARH records are assigned the historical coordinate for a nearby matching well (reported within 5 m), changing the source coordinates used for identity.
- Coordinates are rounded to six decimals and type text normalized to form the provisional ID. A source coordinate correction or inferred type changes identity.
- Ambiguous coordinate history includes both `DW` and `PZ` at `(26.605958, 74.705339)` and is left unresolved; the reports list 10 records with unresolved well types.

Recovery provenance is useful, but these records need an explicit row-level decision/crosswalk and review before serving production forecasts. Do not silently replace source attributes with corrected identity values.

### Curation reproducibility and feature schema

The package includes the preparation/feature code, but not the curated datasets it consumes/produces, source-row lineage, train/validation/test matrices, or serialized preprocessing pipeline. Rebuilding the exact model inputs from the raw source has therefore **not** been demonstrated.

There is also a workflow path/version inconsistency: `src/data/prepare_monthly_dataset.py` derives its root as `Path(__file__).resolve().parent.parent` (the package's `src` directory) before constructing `data/...` paths, while downstream scripts derive the package root with `parents[2]`. The preparation script writes a curated v2 filename, but feature building expects `ajmer_monthly_curated_v3.csv`; no v3 curation/standardization step that creates that input is present in the inspected package. This prevents claiming the committed scripts form a directly runnable end-to-end pipeline as checked out.

The model JSONs embed enough structural information to inspect model feature names/order. The models each begin with the same 19 numeric features: latitude, longitude, depth, RL, four water-level lags, change/rate, rolling means and standard deviations, previous interval, history count, and origin-year/month encodings. Remaining columns are one-hot categories for `Well_Type`, `Village`, `Block`, and `Hyd_Formation`.

| Feature group | H1 | H2 |
|---|---:|---:|
| Numeric | 19 | 19 |
| Well type dummies | 3 | 3 |
| Village dummies | 307 | 297 |
| Block dummies | 11 | 11 |
| Formation dummies | 7 | 6 |
| **Total** | **347** | **336** |

Both embedded ordered name lists are unique and their feature types are present (`float`/`int`). The scripts document the numeric feature construction and categorical processing: fill missing category values with `Unknown`, cast categories to strings, one-hot encode on training data, then align validation columns to the training columns with missing columns filled with zero. The model JSON contains ordered feature names, so the column names/order can be recovered structurally. However, no fitted encoder or separately versioned vocabulary/pipeline is supplied; training vocabulary is derived from an absent train split. Neither model has an `Unknown` dummy, so missing or unseen values likely map to all-zero category indicators after alignment. This inference behavior needs an explicit versioned production policy and parity test.

The training/evaluation `prepare_features` routine also expects target-related columns as part of its input flow. Production preprocessing should be separated from labels and accept only inference-time data, with a fixed input schema and documented missing-lag handling. No fixed documented sample input exists to verify exact matrix reconstruction.

### Target and units

The teammate targets the raw source `Water Level` values and does not establish a physical unit or sign convention. The final results explicitly avoid assigning a unit. This is consistent with the app's `source_unit_unspecified` label but is not enough to establish semantic equivalence: source measurement conventions and whether values are depth below ground or another groundwater-level representation have not been validated. Do not present values as metres or as a physical decline without resolving the source semantics. Quarterly datasets remain separate and are not model targets in this package.

### Horizons and API compatibility

The teammate's H1 target is the next recorded observation after an origin. H2 is the second next recorded observation, a **single direct target** at that later event. The definitions do not mean one month and two months. Forecast interval filtering retains H1 origin-to-target gaps of 164–202 days (maximum threshold 250 days) and H2 gaps of 365–366 days (maximum threshold 400 days). The source is irregularly sampled, so an exact future calendar date cannot be derived from the horizon number alone.

The existing API accepts `horizon` from 1 to 24 and requires exactly that many dated forecast records in its response. That conflicts with each teammate model producing one target for its event horizon; specifically, an H2 model does not produce two sequential forecast values. The API's `as_of_date` and future forecast dates also require date semantics the package's event target cannot guarantee. An explicit event-horizon contract or a separately validated date-generation method is required before integration.

### Evaluation reports and methodology

The v3 reports are internally consistent with `final_test_evaluation_v3.csv`. The package reports temporal splits by unique target date (70% train, 15% validation, remaining test), with target dates generally spanning 2012–2024. Test sets contain H1 1,732 and H2 1,645 samples. Wells appear across partitions, so the reported scope is later-period performance on previously observed wells, not generalization to unseen wells. The report says test data was held out from model selection; the scripts provide a temporal split and final evaluation path. However, without the split datasets and saved prediction/target artifacts, these claims and metrics were not independently recomputed.

Reported results (raw target scale; no physical unit assigned):

| Horizon / method | Test n | MAE | RMSE | R² | Bias |
|---|---:|---:|---:|---:|---:|
| H1 XGBoost | 1,732 | 3.0788 | 4.7797 | 0.7751 | -0.3713 |
| H1 persistence | 1,732 | 6.0259 | 8.2977 | 0.3222 | -1.9289 |
| H2 XGBoost | 1,645 | 3.1183 | 4.7489 | 0.7746 | -0.3398 |
| H2 persistence | 1,645 | 3.0209 | 4.7501 | 0.7745 | -1.2257 |

Validation selected XGBoost for H1 (reported MAE 2.7177 vs persistence 4.7865) and persistence for H2 (reported MAE 2.4830 vs XGBoost 3.0755), consistent with those stated validation values. Final test H2 persistence has slightly lower MAE and effectively similar RMSE/R² to XGBoost. Thus the H2 XGBoost JSON is an evaluated artifact, but is not the selected final H2 strategy described by the report.

The validation report names XGBoost 3.4.1, squared-error objective, early stopping, best iterations H1=267/H2=230, and training/validation parameters. The evaluation script and diagnostics are present, but the exact reported predictions cannot be reproduced from the package as delivered. Reports show irregular event gaps, overlapping origins may exist, and the test period is not a well-held-out test. Diagnostics also report H2 reversal cases where XGBoost MAE is worse than persistence (2.9117 vs 2.1101 over 918 cases). No prediction intervals or uncertainty calibration are supplied.

Reported scores are package claims, not independently verified performance.

## Compatibility summary

| Area | Status |
|---|---|
| Package availability | **Resolved**; directory and requested artifacts are present. |
| Model file integrity/JSON structure | **Verified**; original hashes preserved, and both files deserialized in Stage 1 with XGBoost 3.4.1. |
| Model loading | **Verified** for both JSONs in the isolated audit environment. |
| Sample inference | **Not attempted in Stage 2**; no genuine documented input/reference-output fixture is supplied. |
| Ajmer population count | **Explained**; teammate 476 is Ajmer-only, app's 8,740 is statewide; raw Ajmer source also groups to 476 under comparable keys. |
| Provisional-to-app ID mapping | **Not verified**; recovery/corrections and absent crosswalk prevent claiming one-to-one registry identity. App flags 80 Ajmer IDs for review. |
| Feature names/order | **Model schemas verified in Stage 1**; 347 H1 / 336 H2. Training-generated schema parity remains unverified without training splits. |
| Production preprocessing | **Incomplete**; no fitted pipeline/vocabulary or parity fixture, and end-to-end data workflow has path/filename inconsistencies. |
| Target semantics/unit | **Unresolved**; raw values, unit and sign/physical interpretation unspecified. |
| Horizon/API mapping | **Incompatible as currently expressed**; irregular next/second-next event, one output per model vs API's `horizon` output count and dates. |
| Evaluation | **Reports and scripts exist; not independently reproducible** with supplied artifacts. Test wells overlap earlier partitions. |
| Prediction intervals | **Unavailable**. |

## Required work before integration

1. Retain a reproducible, pinned environment (including the declared XGBoost version) and later run fixed reference inference for each selected strategy; Stage 1 model deserialization is complete, while inference is explicitly untested.
2. Supply the exact curated v3 dataset, split manifests/data, final test predictions/targets, and a documented inference fixture; resolve preparation script path and v2/v3 filename mismatch.
3. Produce a source-row crosswalk from every provisional well ID to original rows and app registry IDs. Explicitly flag corrected coordinates, recovered types, the 10 unresolved records, and all app review-required identities; obtain human review for ambiguous identity decisions.
4. Freeze a target/feature schema and inference-only preprocessor, including ordered columns, category vocabulary, unseen/missing category behavior, lag availability, and parity checks against the embedded Booster feature names.
5. Validate `Water Level` physical semantics, unit, sign convention, and any transformation against the data provider/source documentation; do not label raw values as metres absent this evidence.
6. Agree a horizon contract for event steps and target-date handling, or retrain/re-evaluate against a defined calendar horizon. H2 must return one second-event target, or the API contract must change deliberately; it cannot be represented as two sequential values by relabeling.
7. Reconcile the H2 validation strategy statement with the reported validation metrics, independently reproduce test metrics from saved artifacts, and document test population, overlapping origins, and unseen-well limitations.
8. Define whether H2 production strategy is persistence or XGBoost; the final report selects persistence. Do not load/use the H2 Booster as the selected model unless the strategy is deliberately changed and validated.
9. Keep prediction intervals absent unless a validated calibration method and output are provided.

## Recommended integration plan

1. Keep the current API provider unregistered and its pending response intact.
2. In a separate compatibility branch, first pin the teammate environment and reproduce the saved reference inference without touching production model files.
3. Build and review the source-row-to-registry crosswalk, with ambiguous identities excluded pending resolution.
4. Implement a versioned inference adapter only after feature parity and target semantics are confirmed. Add tests for ID isolation, feature order/vocabulary, date/horizon behavior, and model metadata.
5. Reconcile the evaluation report and reproduce metrics before presenting any forecast-performance claims.
6. Conduct a separate integration review before enabling the provider; until then, keep predictions explicitly pending.

## GO / NO-GO

**NO-GO for production integration.** The package is available, and both models have loaded successfully in Stage 1. The blockers are substantive: no verified registry crosswalk, no executable preprocessing/data bundle or genuine reference fixture, inference parity untested, unresolved target semantics, event horizons incompatible with the current response contract, and reported evaluation not independently reproducible. This recommendation is about integration readiness; it does not assert the model is invalid.

## Stage 1 — isolated XGBoost model loading

**Status: PASS for model deserialization and metadata inspection only.** This stage did not test inference, training, accuracy, or API integration.

### Environment and commands

- `python` and `py` were not available on the PowerShell `PATH`.
- The existing `.venv\Scripts\python.exe` reports Python **3.14.10**. Its initial package inventory included NumPy **2.5.5** and pandas **3.1.2**, but no XGBoost. Its configured base interpreter could not be accessed in the normal sandbox, so it was inspected through an approved elevated read-only command. The existing `.venv` was not modified.
- XGBoost 3.4.1's [PyPI package metadata](https://pypi.org/project/xgboost/3.4.1/) lists Python >=3.12 and classifiers for Python 3.12, 3.13, and 3.14. Python 3.14 was therefore used for this audit.
- Created a separate environment: `.ml-audit-venv`, using `.venv\Scripts\python.exe -m venv .ml-audit-venv`.
- Installed only `xgboost==3.4.1` into that environment with `.ml-audit-venv\Scripts\python.exe -m pip install --disable-pip-version-check xgboost==3.4.1`. Pip installed required dependencies NumPy **2.5.5** and SciPy **1.18.1**. The first package metadata request timed out and pip retried; installation then completed successfully.
- Final runtime: Python **3.14.10**, XGBoost **3.4.1**, NumPy **2.5.5**, SciPy **1.18.1**.
- Loaded each model read-only with `xgboost.Booster().load_model(path)` and inspected `feature_names`, `feature_types`, and `save_config()` objective. No `predict()` call was made.

Equivalent per-model load commands were `.ml-audit-venv\Scripts\python.exe -c "import xgboost as x; b=x.Booster(); b.load_model('AquaPredict-AI-main/models/v3/xgboost_horizon_1_v3.json'); print(len(b.feature_names), b.feature_names, b.save_config())"` and the same command with `xgboost_horizon_2_v3.json`. The executed inspection also compared the loaded feature-name array to the JSON's embedded `learner.feature_names`, checked uniqueness/prefix/group counts, and read the JSON top-level `version`.

### Results

| Model | Loaded | Features | Ordered names equal JSON metadata | Unique names | Objective | JSON model format version | Category feature counts |
|---|---|---:|---|---|---|---|---|
| H1 `xgboost_horizon_1_v3.json` | Yes | 347 (expected 347) | Yes | Yes | `reg:squarederror` | `[3, 4, 1]` | Well type 3, village 307, block 11, formation 7 |
| H2 `xgboost_horizon_2_v3.json` | Yes | 336 (expected 336) | Yes | Yes | `reg:squarederror` | `[3, 4, 1]` | Well type 3, village 297, block 11, formation 6 |

For both models, the ordered 19-feature numeric prefix matches the feature names recorded during the compatibility audit. The model's full loaded ordered feature-name list is exactly equal to its embedded JSON `learner.feature_names`. Feature counts and categorical group counts match the schemas documented above. Loaded feature types are present and consist of `float` and `int` entries.

The XGBoost package runtime version is 3.4.1. Each JSON independently records format version `[3, 4, 1]`; loaded objective is `reg:squarederror`. The Booster attributes report best iteration 267 / best score 3.9647624175451024 for H1, and best iteration 230 / best score 4.403689907123064 for H2. These are model metadata values, not independently verified evaluation results.

SHA-256 values were rechecked and match the original audit: H1 `7961E572D9A8A732435F800387B5C5BACFEB624551814B6CA2A2070CA82ABF80`; H2 `34CA5CDD3CD9BCC1E68277DF8F3D72BCEE0BD14A959F69908E2963D3DF51F520`. Model files were not changed.

### Errors and limitations

- An initial inspection command looked for a `version` key inside `learner` and raised `KeyError`; successful loading had already completed for H1. Inspection was corrected to read the top-level JSON `version` field, and both models then passed the complete metadata checks.
- Initial package download metadata access timed out once; pip retried and completed the installation.
- This result does **not** show inference works. No sample input exists in the package, no predictions were produced, and no feature matrix was constructed.
- The environment is dedicated but located at the project root. It does not alter `.venv`, application code, datasets, or model files. No Stage 2 work was performed.

**Stage 1 decision: PASS** for creating an isolated environment and loading/inspecting both model files, including feature-count/name and objective/version checks. Production integration remains **NO-GO** pending the issues listed above.

## Stage 2 — inference reproducibility and reference fixture

**Status: FAIL to establish reproducibility.** No inference was run because the package has no genuine documented input/reference-output fixture and the training artifacts needed to reconstruct the exact preprocessing are absent. This is an artifact/readiness finding, not evidence that the model's predictions are incorrect. Stage 1's successful model loading and feature metadata checks remain unchanged.

### Package artifact inventory

| Requested artifact | Finding |
|---|---|
| Curated v3 monthly dataset | Missing. No `data/` directory exists in the extracted package, including `ajmer_monthly_curated_v3.csv`. |
| Training/validation/test split artifacts | Missing. `data/processed/splits_v3/horizon_{1,2}_{train,validation,test}.csv` are expected by scripts but absent. |
| Full saved test predictions and matching target rows | Missing. `evaluate_final_test.py` writes `data/processed/predictions_v3/final_horizon_{1,2}_test_predictions_v3.csv`; neither output file nor the `data/processed` tree is supplied. `final_test_evaluation_v3.csv` contains aggregate metrics only. |
| Other prediction/error reports | Partial diagnostics exist, including `observation_gap_prediction_errors_v3.csv` and `selected_well_prediction_errors_v3.csv`, with selected actual/predicted rows and dates. They do not provide a documented complete model input feature vector, stable fixture provenance, exact inference configuration, or paired golden output; they are not valid reference fixtures. |
| Inference script | None found. `main.py` is empty. Available prediction calls are inside training/evaluation or analysis scripts, and are coupled to missing split/training artifacts. |
| Preprocessing scripts | `src/data/build_temporal_features.py`, `filter_forecast_intervals.py`, `split_temporal_dataset.py`, and `src/models/train_xgboost_baseline.py` are present. They describe data construction and train/validation transformation, but no standalone target-free inference pipeline is supplied. |
| Fitted encoders/category vocabulary | Missing. Training code derives dummies from training data at runtime; no fitted encoder, vocabulary artifact, train matrix, or category manifest separate from the Booster's feature names is supplied. |
| Documented sample input/output | None found in package files or reports. No tolerance/reference output is documented. |
| Dependency/environment specification | None found (`requirements*`, `pyproject.toml`, `Pipfile`, Conda environment, lock files, or equivalent). |

The isolated environment used for Stage 1 is at `D:\Projects\Aqual\.ml-audit-venv`. The path text supplied for this stage, `D:\Projects\Aqual.ml-audit-venv`, is a different sibling path and does not exist. No additional ML dependencies were installed for Stage 2.

### Preprocessing and feature parity

The training function `src/models/train_xgboost_baseline.py::prepare_features(train_df, validation_df)` declares 19 ordered numeric input columns followed by categorical one-hot columns for `Well_Type`, `Village`, `Block`, and `Hyd_Formation`. It coerces numeric columns, fills missing categorical values with `Unknown`, casts them to strings, calls `pandas.get_dummies`, and reindexes validation dummies to the training dummy columns with zero fill. It then orders validation columns as the training columns. The target column `Target_Water_Level` is required in both frames and converted to labels, even though it is not included in the feature matrix.

Exact training preprocessing cannot be replayed from the package because the training split that defines the one-hot vocabulary is absent. Stage 1 verified that each loaded Booster has 347/336 unique feature names and that the loaded ordered lists equal the JSON's embedded feature-name arrays. The JSON feature counts and category group totals match the audit schema. However, the training-generated `X_train.columns` order cannot be regenerated or compared to those arrays without the actual training split. Thus **model schema metadata is verified; end-to-end preprocessing parity is not**.

Category behavior is only specified for validation/test when compared with a particular training split: missing categories are replaced with `Unknown`; any dummy columns absent from training are dropped through reindexing, while unseen validation categories map to all-zero values for that category group. The models contain no `Unknown` dummy. Since the fitted training vocabulary and a serving transform are absent, it is not established whether a missing or unseen category at production inference would be handled exactly as training/evaluation did.

The temporal feature builder uses records through `Origin_Date` to derive lag, change, rolling, interval, and calendar features; it retains unavailable lag values as `NaN`, and XGBoost's training `DMatrix` accepts missing values. It requires at least two historical observations for a feature origin. Target dates and target levels are generated from later rows for retrospective labels, not described as predictors. But there is no inference function that takes only a single well's permitted history and emits a feature row. The current feature-preparation function also requires target labels and a training frame, so it is not directly callable for a genuine future case without supplying data that inference must not require. No future data was used or fabricated in this audit.

No actual 347-column H1 or 336-column H2 matrix was generated in Stage 2. The feature counts/order match the Booster schema at the metadata level from Stage 1; preprocessing output dimensions, missing/unseen-category handling, lag values, and numeric parity remain untested.

### Data pipeline path/version findings

The pipeline inconsistencies prevent a clean reproduction from the extracted package as-is:

1. `src/data/prepare_monthly_dataset.py` sets `ROOT = Path(__file__).resolve().parent.parent`, which resolves to the package's `src` directory. It expects the source CSV under `src/data/raw/` and writes `src/data/processed/ajmer_monthly_curated_v2.csv`.
2. `src/analysis/standardize_block_names.py` uses paths relative to the current working directory; when run at package root, it expects and writes `data/processed/ajmer_monthly_curated_v2.csv` and `ajmer_monthly_curated_v3.csv`, not the preparation script's `src/data/processed/` output. Running it with `src` as the working directory instead writes the v3 file under `src/data/processed/`.
3. `src/data/build_temporal_features.py` sets the project root to the package root via `parents[2]` and expects `package/data/processed/ajmer_monthly_curated_v3.csv`. No included step bridges the preparation/standardization output to that expected path. The input raw source is also not bundled in the package.
4. Downstream filtering/splitting/training scripts expect generated v3 features and split files under package-root `data/processed`, none of which are included.

Consequently, the path and version chain must be corrected or made explicit, and the absent data artifacts supplied, before reproducible feature generation can be demonstrated. No scripts were executed because the requested source/curated artifacts were missing and the purpose was read-only compatibility testing.

### Reference test decision and requested artifacts

No valid reference fixture was found. Therefore:

- H1 inference: **not tested**, no pass/fail prediction comparison.
- H2 inference: **not tested**, no pass/fail prediction comparison. The package's final report selects persistence for H2; any Booster reference check must explicitly identify whether it is testing the evaluated H2 Booster or the selected persistence strategy.
- Reference comparison tolerance: **not applicable**; no reference output exists from which a tolerance can be justified.
- No prediction was generated, and no fixture or missing value was synthesized.

Request from the teammate before retrying Stage 2:

1. The exact curated v3 dataset used for training, its SHA-256, and row/source lineage, plus the exact filtered v3 and train/validation/test split files or a reproducible, immutable artifact bundle.
2. The training-only categorical vocabulary or serialized encoder and its exact ordered output feature manifest for each horizon; include rules for missing and unseen categories.
3. The exact v3 preprocessing code/version/environment lock, with corrected source/output paths and a documented command that regenerates the training feature matrix from the supplied data.
4. A target-free inference adapter that accepts only source observations up to an explicit origin and creates H1/H2 features using the same lag/rolling/category transformations.
5. A genuine golden fixture: source history and metadata for one eligible well at a stated cutoff, expected 347/336 input columns (or an auditable serialized feature row), exact model file/hash and best iteration, expected output produced by the teammate's reference runtime, and an explicitly agreed numerical tolerance. Include enough lineage to prove no target/future row entered the input.
6. If validating the reported test reproduction instead, the exact training split (to recover vocabulary), test feature rows/targets, full saved H1/H2 test predictions, and the evaluation command/version used to produce them. The existing reproducibility script expects these files and applies `np.allclose(rtol=1e-6, atol=1e-6)`; that tolerance is a script setting, not a verified production/reference tolerance.

**Stage 2 decision: FAIL** to verify inference reproducibility because the reference fixture and exact preprocessing artifacts are missing. Work stopped before any prediction call, as required. Stage 1 remains **PASS** for deserialization and metadata inspection only; production integration remains **NO-GO**.
