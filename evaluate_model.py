import argparse
import csv
import hashlib
import json
from pathlib import Path

import torch
from torch.utils.data import DataLoader

from fabric_dataset import ROOT, FabricDataset
from fabric_model import FabricCNN
from prepare_splits import split_records
from tune_threshold import metrics


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--checkpoint", type=Path, required=True)
    args = parser.parse_args()
    checkpoint_path = args.checkpoint.resolve()
    output = checkpoint_path.parent
    selection_path = output / "threshold_selection.json"
    selection = json.loads(selection_path.read_text(encoding="utf-8"))
    checkpoint_hash = sha256(checkpoint_path)
    if selection["subset"] != "validation" or selection["checkpoint_sha256"] != checkpoint_hash:
        raise ValueError("Threshold selection does not match this checkpoint.")
    threshold = float(selection["selected"]["threshold"])
    if not 0 < threshold < 1:
        raise ValueError("Invalid selected threshold.")
    checkpoint = torch.load(checkpoint_path, map_location="cpu", weights_only=True)
    config = checkpoint["config"]
    manifest_path = ROOT / "data/inspection/manifest.json"
    manifest_hash = sha256(manifest_path)
    if manifest_hash != config["manifest_sha256"] or manifest_hash != selection["manifest_sha256"]:
        raise ValueError("Dataset differs from training or threshold selection.")
    split_hashes = {name: sha256(ROOT / "data/splits" / f"{name}.csv")
                    for name in ("train", "validation", "test")}
    for name in ("train", "validation"):
        if split_hashes[name] != config["split_sha256"][name]:
            raise ValueError(f"{name} split differs from training.")
    if split_hashes["validation"] != selection["validation_split_sha256"]:
        raise ValueError("Validation split differs from threshold selection.")
    # Older checkpoints omit the test hash: reconstruct the original grouped split.
    expected = split_records(json.loads(manifest_path.read_text(encoding="utf-8")))
    dataset = FabricDataset("test")
    expected_rows = [dict(row, label=str(int(row["class"] != "good"))) for row in expected["test"]]
    if dataset.rows != expected_rows:
        raise ValueError("Test CSV differs from the original grouped split.")
    for row in dataset.rows:
        if sha256(ROOT / "data/raw" / row["path"]) != row["sha256"]:
            raise ValueError(f"Test image changed: {row['path']}")

    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    model = FabricCNN().to(device)
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()
    loader = DataLoader(dataset, batch_size=64, shuffle=False, num_workers=0)
    scores, labels = [], []
    with torch.inference_mode():
        for images, batch_labels in loader:
            scores.append(model(images.to(device)).sigmoid().cpu())
            labels.append(batch_labels)
    scores, labels = torch.cat(scores), torch.cat(labels)
    if not torch.isfinite(scores).all():
        raise ValueError("Non-finite model scores.")
    result = metrics(scores, labels, threshold)
    report = {
        "subset": "test", "samples": len(dataset), "device": str(device),
        "checkpoint_epoch": checkpoint["epoch"], "checkpoint_sha256": checkpoint_hash,
        "threshold_selection_sha256": sha256(selection_path),
        "manifest_sha256": manifest_hash, "split_sha256": split_hashes,
        "metrics": result,
        "confusion_matrix": [[result["tn"], result["fp"]], [result["fn"], result["tp"]]],
        "matrix_order": "Rows actual, columns predicted; normal then defective",
        "always_normal_baseline": metrics(torch.zeros_like(scores), labels, threshold),
        "note": "Checkpoint and threshold fixed using validation before test evaluation. Do not tune on these test results.",
    }
    with (output / "test_predictions.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["path", "class", "label", "score", "prediction"])
        for row, score, label in zip(dataset.rows, scores.tolist(), labels.tolist()):
            writer.writerow([row["path"], row["class"], label, score, int(score >= threshold)])
    (output / "test_evaluation.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"Reports saved to: {output}")


if __name__ == "__main__":
    main()
