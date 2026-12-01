"""Train the optional completion model.

Model: logistic regression. It predicts the chance that a suggestion is
completed from six numbers: the day's mood, energy and stress, and the task's
difficulty, energy requirement and social level. Logistic regression was
chosen because it is simple, fast and each of its coefficients can be read
directly ("more stress -> lower chance").

Evaluation: the data is split by time. The model learns from the first 80% of
days and is tested on the last 20%, which it has never seen, just as it would
be used in real life (learn from the past, predict the future).

It is compared with a baseline that ignores the features and always predicts
the overall completion rate. A useful model must beat that baseline.

Measures:
  accuracy  share of test suggestions where the yes/no guess was right
  AUC       how well the model ranks completed tasks above skipped ones
            (0.5 = no better than chance, 1.0 = perfect)

The model is saved next to its database's name, e.g. data/demo.db ->
models/demo_completion_model.joblib, so a model learned from demo data is
never used on real data.

Usage:
    python experiments/train_model.py                  # your own data (data/app.db)
    python experiments/train_model.py --db data/demo.db
"""

import argparse
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import joblib  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from sklearn.linear_model import LogisticRegression  # noqa: E402
from sklearn.metrics import accuracy_score, roc_auc_score  # noqa: E402

from bass import config, db  # noqa: E402

MIN_ANSWERS = 30


def load_training_data(path):
    rows = db.get_answered_recommendations(path=path)
    data = pd.DataFrame(rows)
    if data.empty:
        return data
    data["completed"] = (data["status"] == db.COMPLETED).astype(int)
    return data


def split_by_time(data, test_share=0.2):
    """Earlier days for training, the most recent days for testing."""
    dates = sorted(data["rec_date"].unique())
    cutoff = dates[int(len(dates) * (1 - test_share))]
    return data[data["rec_date"] < cutoff], data[data["rec_date"] >= cutoff]


def train(path, save_to=None):
    data = load_training_data(path)
    if len(data) < MIN_ANSWERS:
        print(f"Need at least {MIN_ANSWERS} answered suggestions; found {len(data)}.")
        return None
    if data["completed"].nunique() < 2:
        print("All answers are the same (all done or all not done); there is nothing to learn yet.")
        return None

    train_set, test_set = split_by_time(data)
    X_train, y_train = train_set[config.MODEL_FEATURES].to_numpy(float), train_set["completed"].to_numpy()
    X_test, y_test = test_set[config.MODEL_FEATURES].to_numpy(float), test_set["completed"].to_numpy()

    model = LogisticRegression(max_iter=1000)
    model.fit(X_train, y_train)
    prob = model.predict_proba(X_test)[:, 1]

    base_rate = y_train.mean()
    results = {
        "train_answers": len(train_set), "test_answers": len(test_set),
        "accuracy": accuracy_score(y_test, prob >= 0.5),
        "baseline_accuracy": accuracy_score(y_test, np.full(len(y_test), base_rate >= 0.5)),
        "auc": roc_auc_score(y_test, prob) if len(set(y_test)) == 2 else float("nan"),
    }

    print(f"Trained on {results['train_answers']} answers, tested on the {results['test_answers']} most recent.")
    print(f"  Model     accuracy {results['accuracy']:.2f}   AUC {results['auc']:.2f}")
    print(f"  Baseline  accuracy {results['baseline_accuracy']:.2f}   AUC 0.50   (always predicts the overall rate)")
    print("\nCoefficients (positive = more likely to be completed):")
    for name, coef in zip(config.MODEL_FEATURES, model.coef_[0]):
        print(f"  {name:<16} {coef:+.2f}")

    # The saved model learns from all data, now that we know how well it does on unseen days.
    model.fit(data[config.MODEL_FEATURES].to_numpy(float), data["completed"].to_numpy())
    save_to = save_to or config.model_path(path)
    save_to.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": model, "features": config.MODEL_FEATURES, "results": results,
                 "trained_at": datetime.now().isoformat(timespec="seconds")}, save_to)
    print(f"\nSaved to {save_to}")
    return results


def main():
    parser = argparse.ArgumentParser(description="Train the completion model.")
    parser.add_argument("--db", type=Path, default=config.db_path())
    args = parser.parse_args()
    print(f"Database: {args.db}\n")
    train(args.db)


if __name__ == "__main__":
    main()
