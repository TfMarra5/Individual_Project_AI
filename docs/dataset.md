# Fabric dataset inspection

Source: [TILDA 400 64x64 patches](https://www.kaggle.com/datasets/angelolmg/tilda-400-64x64-patches), one of the datasets listed in the assignment.

The downloaded files are stored in `data/raw`, retaining the original class folders and filenames. Dataset license and version still need to be recorded from the download page; no redistribution is planned until the terms are verified.

## Local inventory

| Original class | Files | Planned binary label |
| --- | ---: | --- |
| good | 23,170 | Normal |
| hole | 337 | Defective |
| objects | 837 | Defective |
| oil spot | 636 | Defective |
| thread error | 620 | Defective |
| Total | 25,600 | |

There are 2,430 defective samples. Predicting normal for every sample would give approximately 90.51% accuracy, so accuracy alone is insufficient. Evaluation should include defective-class recall, precision, F1 and the confusion matrix.

## Reproduce the inspection

Run from the project directory:

```powershell
.\.venv\Scripts\python.exe inspect_dataset.py
```

The script creates `data/inspection/report.json` and `data/inspection/manifest.json`. It reads PNG dimensions, counts class folders, groups filenames by the prefix before `_patch`, and checks exact file hashes for duplicates. It does not decode the full images; readable headers do not establish that every image is valid.

## Preparation decisions

Keep raw images unchanged. Preserve the original five-class labels in the manifest while deriving binary labels for the first classifier. These images represent small fabric regions rather than whole physical pieces; the initial simulation will treat each region as one inspection unit.

Verify that filename prefixes identify source images before splitting. All patches from the same source must remain in one subset, including patches stored under different class folders. Check duplicate groups across the planned subsets as well. Do not randomly split individual patches.

Use class weighting or balanced sampling only on the training set. Keep validation and test distributions unaltered, apply augmentation only during training, and select the classification threshold using validation data. Baseline training and evaluation have since been completed; see evaluation.md.

## Inspection and split results

The inspection found 25,600 PNG headers with dimensions 64x64, 400 filename source groups and 64 exact duplicate file groups. No unrecognised filenames or invalid PNG headers were found. The subsequent full decoding run validated all 25,600 images with zero errors.

Run `prepare_splits.py` after inspection. It uses seed 42 and targets 70/15/15 percent of independent groups, merging source groups linked by exact duplicates before assignment. Source prefixes are inferred from filenames; original dataset provenance still requires verification. The split checks that paths, source IDs and file hashes do not overlap between subsets and that all five classes are present in each subset.

| Subset | Images | Normal | Defective |
| --- | ---: | ---: | ---: |
| Train | 17,920 | 16,213 | 1,707 |
| Validation | 3,776 | 3,414 | 362 |
| Test | 3,904 | 3,543 | 361 |

CSV manifests and a summary are saved under `data/splits`. Raw images are not moved or copied. Paths in the CSV files are relative to `data/raw`; binary label 0 means normal and 1 means defective. Re-run inspection before splitting whenever raw files change. Keep these splits fixed during model development.

## Full decoding and PyTorch batches

Install Pillow, NumPy and PyTorch in the project virtual environment. Run `validate_images.py` to verify PNG integrity, decode every image, confirm 64x64 dimensions and compare file hashes with the inspection manifest. It writes `data/inspection/image_validation.json` and exits with an error if any image fails. No files are deleted or repaired automatically.

Then run `fabric_dataset.py` to check one batch from each subset. `FabricDataset` reads existing split CSVs, converts images to RGB and scales pixel values to [0, 1]. Each sample has shape (3, 64, 64), with label 0 for normal and 1 for defective. Batches default to 32 images; only training order is shuffled, using seed 42. The dataset loader applies no augmentation or class weighting. The training script applies positive-class weighting in the loss function.

The loader requires a successful validation report and matching manifest hashes for validation and splits. Raw files must remain unchanged after validation. The local batch checks passed for all three subsets with image shape (32, 3, 64, 64) and label shape (32,). These checks confirm loading and tensor shapes; they do not measure model performance. Class weighting is applied by the training script, not by the loader.

```powershell
.\.venv\Scripts\python.exe validate_images.py
.\.venv\Scripts\python.exe fabric_dataset.py
```
