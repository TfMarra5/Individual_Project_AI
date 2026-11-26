# Fabric Inspection with AI

Individual Project AI: a Python application for a simulated fabric inspection and sorting line.

## Current status

Initial Tkinter interface with five tabs. Dataset preparation, CNN training, validation threshold selection and baseline test evaluation are complete. See [evaluation results and limitations](docs/evaluation.md). Process simulation, model integration and statistics are not implemented yet.

## Run on Windows

Install Python with Tcl/Tk support and the Python launcher, then run from the repository directory:

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe main.py
```

This initial interface uses only the Python standard library.

## Planned work

- Project specification completed: [process, signals and motion elements](docs/project_description.md).
- Dataset downloaded and inventoried: [dataset inspection and pending checks](docs/dataset.md).
- Grouped training, validation and test sets prepared with duplicate checks.
- Configure, train, save and evaluate a PyTorch classifier.
- Integrate predictions into the inspection and sorting process.
- Implement main, statistics, inspection, sorting and PLC simulation screens.
- Prepare the project presentation.

Real OPC UA communication with an S7-1500 PLC is an optional extension.

Datasets, virtual environments and trained weights are excluded from Git. Dataset acquisition and model reproduction instructions will be added when those stages are implemented.

## Train the classifier

After completing the checks in [dataset preparation](docs/dataset.md), run:

```powershell
python train_model.py --epochs 20 --batch-size 64 --patience 5
```

The script uses CUDA when available. `FabricCNN` has three convolution blocks and outputs one binary logit. Training uses Adam (learning rate 0.001) and BCEWithLogitsLoss with the normal/defective ratio from training as the positive-class weight. Inputs are RGB 64x64 tensors scaled to [0, 1]; no augmentation is used in this first baseline.

Each run saves `config.json`, `history.json` and `best.pt` in its own `models/run_*` folder. The checkpoint with highest validation defective-class F1 is retained, using a fixed sigmoid threshold of 0.5. Training stops after five epochs without improvement by default. Precision, recall, F1 and confusion matrices are recorded; matrix rows are actual labels and columns are predicted labels, ordered normal then defective. Seed 42 is used, but identical results across hardware/software are not guaranteed.

The test subset is not loaded during training. Threshold selection and test evaluation use separate scripts. Local model outputs are excluded from Git.

## Select a validation threshold

Run `python tune_threshold.py --checkpoint models/<run_folder>/best.pt` using the desired training run. The script verifies dataset and validation split hashes, loads only validation images, and compares thresholds from 0.01 to 0.99 in steps of 0.01. It selects maximum defective-class F1; ties prefer the threshold nearest 0.5, then the lower threshold.

The run folder receives `threshold_selection.json` (baseline, selected metrics, confusion matrix and checkpoint hash), `thresholds.csv` (all candidates) and `validation_predictions.csv` (per-image scores and selected predictions). Re-running replaces these analysis reports but leaves weights unchanged. The selected threshold is stored separately from the training checkpoint's original 0.5 setting; future evaluation and inference must use the selection report with its matching checkpoint.

Validation metrics are used for selection and are not an unbiased estimate of final performance. Sigmoid scores are not calibrated defect probabilities. Run `python evaluate_model.py --checkpoint models/<run_folder>/best.pt` to evaluate the fixed model and selected threshold on the original test split. See [test results](docs/evaluation.md).
