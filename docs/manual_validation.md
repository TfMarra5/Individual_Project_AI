# Manual integration validation

Date: 2026-12-02.

This record documents checks performed through the Tkinter application.
It is not a new classifier evaluation or proof of production readiness.

## Model loading

The Inspection screen displayed:
- CPU inference.
- Checkpoint epoch 16.
- Successful checkpoint SHA-256 verification.
- Decision threshold 0.61.

## Observed results

| Check | Evidence | Result |
| --- | --- | --- |
| Standalone inspection | `hole/000_patch1-1.png` produced score 0.095574 and prediction NORMAL | Image loading, preview and classification displayed |
| Accepted cycles | Two cycles using the same image produced separate piece IDs, matching scores and ACCEPTED outcomes | Acceptance and history recording confirmed |
| Emergency stop | Active piece 3 entered the fault state; emergency_stop and fault_light were TRUE, reject_pusher was FALSE | Emergency fault latching observed |
| Manual removal after emergency | Piece 3 was recorded as ABORTED, without a score; completed count remained 2 | Aborted pieces excluded from completed count |
| Rejected cycle | `oil spot/070_patch2-2.png` produced score 0.976425, prediction DEFECTIVE and outcome REJECTED | Rejection recorded with the expected score |
| Session statistics | The rejection check ran in a separate session with one completed piece, one rejection and no abortions | Rejection rate correctly displayed as 100% |

The accepted-cycle session contained two accepted pieces and one aborted
piece. The separate rejection session contained one rejected piece.
These session totals must not be combined when interpreting screenshots.

The simulation timestamp records accumulated simulation time, not the
duration of an individual cycle.

## Classifier limitation observed

The image selected from `hole` was labelled defective by the dataset but
predicted NORMAL. This is a false negative relative to the dataset label.

The controller followed the model prediction correctly. Correct routing
does not establish correct defect detection.

The rejection example was selected from existing validation predictions
to exercise the rejection path. It is not an unbiased performance sample.
No model weights or decision thresholds were changed during these checks.

## Additional controller checks

Five temporary command-line checks passed:
- Normal-piece acceptance.
- Rejection when the score equals the threshold.
- Stop during pusher extension, retraction and Resume without duplicate counting.
- Emergency after confirmed rejection without also counting an aborted piece.
- Inference timeout.

These checks used synthetic scores and did not load or evaluate the model.
They were executed separately from the repository unittest suite.

## Repository controller tests

On 2026-12-02, the following command completed successfully:

```powershell
python -m unittest test_process_simulation -v
```

All 10 tests passed. These tests verify controller behaviour using
synthetic inputs; they do not measure classifier performance.

## Manual conveyor-jam recovery

On 2026-12-02, the operator confirmed the complete sequence:

- Jam injection during transport stopped piece movement.
- The movement timeout produced a fault and disabled the conveyor motor command.
- After clearing the jam, Remove piece and Reset returned the controller to idle.
- The removed piece was recorded as aborted.
- The line remained stopped until a separate Start command.
- A new cycle then operated successfully.

## Shared controls and emergency recovery

On 2026-12-02, the operator confirmed:

- A cycle started from Main could be stopped from Sorting.
- Stop preserved the active piece position and ID.
- Start / Resume from Main resumed the same cycle successfully.
- The emergency-stop checkbox remained synchronized between Main and Sorting.
- Clearing emergency stop left the controller in fault without restarting.
- Remove piece followed by Reset returned the controller to idle with running disabled.
- A separate Start command began a new cycle.

All manual checks listed in this validation record are complete.
This confirms the observed integration behaviour, not classifier accuracy
or suitability for physical machinery.