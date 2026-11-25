import argparse
import csv
import hashlib
import json
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from fabric_dataset import ROOT, FabricDataset
from fabric_model import FabricCNN


def metrics(scores, labels, threshold):
    predicted = scores >= threshold
    actual = labels.bool()
    tn = int(((~predicted) & (~actual)).sum())
    fp = int((predicted & (~actual)).sum())
    fn = int(((~predicted) & actual).sum())
    tp = int((predicted & actual).sum())
    return {
        "threshold": threshold,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "accuracy": (tp + tn) / len(labels),
        "tn": tn, "fp": fp, "fn": fn, "tp": tp,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    args = parser.parse_args()
    checkpoint_path = args.checkpoint.resolve()
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    config = checkpoint["config"]
    manifest_hash = hashlib.sha256((ROOT / "data/inspection/manifest.json").read_bytes()).hexdigest()
    split_hash = hashlib.sha256((ROOT / "data/splits/validation.csv").read_bytes()).hexdigest()
    if manifest_hash != config["manifest_sha256"] or split_hash != config["split_sha256"]["validation"]:
        raise ValueError("Dataset or validation split differs from the checkpoint.")
    dataset = FabricDataset("validation")
    loader = DataLoader(dataset, batch_size=64, shuffle=False, num_workers=0)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = FabricCNN().to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    scores, labels = [], []
    with torch.inference_mode():
        for images, batch_labels in loader:
            scores.append(model(images.to(device)).sigmoid().cpu())
            labels.append(batch_labels)
    scores, labels = torch.cat(scores), torch.cat(labels)
    if not torch.isfinite(scores).all():
        raise ValueError("Model produced non-finite scores.")
    candidates = [metrics(scores, labels, value / 100) for value in range(1, 100)]
    # On F1 ties prefer the threshold closest to 0.5, then the lower threshold.
    best = max(candidates, key=lambda row: (row["f1"], -abs(row["threshold"] - 0.5), -row["threshold"]))
    report = {
        "subset": "validation", "samples": len(dataset),
        "checkpoint_epoch": checkpoint["epoch"],
        "checkpoint_sha256": hashlib.sha256(checkpoint_path.read_bytes()).hexdigest(),
        "manifest_sha256": manifest_hash, "validation_split_sha256": split_hash,
        "selection": "Maximum validation F1 over 0.01 to 0.99 in steps of 0.01; ties nearest 0.5 then lower",
        "baseline": metrics(scores, labels, 0.5), "selected": best,
        "confusion_matrix": [[best["tn"], best["fp"]], [best["fn"], best["tp"]]],
        "matrix_order": "Rows actual, columns predicted; normal then defective",
        "note": "Validation was used for selection; these are not unbiased test results. Sigmoid scores are not calibrated probabilities.",
    }
    output = checkpoint_path.parent
    with (output / "thresholds.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(candidates[0]))
        writer.writeheader()
        writer.writerows(candidates)
    with (output / "validation_predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["path", "class", "label", "score", "prediction"])
        for row, score, label in zip(dataset.rows, scores.tolist(), labels.tolist()):
            writer.writerow([row["path"], row["class"], label, score, int(score >= best["threshold"])])
    (output / "threshold_selection.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Reports saved to: {output}")
    print("Test subset was not loaded or evaluated. Checkpoint weights were not changed.")


if __name__ == "__main__":
    main()
