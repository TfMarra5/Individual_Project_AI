import hashlib
import json
import re
import struct
from collections import Counter, defaultdict
from pathlib import Path


def main():
    root = Path(__file__).resolve().parent / "data" / "raw"
    if not root.is_dir():
        raise SystemExit(f"Dataset directory not found: {root}")
    classes = Counter()
    dimensions = Counter()
    sources = defaultdict(set)
    hashes = defaultdict(list)
    unknown_names = []
    invalid_headers = []
    manifest = []
    for path in sorted(root.rglob("*.png")):
        relative = path.relative_to(root)
        label = relative.parts[0]
        content = path.read_bytes()
        if len(content) < 33 or content[:8] != b"\x89PNG\r\n\x1a\n" or content[12:16] != b"IHDR":
            invalid_headers.append(relative.as_posix())
            continue
        width, height = struct.unpack(">II", content[16:24])
        match = re.fullmatch(r"(.+)_patch\d+-\d+", path.stem)
        source = match.group(1) if match else None
        if source is None:
            unknown_names.append(relative.as_posix())
        else:
            sources[source].add(label)
        digest = hashlib.sha256(content).hexdigest()
        classes[label] += 1
        dimensions[f"{width}x{height}"] += 1
        hashes[digest].append(relative.as_posix())
        manifest.append({"path": relative.as_posix(), "class": label,
                         "source_id": source, "sha256": digest})
    if not manifest:
        raise SystemExit("No PNG images with readable headers found.")
    report = {
        "total": sum(classes.values()),
        "classes": dict(classes),
        "dimensions": dict(dimensions),
        "source_groups_from_filenames": len(sources),
        "sources_with_multiple_classes": sum(len(labels) > 1 for labels in sources.values()),
        "duplicate_file_groups": [paths for paths in hashes.values() if len(paths) > 1],
        "unrecognised_names": unknown_names,
        "invalid_png_headers": invalid_headers,
        "validation_scope": "PNG headers and exact file hashes only; full image decoding not performed.",
    }
    output = root.parent / "inspection"
    output.mkdir(exist_ok=True)
    (output / "report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "duplicate_file_groups"}, indent=2))
    print(f"Exact duplicate groups: {len(report['duplicate_file_groups'])}")
    print(f"Reports saved to {output}")


if __name__ == "__main__":
    main()
