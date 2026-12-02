# Fabric Inspection with AI

A Python application that classifies fabric patches and simulates their transport and sorting on an industrial inspection line. Developed for the RTU Individual Project AI.

## Current status

Dataset preparation, CNN training, validation threshold selection and baseline test evaluation are complete. The trained model is integrated with a Tkinter interface and a single-piece conveyor simulation.

Implemented features:

- Image inspection with preview, sigmoid score, threshold and classification.
- Animated transport, inspection and sorting.
- Start, Stop, emergency stop and fault recovery.
- Conveyor jam injection and movement timeout.
- Session counters and per-piece production history.
- Live PLC simulation signals displayed alphabetically.
- Ten automated controller tests.

The application is an educational simulation. No physical camera, conveyor or PLC is connected. Real OPC UA communication with an S7-1500 is an optional extension.

## Requirements and local setup

The development environment uses Python 3.12 with Tcl/Tk support, PyTorch, NumPy and Pillow. Training used an NVIDIA RTX 4070 Laptop GPU; application inference currently runs on CPU.

For a new environment:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch numpy pillow
```

This installs the dependencies without pinning versions. It does not reproduce the exact training environment or guarantee a CUDA-enabled PyTorch installation.

See [recorded development environment](docs/environment.md) for the locally installed versions and reproduction limitations.

Datasets, virtual environments and trained weights are excluded from Git. Cloning the repository alone does not provide the trained model.

The application currently expects these local artifacts:

```text
models/run_20261125T200445_061427Z/best.pt
models/run_20261125T200445_061427Z/threshold_selection.json
```

The default run path is defined in `fabric_inference.py`. To use another run, update `DEFAULT_RUN` and provide its matching checkpoint and threshold report.

Inference verifies the checkpoint SHA-256 and epoch against the report before loading the model.

## Run on Windows

From the repository directory:

```powershell
.\.venv\Scripts\python.exe main.py
```

For an existing activated environment:

```powershell
python main.py
```

The interface requires 64x64 image patches. It converts them to RGB and float32, divides pixel values by 255, and preserves the preprocessing used during training. Other image sizes are rejected; preview enlargement does not change model input.

## Interface

| Tab | Function |
| --- | --- |
| Main | Shared production controls, status, counters and alarms |
| Inspection | Standalone image preview and classification |
| Sorting | Animated conveyor, camera position and reject pusher |
| Statistics | Session counts, rejection rate and piece history |
| PLC Simulation | Live controller signals, conveyor jam and contradictory pusher sensor injection |

Standalone inspection does not add a piece to the conveyor or production statistics.

## Run a sorting cycle

1. Select a 64x64 patch using Main or Sorting.
2. Press Start / Resume.
3. The piece moves to the camera position and stops for inference.
4. The controller associates the result with the piece ID.
5. A predicted normal piece continues to the accepted exit.
6. A predicted defective piece is diverted by the reject pusher.
7. The outcome is recorded and the cycle stops.

The current interface processes one selected piece per Start cycle. Starting again with an empty line processes the selected image as a new piece with a new ID.

The conveyor cannot move while the pusher is away from home. Inference for sorting runs in a worker thread; late results after a fault or piece removal are discarded.

## Stop and fault recovery

Stop pauses the sequence while retaining the current piece. The simulated pusher retracts when its output is disabled. Resume requires the pusher to be home.

Emergency stop disables motion commands and latches a fault. Releasing it alone does not restart the line.

Recovery sequence:

1. Clear the fault cause, including emergency stop, conveyor jam or pusher sensor conflict.
2. Wait for the pusher to return home.
3. If a piece is present, remove it using Remove piece.
4. Press Reset.
5. Press Start separately when ready.

An unfinished removed piece is recorded as aborted. A piece whose rejection was already confirmed is not also counted as aborted.

To simulate a jam, activate Inject fault: conveyor jam during transport. The motor command remains active but the piece stops moving. The controller enters a fault when the movement timeout expires.

To simulate contradictory limit switches, activate Inject fault: contradictory pusher sensors. Both pusher signals become TRUE, motion commands are disabled and a fault is latched, even with no active piece.

Start, piece removal and Reset are blocked while the conflict is active. Clearing the checkbox restores the simulated sensor readings but does not clear the latched fault. Complete the recovery sequence above.

Default timeouts are 10 simulated seconds for inference and 15 simulated seconds per movement phase. They are constructor parameters in `ProcessSimulation`, not interface settings.

## Production statistics

The application records piece ID, image name, model score, prediction, outcome and simulation timestamp.

Rejection rate is:

```text
rejected / (accepted + rejected)
```

It is unavailable before the first completed piece. Aborted pieces are excluded.

This is a production statistic, not model accuracy. Accepted and rejected outcomes follow model predictions and do not establish the true condition of the fabric.

History and counters are stored only in memory and cleared when the application closes. Timestamps use the accumulated simulation clock, not individual cycle duration or wall-clock time.

## Controller tests

Run:

```powershell
python -m unittest test_process_simulation -v
```

The ten tests cover:

- Normal-piece counting.
- Rejection and pause during pusher retraction.
- Position and piece preservation during Stop.
- Emergency-stop recovery.
- Incorrect inference piece IDs.
- Inference timeout.
- Conveyor jam timeout and recovery.
- Start blocking while jammed.
- Pusher sensor conflict blocking motion and recovery commands.
- Sensor conflict during extension without false rejection counts.

These tests use synthetic scores to verify control logic. They do not train or evaluate the classifier.

## Dataset and model

The local TILDA 400 patch dataset contains 25,600 images of size 64x64. Labels are binary: normal = 0 and any defect = 1.

| Split | Images | Defective |
| --- | ---: | ---: |
| Training | 17,920 | 1,707 |
| Validation | 3,776 | 362 |
| Test | 3,904 | 361 |

Splits use source groups inferred from filenames, with groups containing exact duplicates joined before splitting. Seed 42 is used. Source-group provenance and the dataset license/version still require confirmation.

See [dataset preparation](docs/dataset.md).

`FabricCNN` has three convolution blocks and outputs one binary logit. Training uses Adam with learning rate 0.001 and BCEWithLogitsLoss with a positive-class weight calculated only from training labels. This baseline does not use augmentation.

## Training and evaluation workflow

These commands are for reproducing the modelling workflow, not for launching the application. Dataset preparation must be completed first.

```powershell
python train_model.py --epochs 20 --batch-size 64 --patience 5
```

Each run saves `config.json`, `history.json` and `best.pt` in a separate `models/run_*` directory.

The best checkpoint is selected by validation defective-class F1 at threshold 0.5. Early stopping defaults to five epochs without improvement. The test subset is not loaded during training.

Select the decision threshold using validation only:

```text
python tune_threshold.py --checkpoint models/<run_folder>/best.pt
```

Replace `<run_folder>` with the actual run directory.

The script compares thresholds from 0.01 to 0.99. It maximizes validation F1; ties prefer the threshold nearest 0.5, then the lower threshold.

It writes:

- `threshold_selection.json`
- `thresholds.csv`
- `validation_predictions.csv`

The selected threshold is stored separately from the checkpoint's original threshold. Inference and evaluation must use the matching selection report.

Evaluate a fixed model and threshold with:

```text
python evaluate_model.py --checkpoint models/<run_folder>/best.pt
```

Do not tune the model or threshold using test results.

## Baseline test results

The integrated run uses checkpoint epoch 16 and validation-selected threshold **0.61**.

| Metric | Test result |
| --- | ---: |
| Precision | 66.78% |
| Recall | 54.57% |
| F1 | 60.06% |
| Accuracy | 93.29% |
| True negatives | 3,445 |
| False positives | 98 |
| False negatives | 164 |
| True positives | 197 |

An always-normal classifier achieves 90.75% accuracy but zero defective-class recall and F1. The baseline misses many defects and is not validated for production. Sigmoid scores are not calibrated probabilities.

See [evaluation results and limitations](docs/evaluation.md).

## Evaluation figures

The figures below summarize the saved baseline results.
The model uses checkpoint epoch 16 and the validation-selected
classification threshold of 0.61.

### Training and validation loss

![Training and validation loss](docs/figures/baseline/training_validation_loss.png)

The dashed line identifies the checkpoint selected by validation F1.
It does not necessarily indicate the lowest validation loss.

### Test confusion matrix

![Test confusion matrix](docs/figures/baseline/test_confusion_matrix.png)

The model detected 197 of 361 defective patches and missed 164.
There were 98 false alarms among 3,543 normal patches.

### Test ROC curve

![Test ROC curve](docs/figures/baseline/test_roc_curve.png)

ROC AUC summarizes how well the scores rank defective patches above
normal patches. The highlighted point uses the fixed threshold of 0.61.
The test curve is not used to select a new threshold.

See the [figure summary](docs/figures/baseline/figures_summary.json)
for AUC, operating-point rates and source hashes, and the
[evaluation report](docs/evaluation.md) for methodology and limitations.

### Generate the figures

With the project virtual environment activated:

```powershell
python -m pip install matplotlib
python plot_evaluation.py
```

The script uses saved training history and test predictions.
It does not retrain the model or run inference.

## Remaining work and limitations

- Confirm dataset provenance, version and license.
- Independent sensor-failure injection remains a possible extension.
- Complete final documentation, references and presentation.
- Check the implementation against the original assignment requirements.

The controller currently derives sensor states from simulated positions. The PLC table is periodically refreshed and is not an event recorder; short pulses may not be visible.

The Python application is not a safety controller.

## Project documentation

- [Process specification](docs/project_description.md)
- [Dataset preparation](docs/dataset.md)
- [Evaluation](docs/evaluation.md)
- [Manual integration validation](docs/manual_validation.md)
- [References](docs/references.md)
