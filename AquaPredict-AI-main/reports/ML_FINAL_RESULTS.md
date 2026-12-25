# AquaPredict AI — Final ML Results

## 1. Overview

AquaPredict AI uses historical groundwater observations from Ajmer district, Rajasthan, to forecast future recorded Water Level values.

Data source: National Water Data Portal (NWDP), National Water Informatics Centre, Ministry of Jal Shakti, Government of India.

## 2. Dataset Preparation

- Original Ajmer records: 9,011.
- Curated records: 9,011.
- Identified provisional wells: 476.
- Unresolved well-type records excluded from forecasting: 10.
- Duplicate well-date records: 0.

Provisional well identities were constructed using available coordinates and well-type metadata. They are not verified official monitoring-station identifiers.

## 3. Forecasting Horizons

| Horizon | Definition | Maximum retained interval |
|---|---|---:|
| H1 | Next recorded observation | 250 days |
| H2 | Second next recorded observation | 400 days |

After filtering:
- H1: 7,865 samples.
- H2: 7,296 samples.

These are observation-based horizons, not fixed monthly forecasts.

## 4. Chronological Data Splits

| Horizon | Split | Samples |
|---|---|---:|
| H1 | Train | 5,065 |
| H1 | Validation | 1,068 |
| H1 | Test | 1,732 |
| H2 | Train | 4,617 |
| H2 | Validation | 1,034 |
| H2 | Test | 1,645 |

The test period was kept separate from model training and validation-based model selection.

The evaluation concerns later-period predictions for previously observed wells, not generalization to entirely unseen wells.

## 5. Feature Engineering

Features include:
- Latitude and longitude.
- Well type, depth, village, block, and hydrogeological formation.
- Historical Water Level lags (1–4).
- Historical changes and rate of change.
- Rolling means and standard deviations.
- Previous observation interval.
- Historical observation count.
- Year and cyclical month features.

Categorical encoding was fitted using training data only. Missing numerical values were retained where appropriate for XGBoost. Infinite values were rejected.

## 6. Models

### XGBoost

Separate models were trained for H1 and H2.

Key parameters:
- Learning rate: 0.03
- Maximum depth: 5
- Minimum child weight: 5
- Subsample: 0.8
- Column sampling: 0.8
- L2 regularization: 5
- Maximum boosting rounds: 1,500
- Early stopping: 50 rounds
- Random seed: 42

Best boosting iterations:
- H1: 267
- H2: 230

### Persistence Baseline

The persistence model predicts the most recently observed Water Level:

`Prediction = Water_Level_Lag_1`

## 7. Validation Results and Model Selection

Model selection was based on validation MAE.

| Horizon | Method | Validation MAE |
|---|---|---:|
| H1 | XGBoost | 2.7177 |
| H1 | Persistence | 4.7865 |
| H2 | XGBoost | 3.0755 |
| H2 | Persistence | 2.4830 |

Frozen model selection:
- H1: XGBoost.
- H2: Persistence.

The choices were made before evaluating the untouched test set.

## 8. Final Untouched Test Results

| Horizon | Method | Samples | MAE | RMSE | R² | Bias |
|---|---|---:|---:|---:|---:|---:|
| H1 | XGBoost | 1,732 | 3.0788 | 4.7797 | 0.7751 | -0.3713 |
| H1 | Persistence | 1,732 | 6.0259 | 8.2977 | 0.3222 | -1.9289 |
| H2 | XGBoost | 1,645 | 3.1183 | 4.7489 | 0.7746 | -0.3398 |
| H2 | Persistence | 1,645 | 3.0209 | 4.7501 | 0.7745 | -1.2257 |

Bias is calculated as Actual minus Predicted. Negative bias indicates average overprediction.

### Selected strategies

| Horizon | Selected method | Test MAE | Test RMSE | Test R² |
|---|---|---:|---:|---:|
| H1 | XGBoost | 3.0788 | 4.7797 | 0.7751 |
| H2 | Persistence | 3.0209 | 4.7501 | 0.7745 |

H1 XGBoost reduces test MAE by approximately 48.9% relative to persistence.

H2 persistence narrowly outperforms XGBoost on MAE. The validation-based selection was retained without changing strategy based on test results.

## 9. Evaluation Visualizations

Generated from untouched test predictions:

1. `figures/actual_vs_predicted_test_v3.png`
2. `figures/test_error_distributions_v3.png`
3. `figures/test_mae_comparison_v3.png`

## 10. Diagnostic Findings

Validation diagnostics identified:
- Higher target values were less represented in training than in validation.
- Prediction errors generally increased for higher recorded Water Level values.
- XGBoost underpredicted some large increases.
- H2 frequently exhibited direction reversals between intermediate observations.
- Persistence performed better than XGBoost across the examined H2 reversal groups.

Intermediate and future observations were used only for retrospective error analysis, not as model inputs.

## 11. Limitations

1. The physical interpretation and unit of the monthly dataset's Water Level field have not been independently confirmed. Results therefore describe recorded Water Level values without asserting groundwater depth, elevation, depletion, or recharge.
2. The source data does not provide consistent monthly observation intervals.
3. Provisional well IDs are not independently verified official station identities.
4. Test evaluation covers previously observed wells, not entirely unseen wells.
5. Some unusually high readings were verified against original source records, but their physical accuracy has not been independently established.
6. Forecasts are decision-support estimates and do not replace field measurements or hydrogeological assessment.

## 12. Conclusion

The final ML pipeline demonstrates horizon-specific model selection.

XGBoost substantially improves over persistence for H1, while persistence remains marginally better for H2. The selected strategies achieve test R² values of approximately 0.775 for both horizons.

The project provides a reproducible chronological forecasting workflow, a meaningful baseline comparison, untouched test evaluation, and documented scientific limitations.

Further work should prioritize verified well identities, confirmed measurement semantics, improved high-value observation coverage, and evaluation across unseen wells and additional districts.
