import argparse
import hashlib
import json
import random
from datetime import datetime, timezone

import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader

from fabric_dataset import ROOT, FabricDataset
from fabric_model import FabricCNN


def run_epoch(model, loader, criterion, device, optimizer=None):
    training = optimizer is not None
    model.train(training)
    total_loss = 0.0
    tn = fp = fn = tp = 0
    with torch.set_grad_enabled(training):
        for images, labels in loader:
            images = images.to(device)
            labels = labels.to(device, dtype=torch.float32)
            if training:
                optimizer.zero_grad(set_to_none=True)
            logits = model(images)
            loss = criterion(logits, labels)
            if training:
                loss.backward()
                optimizer.step()
            total_loss += loss.item() * len(labels)
            predicted = logits.detach() >= 0  # Sigmoid threshold 0.5.
            actual = labels.bool()
            tn += ((~predicted) & (~actual)).sum().item()
            fp += (predicted & (~actual)).sum().item()
            fn += ((~predicted) & actual).sum().item()
            tp += (predicted & actual).sum().item()
    return {
        "loss": total_loss / len(loader.dataset),
        "accuracy": (tp + tn) / (tp + tn + fp + fn),
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "confusion_matrix": [[tn, fp], [fn, tp]],
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--patience", type=int, default=5)
    args = parser.parse_args()
    if min(args.epochs, args.batch_size, args.patience) < 1:
        parser.error("Epochs, batch size and patience must be positive.")

    random.seed(42)
    np.random.seed(42)
    torch.manual_seed(42)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(42)
    torch.backends.cudnn.benchmark = False
    torch.backends.cudnn.deterministic = True
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Device: {device}", flush=True)

    datasets = {name: FabricDataset(name) for name in ("train", "validation")}
    loaders = {
        name: DataLoader(dataset, batch_size=args.batch_size,
                         shuffle=name == "train", num_workers=0,
                         generator=torch.Generator().manual_seed(42))
        for name, dataset in datasets.items()
    }
    positives = sum(int(row["label"]) for row in datasets["train"].rows)
    negatives = len(datasets["train"]) - positives
    if not positives or not negatives:
        raise ValueError("Training requires both binary classes.")
    pos_weight = negatives / positives
    criterion = nn.BCEWithLogitsLoss(pos_weight=torch.tensor(pos_weight, device=device))
    model = FabricCNN().to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=0.001)
    output = ROOT / "models" / datetime.now(timezone.utc).strftime("run_%Y%m%dT%H%M%S_%fZ")
    output.mkdir(parents=True, exist_ok=False)
    config = {
        **vars(args), "seed": 42, "learning_rate": 0.001,
        "pos_weight": pos_weight, "threshold": 0.5,
        "labels": {"normal": 0, "defective": 1},
        "preprocessing": "RGB, 64x64, float32 divided by 255",
        "architecture": "FabricCNN", "device": str(device),
        "torch_version": str(torch.__version__),
        "manifest_sha256": hashlib.sha256(
            (ROOT / "data/inspection/manifest.json").read_bytes()).hexdigest(),
        "split_sha256": {name: hashlib.sha256(
            (ROOT / "data/splits" / f"{name}.csv").read_bytes()).hexdigest()
            for name in datasets},
        "selection": "Highest validation F1 at fixed threshold 0.5; earliest epoch on ties",
    }
    (output / "config.json").write_text(json.dumps(config, indent=2), encoding="utf-8")
    print(f"Training positive weight: {pos_weight:.4f}\nOutput: {output}", flush=True)
    history = []
    best_f1 = -1.0
    stale_epochs = 0
    for epoch in range(1, args.epochs + 1):
        train = run_epoch(model, loaders["train"], criterion, device, optimizer)
        validation = run_epoch(model, loaders["validation"], criterion, device)
        history.append({"epoch": epoch, "train": train, "validation": validation})
        (output / "history.json").write_text(json.dumps(history, indent=2), encoding="utf-8")
        print(f"Epoch {epoch}/{args.epochs} | train loss {train['loss']:.4f} | "
              f"val loss {validation['loss']:.4f} | precision {validation['precision']:.4f} | "
              f"recall {validation['recall']:.4f} | F1 {validation['f1']:.4f}", flush=True)
        if validation["f1"] > best_f1:
            best_f1 = validation["f1"]
            stale_epochs = 0
            torch.save({"model_state_dict": model.state_dict(), "epoch": epoch,
                        "validation": validation, "config": config}, output / "best.pt")
        else:
            stale_epochs += 1
            if stale_epochs >= args.patience:
                print("Early stopping: validation F1 stopped improving.")
                break
    print(f"Best validation F1: {best_f1:.4f}\nCheckpoint: {output / 'best.pt'}")
    print("Test subset was not loaded or evaluated.")


if __name__ == "__main__":
    main()
