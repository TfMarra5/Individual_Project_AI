import csv
import hashlib
import json
import random
from collections import Counter, defaultdict
from pathlib import Path


ROOT = Path(__file__).resolve().parent
CLASSES = {"good", "hole", "objects", "oil spot", "thread error"}
SEED = 42


def split_records(records):
    if not records:
        raise ValueError("The inspection manifest is empty.")
    parents = {}
    hashes = {}
    paths = set()

    def find(source):
        parents.setdefault(source, source)
        while parents[source] != source:
            parents[source] = parents[parents[source]]
            source = parents[source]
        return source

    for row in records:
        source = row.get("source_id")
        if not source or row["class"] not in CLASSES or not row.get("sha256"):
            raise ValueError(f"Invalid source, class or hash: {row['path']}")
        if row["path"] in paths:
            raise ValueError(f"Repeated manifest path: {row['path']}")
        paths.add(row["path"])
        find(source)
        digest = row["sha256"]
        if digest in hashes:
            previous = hashes[digest]
            if previous["class"] != row["class"]:
                raise ValueError(f"Identical files have conflicting labels: {row['path']}")
            parents[find(source)] = find(previous["source_id"])
        else:
            hashes[digest] = row

    groups = defaultdict(list)
    for row in records:
        groups[find(row["source_id"])].append(row)
    group_ids = sorted(groups)
    if len(group_ids) < 7:
        raise ValueError("Too few independent groups for a 70/15/15 split.")
    random.Random(SEED).shuffle(group_ids)
    train_end = int(len(group_ids) * 0.70)
    val_end = train_end + int(len(group_ids) * 0.15)
    partitions = {"train": group_ids[:train_end],
                  "validation": group_ids[train_end:val_end],
                  "test": group_ids[val_end:]}
    splits = {name: [row for group in ids for row in groups[group]]
              for name, ids in partitions.items()}
    for name, rows in splits.items():
        if {row["class"] for row in rows} != CLASSES:
            raise ValueError(f"{name} does not contain every class. Review group distribution.")
    for field in ("source_id", "sha256", "path"):
        seen = set()
        for rows in splits.values():
            values = {row[field] for row in rows}
            if seen & values:
                raise ValueError(f"Overlap between subsets: {field}")
            seen.update(values)
    return splits


def main():
    manifest_path = ROOT / "data" / "inspection" / "manifest.json"
    report_path = manifest_path.with_name("report.json")
    if not manifest_path.exists() or not report_path.exists():
        raise SystemExit("Run inspect_dataset.py first.")
    inspection = json.loads(report_path.read_text(encoding="utf-8"))
    if inspection["invalid_png_headers"] or inspection["unrecognised_names"]:
        raise SystemExit("Resolve inspection errors before splitting.")
    records = json.loads(manifest_path.read_text(encoding="utf-8"))
    current_paths = {p.relative_to(ROOT / "data" / "raw").as_posix()
                     for p in (ROOT / "data" / "raw").rglob("*.png")}
    if current_paths != {row["path"] for row in records}:
        raise SystemExit("Dataset paths changed. Run inspect_dataset.py again.")
    splits = split_records(records)
    output = ROOT / "data" / "splits"
    output.mkdir(exist_ok=True)
    summary = {"seed": SEED, "target_group_ratios": [0.70, 0.15, 0.15],
               "manifest_sha256": hashlib.sha256(manifest_path.read_bytes()).hexdigest(),
               "grouping": "Filename source prefix, merging sources with identical files",
               "subsets": {}}
    for name, rows in splits.items():
        with (output / f"{name}.csv").open("w", newline="", encoding="utf-8") as handle:
            writer = csv.DictWriter(handle, fieldnames=["path", "class", "source_id", "sha256", "label"])
            writer.writeheader()
            writer.writerows(dict(row, label=int(row["class"] != "good")) for row in rows)
        summary["subsets"][name] = {
            "images": len(rows), "source_groups": len({r["source_id"] for r in rows}),
            "classes": dict(Counter(r["class"] for r in rows)),
            "normal": sum(r["class"] == "good" for r in rows),
            "defective": sum(r["class"] != "good" for r in rows),
        }
    (output / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
