
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from src.models.train_xgboost_baseline import (
    SPLIT_DIR,
    MODEL_DIR,
    REPORT_DIR,
    PREDICTION_DIR,
    prepare_features,
)


PROJECT_ROOT = Path(__file__).resolve().parents[2]

SELECTED_STRATEGY = {
    1: "XGBoost",
    2: "Persistence",
}


def calculate_metrics(actual, predicted):
    actual = np.asarray(actual, dtype=float)
    predicted = np.asarray(predicted, dtype=float)

    errors = actual - predicted

    mae = np.mean(np.abs(errors))
    rmse = np.sqrt(np.mean(errors ** 2))

    total_variance = np.sum((actual - actual.mean()) ** 2)

    r2 = (
        1 - np.sum(errors ** 2) / total_variance
        if total_variance > 0
        else np.nan
    )

    bias = np.mean(errors)

    return {
        "MAE": mae,
        "RMSE": rmse,
        "R2": r2,
        "Bias": bias,
    }


def evaluate_horizon(horizon):

    print(f"\nHORIZON {horizon}")
    print("=" * 65)

    train_path = SPLIT_DIR / f"horizon_{horizon}_train.csv"
    test_path = SPLIT_DIR / f"horizon_{horizon}_test.csv"

    model_path = (
        MODEL_DIR / f"xgboost_horizon_{horizon}_v3.json"
    )

    if not train_path.exists():
        raise FileNotFoundError(train_path)

    if not test_path.exists():
        raise FileNotFoundError(test_path)

    if not model_path.exists():
        raise FileNotFoundError(model_path)

    train_df = pd.read_csv(train_path, low_memory=False)
    test_df = pd.read_csv(test_path, low_memory=False)

    print(f"Training rows: {len(train_df)}")
    print(f"Test rows    : {len(test_df)}")

    # Use training-only categorical vocabulary.
    X_train, X_test, _, y_test = prepare_features(
        train_df,
        test_df,
    )

    if X_train.columns.tolist() != X_test.columns.tolist():
        raise ValueError("Training and test feature columns differ.")

    dtest = xgb.DMatrix(
        X_test,
        missing=np.nan,
    )

    model = xgb.Booster()
    model.load_model(str(model_path))

    # Reuse the validation-selected best iteration.
    best_iteration_text = model.attr("best_iteration")

    if best_iteration_text is None:
        raise ValueError(
            f"Saved model has no best_iteration attribute: {model_path}"
        )

    best_iteration = int(best_iteration_text)

    predictions = model.predict(
        dtest,
        iteration_range=(0, best_iteration + 1),
    )

    persistence_predictions = pd.to_numeric(
        test_df["Water_Level_Lag_1"],
        errors="coerce",
    ).to_numpy(dtype=float)

    actual = y_test.to_numpy(dtype=float)

    if not np.isfinite(predictions).all():
        raise ValueError("Non-finite XGBoost predictions.")

    if not np.isfinite(persistence_predictions).all():
        raise ValueError("Non-finite persistence predictions.")

    if not np.isfinite(actual).all():
        raise ValueError("Non-finite actual target values.")

    xgb_metrics = calculate_metrics(actual, predictions)

    persistence_metrics = calculate_metrics(
        actual,
        persistence_predictions,
    )

    selected = SELECTED_STRATEGY[horizon]

    selected_predictions = (
        predictions
        if selected == "XGBoost"
        else persistence_predictions
    )

    selected_metrics = (
        xgb_metrics
        if selected == "XGBoost"
        else persistence_metrics
    )

    print(f"Best boosting iteration: {best_iteration}")
    print(f"Features used          : {X_test.shape[1]}")

    print("\nXGBOOST TEST RESULTS")
    for name, value in xgb_metrics.items():
        print(f"{name:8}: {value:.4f}")

    print("\nPERSISTENCE TEST RESULTS")
    for name, value in persistence_metrics.items():
        print(f"{name:8}: {value:.4f}")

    print(f"\nFROZEN SELECTED STRATEGY: {selected}")
    for name, value in selected_metrics.items():
        print(f"{name:8}: {value:.4f}")

    result_rows = []

    for method, metrics in [
        ("XGBoost", xgb_metrics),
        ("Persistence", persistence_metrics),
    ]:
        result_rows.append({
            "Horizon": horizon,
            "Method": method,
            "Samples": len(test_df),
            **metrics,
            "Selected_Strategy": method == selected,
            "Best_Iteration": best_iteration,
        })

    prediction_df = pd.DataFrame({
        "Origin_Date": test_df["Origin_Date"].to_numpy(),
        "Target_Date": test_df["Target_Date"].to_numpy(),
        "Block": test_df["Block"].to_numpy(),
        "Actual": actual,
        "XGBoost_Prediction": predictions,
        "Persistence_Prediction": persistence_predictions,
        "Selected_Strategy": selected,
        "Selected_Prediction": selected_predictions,
        "Selected_Error": actual - selected_predictions,
    })

    prediction_path = (
        PREDICTION_DIR
        / f"final_horizon_{horizon}_test_predictions_v3.csv"
    )

    prediction_df.to_csv(prediction_path, index=False)

    return result_rows


def main():

    print("=" * 75)
    print("AQUAPREDICT AI - FINAL UNTOUCHED TEST EVALUATION")
    print("=" * 75)

    print("\nFrozen validation-based strategy:")
    print("H1: XGBoost")
    print("H2: Persistence")

    all_results = []

    for horizon in [1, 2]:
        all_results.extend(evaluate_horizon(horizon))

    results_df = pd.DataFrame(all_results)

    report_path = REPORT_DIR / "final_test_evaluation_v3.csv"

    results_df.to_csv(report_path, index=False)

    print("\n" + "=" * 75)
    print("FINAL TEST COMPARISON")
    print("=" * 75)

    print(
        results_df[
            [
                "Horizon",
                "Method",
                "Samples",
                "MAE",
                "RMSE",
                "R2",
                "Bias",
                "Selected_Strategy",
            ]
        ].round(4).to_string(index=False)
    )

    print(f"\nReport saved: {report_path}")

    print("\nTest prediction files:")
    print(
        PREDICTION_DIR
        / "final_horizon_1_test_predictions_v3.csv"
    )
    print(
        PREDICTION_DIR
        / "final_horizon_2_test_predictions_v3.csv"
    )


if __name__ == "__main__":
    main()
