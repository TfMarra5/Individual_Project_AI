# Fabric Inspection with AI

Individual Project AI: a Python application for a simulated fabric inspection and sorting line.

## Current status

Initial Tkinter interface with five tabs. The model, dataset pipeline, process simulation and statistics are not implemented yet. No predictions or evaluation results are claimed at this stage.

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
- Prepare independent training, validation and test sets, avoiding source-image leakage.
- Configure, train, save and evaluate a PyTorch classifier.
- Integrate predictions into the inspection and sorting process.
- Implement main, statistics, inspection, sorting and PLC simulation screens.
- Prepare the project presentation.

Real OPC UA communication with an S7-1500 PLC is an optional extension.

Datasets, virtual environments and trained weights are excluded from Git. Dataset acquisition and model reproduction instructions will be added when those stages are implemented.
