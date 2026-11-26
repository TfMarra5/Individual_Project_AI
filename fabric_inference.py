import hashlib
import io
import json
import math
from pathlib import Path

import numpy as np
import torch
from PIL import Image

from fabric_model import FabricCNN


ROOT = Path(__file__).resolve().parent
DEFAULT_RUN = ROOT / "models" / "run_20261125T200445_061427Z"


class FabricInspector:
    def __init__(self, run_dir=DEFAULT_RUN):
        run_dir = Path(run_dir)
        checkpoint_path = run_dir / "best.pt"
        report_path = run_dir / "threshold_selection.json"

        report = json.loads(report_path.read_text(encoding="utf-8"))
        checkpoint_bytes = checkpoint_path.read_bytes()
        digest = hashlib.sha256(checkpoint_bytes).hexdigest()

        if digest != report["checkpoint_sha256"]:
            raise ValueError(
                "Checkpoint SHA-256 does not match the threshold report."
            )

        if report["subset"] != "validation":
            raise ValueError("The threshold must be selected on validation.")

        self.threshold = float(report["selected"]["threshold"])
        if not math.isfinite(self.threshold) or not 0 < self.threshold < 1:
            raise ValueError("Invalid classification threshold.")

        # CPU is sufficient for single-image inference with this small model.
        self.device = torch.device("cpu")
        checkpoint = torch.load(
            io.BytesIO(checkpoint_bytes),
            map_location=self.device,
            weights_only=True,
        )

        if checkpoint["epoch"] != report["checkpoint_epoch"]:
            raise ValueError("Checkpoint epoch does not match the report.")

        self.model = FabricCNN().to(self.device)
        self.model.load_state_dict(checkpoint["model_state_dict"], strict=True)
        self.model.eval()

        self.epoch = checkpoint["epoch"]
        self.checkpoint_sha256 = digest

    def predict(self, image_path):
        with Image.open(image_path) as source:
            if source.size != (64, 64):
                raise ValueError(
                    f"Expected a 64x64 patch, received "
                    f"{source.width}x{source.height}. "
                    "Select a dataset patch."
                )
            image = source.convert("RGB")
            pixels = np.array(image, dtype=np.float32) / 255.0

        tensor = torch.from_numpy(pixels).permute(2, 0, 1).contiguous()
        tensor = tensor.unsqueeze(0).to(self.device)

        with torch.inference_mode():
            logit = self.model(tensor)
            if not torch.isfinite(logit).all().item():
                raise ValueError("The model returned a non-finite logit.")
            score = torch.sigmoid(logit).item()

        return {
            "image": image,
            "score": score,
            "threshold": self.threshold,
            "label": int(score >= self.threshold),
        }