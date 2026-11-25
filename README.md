# Fabric Inspection with AI

Individual Project AI: a Python application for a simulated fabric inspection and sorting line.

## Current status

Initial Tkinter interface with five tabs. Dataset inspection, grouped splits and image decoding checks are complete. A small PyTorch CNN and training script are implemented; full training and evaluation results are pending. Process simulation and statistics are not implemented yet.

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

The test subset is not loaded during training. Threshold tuning and final test evaluation remain separate future steps. Local model outputs are excluded from Git.
