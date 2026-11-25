import hashlib
import io
import json
from collections import Counter
from pathlib import Path

from PIL import Image


def main():
    root = Path(__file__).resolve().parent
    manifest_path = root / "data/inspection/manifest.json"
    if not manifest_path.exists():
        raise SystemExit("Run inspect_dataset.py first.")
    records = json.loads(manifest_path.read_text(encoding="utf-8"))
    if not records:
        raise SystemExit("The manifest is empty.")
    errors = []
    modes = Counter()
    for index, row in enumerate(records, 1):
        try:
            content = (root / "data/raw" / row["path"]).read_bytes()
            if hashlib.sha256(content).hexdigest() != row["sha256"]:
                raise ValueError("File changed since inspection; regenerate manifests.")
            with Image.open(io.BytesIO(content)) as image:
                image.verify()
            with Image.open(io.BytesIO(content)) as image:
                image.load()
                if image.size != (64, 64):
                    raise ValueError(f"Unexpected dimensions: {image.size}")
                modes[image.mode] += 1
                image.convert("RGB").load()
        except (OSError, ValueError, SyntaxError) as error:
            errors.append({"path": row["path"], "error": str(error)})
        if index % 2000 == 0:
            print(f"Checked {index}/{len(records)} images", flush=True)
    report = {
        "checked": len(records), "valid": len(records) - len(errors),
        "errors": errors, "original_modes": dict(modes),
        "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
    }
    output = manifest_path.with_name("image_validation.json")
    output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"Valid: {report['valid']} | Errors: {len(errors)}")
    print(f"Report: {output}")
    if errors:
        raise SystemExit("Resolve the image errors before training.")


if __name__ == "__main__":
    main()
