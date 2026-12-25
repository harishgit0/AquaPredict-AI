
from pathlib import Path

import numpy as np
import pandas as pd
import xgboost as xgb

from src.models.train_xgboost_baseline import (
    SPLIT_DIR,
    MODEL_DIR,
    PREDICTION_DIR,
    prepare_features,
)


def main():
    print("=" * 70)
    print("AQUAPREDICT AI - MODEL REPRODUCIBILITY AUDIT")
    print("=" * 70)

    for horizon in [1, 2]:
        print(f"\nHORIZON {horizon}")
        print("-" * 50)

        train_df = pd.read_csv(
            SPLIT_DIR / f"horizon_{horizon}_train.csv"
        )

        test_df = pd.read_csv(
            SPLIT_DIR / f"horizon_{horizon}_test.csv"
        )

        saved_predictions = pd.read_csv(
            PREDICTION_DIR
            / f"final_horizon_{horizon}_test_predictions_v3.csv"
        )

        model_path = (
            MODEL_DIR / f"xgboost_horizon_{horizon}_v3.json"
        )

        model = xgb.Booster()
        model.load_model(str(model_path))

        best_iteration = int(model.attr("best_iteration"))

        X_train, X_test, _, _ = prepare_features(
            train_df, test_df
        )

        dtest = xgb.DMatrix(X_test)

        reproduced = model.predict(
            dtest,
            iteration_range=(0, best_iteration + 1),
        )

        saved = saved_predictions[
            "XGBoost_Prediction"
        ].to_numpy()

        if len(reproduced) != len(saved):
            raise ValueError(
                f"H{horizon}: Prediction count mismatch."
            )

        max_difference = float(
            np.max(np.abs(reproduced - saved))
        )

        matches = np.allclose(
            reproduced,
            saved,
            rtol=1e-6,
            atol=1e-6,
        )

        print(f"Model loaded          : Yes")
        print(f"Best iteration        : {best_iteration}")
        print(f"Training features     : {X_train.shape[1]}")
        print(f"Test predictions      : {len(reproduced)}")
        print(f"Maximum difference    : {max_difference:.12f}")
        print(f"Predictions reproduce : {matches}")

        if not matches:
            raise AssertionError(
                f"H{horizon}: Saved predictions do not reproduce."
            )

    print("\n" + "=" * 70)
    print("REPRODUCIBILITY AUDIT PASSED")
    print("=" * 70)


if __name__ == "__main__":
    main()
