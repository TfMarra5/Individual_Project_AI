# Baseline classifier evaluation

Run: `run_20261125T200445_061427Z`. The checkpoint from epoch 16 was selected by validation F1 at threshold 0.5. A subsequent validation-only search selected threshold 0.61. Both choices were fixed before test evaluation.

Checkpoint SHA-256: `dc4e1b07bbf491161a8c9966dc90490f4217456f3e6b4c4725cbc14fd4a60657`.

## Results

| Metric (defective is positive) | Validation, threshold 0.61 | Test, threshold 0.61 |
| --- | ---: | ---: |
| Precision | 75.09% | 66.78% |
| Recall | 55.80% | 54.57% |
| F1 | 64.03% | 60.06% |
| Accuracy | 93.99% | 93.29% |

Test includes 3,904 patches: 3,543 normal and 361 defective.

| Actual / predicted | Normal | Defective |
| --- | ---: | ---: |
| Normal | 3,445 | 98 |
| Defective | 164 | 197 |

Predicting normal for every test patch gives 90.75% accuracy but zero defective recall and F1. Our classifier detects 197 of 361 defects, misses 164 and generates 98 false alarms. Its high accuracy does not imply reliable defect screening. This is an educational baseline with substantial missed-defect risk, not a production acceptance result.

Validation was used twice for selection and is optimistic relative to an untouched test estimate. No model or threshold changes were made using test outcomes. Further development must not use this test as a tuning set; repeated adaptive comparisons would require a fresh independent final holdout.

## Reproduction and saved reports

```powershell
python evaluate_model.py --checkpoint models/run_20261125T200445_061427Z/best.pt
```

The script requires the matching `threshold_selection.json`, verifies training/validation hashes, reconstructs the original grouped test split and verifies test image hashes before inference. The older checkpoint did not store a test CSV hash, so reconstruction checks it against the deterministic split algorithm and original manifest. The test hash is recorded in the evaluation report.

`test_evaluation.json` and `test_predictions.csv` are stored beside the checkpoint, excluded from Git. Re-running reproduces evaluation and replaces these reports; it does not retrain or search thresholds. Sigmoid scores are not calibrated probabilities. Dataset source-group provenance and license verification remain open as described in `dataset.md`.

## Evaluation figures

Generate the figures from the saved run artifacts:

```powershell
python -m pip install matplotlib
python plot_evaluation.py
```

The script verifies the checkpoint and threshold-report hashes and
checks saved predictions against the fixed threshold and reported
confusion matrix. It performs no training or model inference.

![Training and validation loss](figures/baseline/training_validation_loss.png)

The vertical line marks the checkpoint selected by validation F1,
not necessarily the epoch with the lowest validation loss.

![Test confusion matrix](figures/baseline/test_confusion_matrix.png)

![Test ROC curve](figures/baseline/test_roc_curve.png)

ROC AUC describes score ranking across thresholds. The highlighted point
uses the previously fixed threshold of 0.61. The test ROC must not be used
to choose a new operating threshold.

The computed AUC, operating-point rates and source-file hashes are saved
in [the figure summary](figures/baseline/figures_summary.json).