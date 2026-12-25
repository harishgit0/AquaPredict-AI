
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb


# =========================================================
# 1. PROJECT PATHS
# =========================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

SPLIT_DIR = (
    PROJECT_ROOT / "data" / "processed" / "splits_v3"
)

MODEL_DIR = PROJECT_ROOT / "models" / "v3"

REPORT_DIR = PROJECT_ROOT / "reports"

PREDICTION_DIR = (
    PROJECT_ROOT / "data" / "processed" / "predictions_v3"
)

for directory in [
    MODEL_DIR,
    REPORT_DIR,
    PREDICTION_DIR,
]:
    directory.mkdir(
        parents=True,
        exist_ok=True
    )


# =========================================================
# 2. FEATURE CONFIGURATION
# =========================================================

NUMERIC_FEATURES = [
    "Latitude",
    "Longitude",
    "Depth_bgl",
    "RL_m",
    "Water_Level_Lag_1",
    "Water_Level_Lag_2",
    "Water_Level_Lag_3",
    "Water_Level_Lag_4",
    "Water_Level_Change_1",
    "Water_Level_Rate_Per_Day",
    "Rolling_Mean_3",
    "Rolling_Mean_6",
    "Rolling_Std_3",
    "Rolling_Std_6",
    "Previous_Observation_Interval_Days",
    "Historical_Observation_Count",
    "Origin_Year",
    "Origin_Month_Sin",
    "Origin_Month_Cos",
]

CATEGORICAL_FEATURES = [
    "Well_Type",
    "Village",
    "Block",
    "Hyd_Formation",
]

TARGET = "Target_Water_Level"


# =========================================================
# 3. METRIC CALCULATION
# =========================================================

def calculate_metrics(actual, predicted):

    actual = np.asarray(
        actual,
        dtype=float
    )

    predicted = np.asarray(
        predicted,
        dtype=float
    )

    errors = actual - predicted

    mae = np.mean(
        np.abs(errors)
    )

    rmse = np.sqrt(
        np.mean(errors ** 2)
    )

    total_variance = np.sum(
        (actual - np.mean(actual)) ** 2
    )

    if total_variance == 0:
        r2 = np.nan
    else:
        r2 = 1 - (
            np.sum(errors ** 2) / total_variance
        )

    return mae, rmse, r2


# =========================================================
# 4. FEATURE PREPARATION
# =========================================================

def prepare_features(
    train_df,
    validation_df
):

    required = (
        NUMERIC_FEATURES
        + CATEGORICAL_FEATURES
        + [TARGET]
    )

    for column in required:

        if column not in train_df.columns:
            raise ValueError(
                f"Missing training column: {column}"
            )

        if column not in validation_df.columns:
            raise ValueError(
                f"Missing validation column: {column}"
            )

    # Numerical features

    X_train_num = train_df[
        NUMERIC_FEATURES
    ].copy()

    X_val_num = validation_df[
        NUMERIC_FEATURES
    ].copy()

    for column in NUMERIC_FEATURES:

        X_train_num[column] = pd.to_numeric(
            X_train_num[column],
            errors="coerce"
        )

        X_val_num[column] = pd.to_numeric(
            X_val_num[column],
            errors="coerce"
        )

    # Categorical features

    X_train_cat = train_df[
        CATEGORICAL_FEATURES
    ].copy()

    X_val_cat = validation_df[
        CATEGORICAL_FEATURES
    ].copy()

    for column in CATEGORICAL_FEATURES:

        X_train_cat[column] = (
            X_train_cat[column]
            .fillna("Unknown")
            .astype(str)
        )

        X_val_cat[column] = (
            X_val_cat[column]
            .fillna("Unknown")
            .astype(str)
        )

    # One-hot encoding

    X_train_cat = pd.get_dummies(
        X_train_cat,
        columns=CATEGORICAL_FEATURES,
        dtype=np.uint8
    )

    X_val_cat = pd.get_dummies(
        X_val_cat,
        columns=CATEGORICAL_FEATURES,
        dtype=np.uint8
    )

    # Align validation columns with training columns

    X_val_cat = X_val_cat.reindex(
        columns=X_train_cat.columns,
        fill_value=0
    )

    X_train = pd.concat(
        [
            X_train_num.reset_index(drop=True),
            X_train_cat.reset_index(drop=True),
        ],
        axis=1
    )

    X_val = pd.concat(
        [
            X_val_num.reset_index(drop=True),
            X_val_cat.reset_index(drop=True),
        ],
        axis=1
    )

    X_val = X_val[X_train.columns]

    y_train = pd.to_numeric(
        train_df[TARGET],
        errors="coerce"
    )

    y_val = pd.to_numeric(
        validation_df[TARGET],
        errors="coerce"
    )

    if y_train.isna().any() or y_val.isna().any():
        raise ValueError(
            "Missing target values detected."
        )

    # XGBoost supports NaN, but not infinity.

    if np.isinf(
        X_train.select_dtypes(include="number")
    ).any().any():

        raise ValueError(
            "Infinite values found in training features."
        )

    if np.isinf(
        X_val.select_dtypes(include="number")
    ).any().any():

        raise ValueError(
            "Infinite values found in validation features."
        )

    return (
        X_train,
        X_val,
        y_train,
        y_val
    )


# =========================================================
# 5. TRAIN ONE HORIZON
# =========================================================

def train_horizon(horizon):

    print(f"\nHORIZON {horizon}")
    print("=" * 65)

    train_path = (
        SPLIT_DIR / f"horizon_{horizon}_train.csv"
    )

    validation_path = (
        SPLIT_DIR / f"horizon_{horizon}_validation.csv"
    )

    if not train_path.exists():
        raise FileNotFoundError(
            f"Training file not found: {train_path}"
        )

    if not validation_path.exists():
        raise FileNotFoundError(
            f"Validation file not found: {validation_path}"
        )

    train_df = pd.read_csv(
        train_path,
        low_memory=False
    )

    validation_df = pd.read_csv(
        validation_path,
        low_memory=False
    )

    print(
        f"Training samples   : {len(train_df)}"
    )

    print(
        f"Validation samples : {len(validation_df)}"
    )

    X_train, X_val, y_train, y_val = prepare_features(
        train_df,
        validation_df
    )

    print(
        f"Model input features: {X_train.shape[1]}"
    )

    dtrain = xgb.DMatrix(
        X_train,
        label=y_train,
        missing=np.nan
    )

    dval = xgb.DMatrix(
        X_val,
        label=y_val,
        missing=np.nan
    )

    # Same parameters as the v2 experiment.

    params = {
        "objective": "reg:squarederror",
        "eval_metric": "rmse",
        "tree_method": "hist",
        "learning_rate": 0.03,
        "max_depth": 5,
        "min_child_weight": 5,
        "subsample": 0.8,
        "colsample_bytree": 0.8,
        "reg_lambda": 5.0,
        "seed": 42,
        "nthread": -1,
    }

    model = xgb.train(
        params=params,
        dtrain=dtrain,
        num_boost_round=1500,
        evals=[
            (dtrain, "train"),
            (dval, "validation"),
        ],
        early_stopping_rounds=50,
        verbose_eval=False
    )

    predictions = model.predict(
        dval,
        iteration_range=(
            0,
            model.best_iteration + 1
        )
    )

    mae, rmse, r2 = calculate_metrics(
        y_val,
        predictions
    )

    # Persistence baseline

    persistence_predictions = pd.to_numeric(
        validation_df["Water_Level_Lag_1"],
        errors="coerce"
    ).to_numpy(dtype=float)

    if not np.isfinite(persistence_predictions).all():
        raise ValueError(
            "Invalid persistence predictions found."
        )

    baseline_mae, baseline_rmse, baseline_r2 = (
        calculate_metrics(
            y_val,
            persistence_predictions
        )
    )

    mae_improvement = (
        (baseline_mae - mae) / baseline_mae * 100
        if baseline_mae != 0
        else np.nan
    )

    print("\nXGBOOST V3 VALIDATION RESULTS")
    print("-" * 65)

    print(
        f"Best boosting iteration: {model.best_iteration}"
    )

    print(f"MAE : {mae:.4f}")
    print(f"RMSE: {rmse:.4f}")
    print(f"R2  : {r2:.4f}")

    print("\nPERSISTENCE COMPARISON")
    print("-" * 65)

    print(f"Baseline MAE : {baseline_mae:.4f}")
    print(f"XGBoost MAE  : {mae:.4f}")

    print(
        f"MAE improvement: {mae_improvement:.2f}%"
    )

    # Save v3 model

    model_path = (
        MODEL_DIR / f"xgboost_horizon_{horizon}_v3.json"
    )

    model.save_model(
        str(model_path)
    )

    # Save v3 validation predictions

    predictions_df = pd.DataFrame({
        "Origin_Date": validation_df["Origin_Date"],
        "Target_Date": validation_df["Target_Date"],
        "Block": validation_df["Block"],
        "Actual": y_val.to_numpy(),
        "Persistence_Prediction": persistence_predictions,
        "XGBoost_Prediction": predictions,
        "Prediction_Error": (
            y_val.to_numpy() - predictions
        ),
    })

    prediction_path = (
        PREDICTION_DIR
        / f"xgboost_horizon_{horizon}_validation_v3.csv"
    )

    predictions_df.to_csv(
        prediction_path,
        index=False
    )

    return {
        "Horizon": horizon,
        "Samples": len(validation_df),
        "Features": X_train.shape[1],
        "Best_Iteration": model.best_iteration,
        "XGBoost_MAE": mae,
        "XGBoost_RMSE": rmse,
        "XGBoost_R2": r2,
        "Persistence_MAE": baseline_mae,
        "Persistence_RMSE": baseline_rmse,
        "Persistence_R2": baseline_r2,
        "MAE_Improvement_Percent": mae_improvement,
    }


# =========================================================
# 6. MAIN
# =========================================================

def main():

    print("\nAQUAPREDICT AI - XGBOOST BASELINE V3")
    print("=" * 65)

    print(
        f"Project root: {PROJECT_ROOT}"
    )

    print(
        f"XGBoost version: {xgb.__version__}"
    )

    print(
        f"Input split directory: {SPLIT_DIR}"
    )

    results = []

    for horizon in [1, 2]:

        results.append(
            train_horizon(horizon)
        )

    results_df = pd.DataFrame(
        results
    )

    report_path = (
        REPORT_DIR / "xgboost_validation_report_v3.txt"
    )

    report = [
        "AQUAPREDICT AI - XGBOOST VALIDATION REPORT V3",
        "=" * 65,
        "",
        f"XGBoost version: {xgb.__version__}",
        "Dataset: standardized v3 temporal features",
        "Training: chronological training split",
        "Evaluation: chronological validation split",
        "Test data: NOT used",
        "Target: Target_Water_Level",
        "",
        "Model configuration:",
        str({
            "learning_rate": 0.03,
            "max_depth": 5,
            "min_child_weight": 5,
            "subsample": 0.8,
            "colsample_bytree": 0.8,
            "reg_lambda": 5.0,
            "seed": 42,
            "early_stopping_rounds": 50,
            "num_boost_round": 1500,
        }),
        "",
        results_df.to_string(index=False),
        "",
        "OUTPUT MODEL DIRECTORY",
        str(MODEL_DIR),
        "",
        "OUTPUT PREDICTION DIRECTORY",
        str(PREDICTION_DIR),
    ]

    report_path.write_text(
        "\n".join(report),
        encoding="utf-8"
    )

    print("\n" + "=" * 65)
    print("XGBOOST V3 TRAINING COMPLETED")

    print(
        f"Report: {report_path}"
    )

    print(
        f"Models: {MODEL_DIR}"
    )

    print(
        f"Predictions: {PREDICTION_DIR}"
    )


if __name__ == "__main__":
    main()
