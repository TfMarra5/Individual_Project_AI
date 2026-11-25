import csv
import hashlib
import json
from pathlib import Path

import numpy as np
import torch
from PIL import Image
from torch.utils.data import DataLoader, Dataset


ROOT = Path(__file__).resolve().parent


class FabricDataset(Dataset):
    def __init__(self, subset):
        if subset not in {"train", "validation", "test"}:
            raise ValueError("Subset must be train, validation or test.")
        manifest = ROOT / "data/inspection/manifest.json"
        validation_path = manifest.with_name("image_validation.json")
        if not validation_path.exists():
            raise ValueError("Run validate_images.py before loading the dataset.")
        validation = json.loads(validation_path.read_text(encoding="utf-8"))
        summary = json.loads((ROOT / "data/splits/summary.json").read_text(encoding="utf-8"))
        digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
        if validation["errors"] or validation["manifest_sha256"] != digest:
            raise ValueError("Image validation failed or is outdated.")
        if summary["manifest_sha256"] != digest:
            raise ValueError("Splits are outdated. Run prepare_splits.py again.")
        with (ROOT / "data/splits" / f"{subset}.csv").open(encoding="utf-8", newline="") as handle:
            self.rows = list(csv.DictReader(handle))
        if not self.rows:
            raise ValueError("The subset is empty.")

    def __len__(self):
        return len(self.rows)

    def __getitem__(self, index):
        row = self.rows[index]
        with Image.open(ROOT / "data/raw" / row["path"]) as image:
            if image.size != (64, 64):
                raise ValueError(f"Unexpected image size: {row['path']}")
            pixels = np.array(image.convert("RGB"), dtype=np.float32) / 255.0
        tensor = torch.from_numpy(pixels).permute(2, 0, 1).contiguous()
        return tensor, int(row["label"])


def create_loaders(batch_size=32):
    return {
        subset: DataLoader(
            FabricDataset(subset), batch_size=batch_size,
            shuffle=subset == "train", num_workers=0,
            generator=torch.Generator().manual_seed(42),
        )
        for subset in ("train", "validation", "test")
    }


def main():
    loaders = create_loaders()
    for name, loader in loaders.items():
        images, labels = next(iter(loader))
        assert images.shape[1:] == (3, 64, 64)
        assert images.dtype == torch.float32
        assert torch.isfinite(images).all() and images.min() >= 0 and images.max() <= 1
        assert set(labels.tolist()) <= {0, 1}
        print(f"{name}: {len(loader.dataset)} images | batch {tuple(images.shape)} | labels {tuple(labels.shape)}")
    print("Batch checks passed. No model training or test evaluation performed.")


if __name__ == "__main__":
    main()
