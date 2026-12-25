
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt


PROJECT_ROOT = Path(__file__).resolve().parents[2]

PREDICTION_DIR = (
    PROJECT_ROOT / "data" / "processed" / "predictions_v3"
)

REPORT_DIR = PROJECT_ROOT / "reports"
FIGURE_DIR = REPORT_DIR / "figures"

FIGURE_DIR.mkdir(parents=True, exist_ok=True)


FILES = {
    1: PREDICTION_DIR / "final_horizon_1_test_predictions_v3.csv",
    2: PREDICTION_DIR / "final_horizon_2_test_predictions_v3.csv",
}


def load_predictions():
    predictions = {}

    for horizon, path in FILES.items():
        if not path.exists():
            raise FileNotFoundError(f"Missing file: {path}")

        df = pd.read_csv(path)

        required = [
            "Actual",
            "XGBoost_Prediction",
            "Persistence_Prediction",
            "Selected_Prediction",
        ]

        missing = [col for col in required if col not in df.columns]

        if missing:
            raise ValueError(
                f"H{horizon}: Missing columns: {missing}"
            )

        predictions[horizon] = df

    return predictions


def plot_actual_vs_predicted(predictions):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    for ax, (horizon, df) in zip(axes, predictions.items()):
        actual = df["Actual"]
        predicted = df["Selected_Prediction"]

        ax.scatter(actual, predicted, alpha=0.45)

        lower = min(actual.min(), predicted.min())
        upper = max(actual.max(), predicted.max())

        ax.plot(
            [lower, upper],
            [lower, upper],
            linestyle="--",
        )

        ax.set_title(f"Horizon {horizon}")
        ax.set_xlabel("Actual Water Level")
        ax.set_ylabel("Selected Strategy Prediction")
        ax.grid(alpha=0.25)

    fig.suptitle("Actual vs Predicted - Untouched Test Set")
    fig.tight_layout()

    path = FIGURE_DIR / "actual_vs_predicted_test_v3.png"
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {path}")


def plot_error_distributions(predictions):
    fig, axes = plt.subplots(1, 2, figsize=(13, 5))

    for ax, (horizon, df) in zip(axes, predictions.items()):
        xgb_error = (
            df["Actual"] - df["XGBoost_Prediction"]
        )

        persistence_error = (
            df["Actual"] - df["Persistence_Prediction"]
        )

        ax.hist(
            xgb_error,
            bins=35,
            alpha=0.55,
            label="XGBoost",
        )

        ax.hist(
            persistence_error,
            bins=35,
            alpha=0.55,
            label="Persistence",
        )

        ax.axvline(0, linestyle="--")
        ax.set_title(f"Horizon {horizon}")
        ax.set_xlabel("Actual - Predicted")
        ax.set_ylabel("Number of Predictions")
        ax.legend()
        ax.grid(alpha=0.25)

    fig.suptitle("Test Prediction Error Distributions")
    fig.tight_layout()

    path = FIGURE_DIR / "test_error_distributions_v3.png"
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {path}")


def plot_mae_comparison(predictions):
    horizons = ["H1", "H2"]

    xgb_mae = []
    persistence_mae = []
    selected_mae = []

    for horizon in [1, 2]:
        df = predictions[horizon]

        xgb_mae.append(
            np.mean(
                np.abs(
                    df["Actual"] - df["XGBoost_Prediction"]
                )
            )
        )

        persistence_mae.append(
            np.mean(
                np.abs(
                    df["Actual"] - df["Persistence_Prediction"]
                )
            )
        )

        selected_mae.append(
            np.mean(
                np.abs(
                    df["Actual"] - df["Selected_Prediction"]
                )
            )
        )

    x = np.arange(len(horizons))
    width = 0.25

    fig, ax = plt.subplots(figsize=(9, 5))

    ax.bar(
        x - width,
        xgb_mae,
        width,
        label="XGBoost",
    )

    ax.bar(
        x,
        persistence_mae,
        width,
        label="Persistence",
    )

    ax.bar(
        x + width,
        selected_mae,
        width,
        label="Selected Strategy",
    )

    ax.set_xticks(x)
    ax.set_xticklabels(horizons)
    ax.set_ylabel("Mean Absolute Error")
    ax.set_title("Test MAE Comparison")
    ax.legend()
    ax.grid(axis="y", alpha=0.25)

    fig.tight_layout()

    path = FIGURE_DIR / "test_mae_comparison_v3.png"
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)

    print(f"Saved: {path}")


def main():
    print("=" * 70)
    print("AQUAPREDICT AI - FINAL TEST VISUALIZATIONS")
    print("=" * 70)

    predictions = load_predictions()

    plot_actual_vs_predicted(predictions)
    plot_error_distributions(predictions)
    plot_mae_comparison(predictions)

    print("\nAll visualizations created successfully.")
    print(f"Output directory: {FIGURE_DIR}")


if __name__ == "__main__":
    main()
