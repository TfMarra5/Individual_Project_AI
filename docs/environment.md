# Development environment

Versions reported by the local project environment on 2026-12-01:

| Component | Version |
| --- | --- |
| Python | 3.12.10 |
| PyTorch | 2.15.0+cu134 |
| NumPy | 2.5.5 |
| Pillow | 13.0.0 |

The application runs on Windows in a Python virtual environment named `.venv`.
The interface uses Tkinter and requires Python with Tcl/Tk support.

Training used an NVIDIA RTX 4070 Laptop GPU. Application inference currently
runs on CPU. The installed PyTorch build includes the CUDA 13.4 build suffix;
this does not identify a separately installed CUDA toolkit or driver version.

These versions describe the current environment. They were not captured at
training time and therefore do not prove the exact training environment.

## Reproduction requirements

Running the application also requires the matching model artifacts:

- `models/run_20261125T200445_061427Z/best.pt`
- `models/run_20261125T200445_061427Z/threshold_selection.json`

A local 64x64 fabric patch is required for inspection. Dataset images and
model weights are excluded from Git.

The installation commands in the README install unpinned dependencies.
An exact environment lock, the original PyTorch installation source and
verification in a fresh environment remain pending. This document is a
version record, not a fully reproducible installation specification.