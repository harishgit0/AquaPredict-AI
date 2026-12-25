
from pathlib import Path
import xgboost as xgb

MODEL_DIR = Path("models")

for horizon in [1, 2]:

    model_path = MODEL_DIR / f"xgboost_horizon_{horizon}.json"

    model = xgb.Booster()
    model.load_model(str(model_path))

    scores = model.get_score(importance_type="gain")

    print("\n" + "=" * 70)
    print(f"HORIZON {horizon} - TOP 20 FEATURES BY GAIN")
    print("=" * 70)

    if not scores:
        print("No feature importance scores found.")
        continue

    sorted_scores = sorted(
        scores.items(),
        key=lambda item: item[1],
        reverse=True
    )

    for rank, (feature, gain) in enumerate(sorted_scores[:20], start=1):
        print(f"{rank:2}. {feature:45} {gain:.4f}")
