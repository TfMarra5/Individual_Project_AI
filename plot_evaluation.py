import argparse
import csv
import hashlib
import io
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np


ROOT = Path(__file__).resolve().parent
DEFAULT_RUN = ROOT / "models" / "run_20261125T200445_061427Z"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha256(data):
    return hashlib.sha256(data).hexdigest()


def roc_from_scores(labels, scores):
    # Process equal scores together so ties do not depend on row order.
    order = np.argsort(-scores, kind="stable")
    ordered_scores = scores[order]
    ordered_labels = labels[order]

    group_ends = np.r_[
        np.flatnonzero(np.diff(ordered_scores) != 0),
        len(scores) - 1,
    ]
    true_positives = np.cumsum(ordered_labels)[group_ends]
    false_positives = group_ends + 1 - true_positives

    positives = int(labels.sum())
    negatives = len(labels) - positives
    tpr = np.r_[0.0, true_positives / positives]
    fpr = np.r_[0.0, false_positives / negatives]

    auc = float(np.sum(np.diff(fpr) * (tpr[1:] + tpr[:-1]) / 2))
    return fpr, tpr, auc


def main():
    parser = argparse.ArgumentParser(
        description="Plot saved training and test results without inference."
    )
    parser.add_argument("--run-dir", type=Path, default=DEFAULT_RUN)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=ROOT / "docs" / "figures" / "baseline",
    )
    args = parser.parse_args()
    run = args.run_dir
    output = args.output_dir

    filenames = (
        "history.json",
        "test_evaluation.json",
        "test_predictions.csv",
        "threshold_selection.json",
    )
    raw = {name: (run / name).read_bytes() for name in filenames}
    history = json.loads(raw["history.json"])
    report = json.loads(raw["test_evaluation.json"])
    selection = json.loads(raw["threshold_selection.json"])

    require(report["subset"] == "test", "Expected a test evaluation report.")
    require(
        selection["subset"] == "validation",
        "The threshold must have been selected on validation.",
    )

    checkpoint_hash = sha256((run / "best.pt").read_bytes())
    require(
        checkpoint_hash
        == report["checkpoint_sha256"]
        == selection["checkpoint_sha256"],
        "Checkpoint hashes do not match.",
    )
    require(
        sha256(raw["threshold_selection.json"])
        == report["threshold_selection_sha256"],
        "Threshold report differs from the one used for test evaluation.",
    )

    selected_epoch = int(report["checkpoint_epoch"])
    require(
        selected_epoch == selection["checkpoint_epoch"],
        "Checkpoint epochs do not match.",
    )

    threshold = float(report["metrics"]["threshold"])
    require(
        np.isfinite(threshold)
        and 0 < threshold < 1
        and threshold == float(selection["selected"]["threshold"]),
        "Invalid or mismatched threshold.",
    )

    # Read saved predictions; do not load or run the model.
    rows = list(csv.DictReader(
        io.StringIO(raw["test_predictions.csv"].decode("utf-8-sig"))
    ))
    require(len(rows) == report["samples"], "Sample count does not match.")
    require(
        len({row["path"] for row in rows}) == len(rows),
        "Duplicate image paths in prediction CSV.",
    )

    labels = np.array([int(row["label"]) for row in rows])
    scores = np.array([float(row["score"]) for row in rows])
    predictions = np.array([int(row["prediction"]) for row in rows])

    require(set(labels.tolist()) == {0, 1}, "Expected both binary classes.")
    require(
        np.isfinite(scores).all()
        and ((scores >= 0) & (scores <= 1)).all(),
        "Invalid prediction scores.",
    )
    require(
        np.array_equal(predictions, (scores >= threshold).astype(int)),
        "CSV predictions do not match the fixed threshold.",
    )

    tn = int(np.sum((labels == 0) & (predictions == 0)))
    fp = int(np.sum((labels == 0) & (predictions == 1)))
    fn = int(np.sum((labels == 1) & (predictions == 0)))
    tp = int(np.sum((labels == 1) & (predictions == 1)))
    matrix = np.array([[tn, fp], [fn, tp]])

    require(
        np.array_equal(matrix, np.array(report["confusion_matrix"])),
        "Confusion matrix does not match the evaluation report.",
    )
    require(
        [tn, fp, fn, tp]
        == [report["metrics"][key] for key in ("tn", "fp", "fn", "tp")],
        "Confusion counts do not match the report metrics.",
    )

    epochs = [int(entry["epoch"]) for entry in history]
    train_loss = np.array([entry["train"]["loss"] for entry in history])
    validation_loss = np.array([
        entry["validation"]["loss"] for entry in history
    ])

    require(
        epochs == sorted(set(epochs)) and selected_epoch in epochs,
        "Invalid training epoch sequence.",
    )
    require(
        np.isfinite(train_loss).all()
        and np.isfinite(validation_loss).all(),
        "Non-finite training or validation loss.",
    )

    fpr, tpr, auc = roc_from_scores(labels, scores)
    fixed_fpr = fp / (fp + tn)
    fixed_tpr = tp / (tp + fn)
    output.mkdir(parents=True, exist_ok=True)

    def save(figure, filename):
        figure.tight_layout()
        destination = output / filename
        figure.savefig(destination, dpi=180, facecolor="white")
        plt.close(figure)
        print(f"Saved: {destination}")

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.plot(epochs, train_loss, label="Training", color="#2563eb")
    ax.plot(epochs, validation_loss, label="Validation", color="#ea580c")
    ax.axvline(
        selected_epoch,
        color="#475569",
        linestyle="--",
        label=f"Selected checkpoint: epoch {selected_epoch}",
    )
    ax.set(
        title="Training and validation loss",
        xlabel="Epoch",
        ylabel="Saved BCEWithLogitsLoss",
    )
    ax.set_xticks(epochs[::max(1, len(epochs) // 10)])
    ax.grid(alpha=0.2)
    ax.legend()
    save(fig, "training_validation_loss.png")

    fig, ax = plt.subplots(figsize=(6, 5))
    displayed = ax.imshow(matrix, cmap="Blues", vmin=0)
    fig.colorbar(displayed, ax=ax, label="Number of patches")
    ax.set_xticks([0, 1], labels=["Normal", "Defective"])
    ax.set_yticks([0, 1], labels=["Normal", "Defective"])
    ax.set(
        title=f"Test confusion matrix | threshold {threshold:.2f}",
        xlabel="Predicted class",
        ylabel="Actual class",
    )
    names = (("TN", "FP"), ("FN", "TP"))
    for row in range(2):
        for column in range(2):
            count = matrix[row, column]
            ax.text(
                column,
                row,
                f"{names[row][column]}\n{count:,}",
                ha="center",
                va="center",
                fontsize=14,
                color="white" if count > matrix.max() / 2 else "black",
            )
    save(fig, "test_confusion_matrix.png")

    fig, ax = plt.subplots(figsize=(6, 6))
    ax.plot(fpr, tpr, color="#2563eb", label=f"Test ROC | AUC = {auc:.4f}")
    ax.plot([0, 1], [0, 1], "--", color="#94a3b8", label="Chance reference")
    ax.scatter(
        [fixed_fpr],
        [fixed_tpr],
        color="#ea580c",
        s=65,
        zorder=3,
        label=f"Fixed threshold {threshold:.2f}",
    )
    ax.set(
        title="Test ROC curve | defective is positive",
        xlabel="False positive rate",
        ylabel="True positive rate (recall)",
        xlim=(0, 1),
        ylim=(0, 1.02),
    )
    ax.grid(alpha=0.2)
    ax.legend(loc="lower right")
    save(fig, "test_roc_curve.png")

    summary = {
        "run": run.name,
        "subset": "test",
        "samples": len(rows),
        "checkpoint_epoch": selected_epoch,
        "checkpoint_sha256": checkpoint_hash,
        "fixed_threshold": threshold,
        "roc_auc": auc,
        "tpr_at_fixed_threshold": fixed_tpr,
        "fpr_at_fixed_threshold": fixed_fpr,
        "confusion_matrix": matrix.tolist(),
        "source_sha256": {
            name: sha256(content) for name, content in raw.items()
        },
        "note": (
            "Figures and AUC computed from saved results. "
            "No training, inference or threshold selection performed."
        ),
    }
    summary_path = output / "figures_summary.json"
    summary_path.write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf-8"
    )

    print(f"Saved: {summary_path}")
    print(f"Test ROC AUC: {auc:.6f}")
    print(f"Fixed threshold: {threshold:.2f}")
    print(f"TPR / recall: {fixed_tpr:.6f}")
    print(f"FPR: {fixed_fpr:.6f}")
    print(f"Confusion matrix: {matrix.tolist()}")


if __name__ == "__main__":
    main()