# AI Based Fabric Inspection and Sorting

## Task and scope

This project implements a Python application that simulates inspection and sorting of individual fabric pieces. A trained convolutional neural network predicts whether a fabric patch is normal or defective. A Python controller manages transport and sorting, while a Tkinter SCADA-style interface displays the process, signals and production statistics.

The system is entirely simulated. Dataset images represent camera captures; no physical camera, conveyor or PLC is connected. Real OPC UA communication with an S7-1500 PLC remains an optional extension.

The current interface processes one selected image per cycle. It requires a separate Start command for each new piece.

## Construction and simulation assumptions

The conceptual line consists of a loading station, a motor-driven conveyor, an inspection station with a camera and lighting, a pneumatic reject pusher, and accepted and rejected collection areas.

Only one piece is processed at a time. Each piece receives a unique session ID, an image path and an inspection result. The inference request and response use the same ID.

A 64x64 dataset patch represents one piece for demonstration purposes. It does not represent inspection of an entire fabric roll or establish the suitability of the model for a physical production line.

The conveyor uses a normalized position scale:

| Location | Position |
| --- | ---: |
| Loading | 0 |
| Inspection | 30 |
| Sorting | 70 |
| Accepted exit | 100 |

The default conveyor speed is 20 position units per simulated second. The pusher moves between 0, fully retracted, and 1, fully extended, with a default travel duration of one simulated second.

Sensor values are derived from simulated positions. They are not independent physical inputs. Rejection confirmation is represented by full pusher extension while a piece is present.

## Operator commands

Commands are implemented as Python method calls from interface buttons, rather than stored Boolean pulse tags.

| Control | Behaviour |
| --- | --- |
| Select image | Select the image for a new cycle while the line is empty and idle |
| Start / Resume | Start a new piece or resume the paused sequence |
| Stop | Pause the sequence and disable motion commands |
| Remove piece | Remove the active piece during fault recovery |
| Reset | Clear a latched fault after recovery conditions are satisfied |
| Emergency stop | Disable motion commands and latch a fault |
| Inject fault: conveyor jam | Prevent conveyor movement while preserving the motor command until timeout |
| Inject fault: contradictory pusher sensors | Force both pusher limit signals TRUE and immediately latch a fault |

Main and Sorting share the same controller and operator state.

## Input and derived signals

These are application names, not physical PLC addresses.

| Signal | Type | Meaning |
| --- | --- | --- |
| emergency_stop | Boolean | Operator-controlled emergency condition |
| conveyor_jammed | Boolean | Injected conveyor obstruction |
| inspection_sensor | Boolean | Piece position equals the inspection position |
| sorting_sensor | Boolean | Piece position equals the sorting position |
| pusher_home | Boolean | Pusher is fully retracted, or forced TRUE during sensor conflict injection |
| pusher_extended | Boolean | Pusher is fully extended, or forced TRUE during sensor conflict injection |
| pusher_sensor_conflict | Boolean | Injected contradiction between pusher limit switches |
| exit_sensor | Boolean | Active piece position equals the accepted exit |
| reject_sensor | Boolean | Pusher is fully extended while a piece is present |
| image_path | String or unavailable | Image associated with the active piece |

The accepted piece is recorded and removed within the controller update that reaches the exit. Consequently, the periodically refreshed PLC table may not display the exit sensor as active. The table is a live state display, not an event recorder.

## AI and controller interface

| Value | Meaning |
| --- | --- |
| piece_id | Identifier associated with the current piece and inference request |
| inference_ready | A classification result is stored for the active piece |
| defect_score | Sigmoid model score between 0 and 1 |
| inspection_result | Displayed as PENDING, NORMAL, DEFECTIVE or NO ACTIVE PIECE |

Inference errors enter the controller fault state and are described by `alarm_message`. A separate `inference_error` Boolean tag is not currently implemented.

The model accepts RGB 64x64 images converted to float32 and divided by 255. Images of other sizes are rejected.

The integrated checkpoint is from epoch 16. The threshold is 0.61, selected using validation data and stored in `threshold_selection.json`. The original checkpoint configuration retains 0.5; application inference uses the separate selection report.

Before loading weights, the application checks the checkpoint SHA-256 and epoch against the report. Classification uses:

- Score below threshold: normal.
- Score greater than or equal to threshold: defective.

Sorting inference runs in a worker thread. The interface submits results to the controller only for the corresponding active inspection request. Late results after a fault or piece removal are discarded. An unexpected result submitted directly to the controller produces a fault.

Sigmoid scores are not calibrated defect probabilities.

## Output signals

| Signal | Type | Meaning |
| --- | --- | --- |
| conveyor_motor | Boolean | Conveyor motion command |
| camera_trigger | Boolean pulse | Request inference for the active piece |
| reject_pusher | Boolean | Extend the pusher; disabling the output causes simulated retraction |
| running_light | Boolean | Sequence is enabled |
| fault_light | Boolean | Controller is in the fault state |
| alarm_message | String | Description of the latched fault |

A motor command does not guarantee movement: during an injected conveyor jam, the command can remain TRUE while the piece remains stationary.

## Motion interlocks

The conveyor can move only when the sequence is running, emergency stop is inactive, the pusher is home and the controller is in a transport state.

The conveyor remains stopped during pusher extension and retraction.

Start is blocked during a latched fault, emergency stop, conveyor jam, pusher sensor conflict or while the pusher is away from home. A pusher sensor conflict disables both conveyor and pusher commands regardless of the reported home signal.

Speed, pusher duration and timeout values are configurable through the controller constructor. They are not currently exposed as interface settings.

## Cycle sequence

1. The operator selects an image and presses Start.
2. The controller assigns a new piece ID and transports the piece to the inspection position.
3. At the camera, transport stops and inference is requested.
4. The score and classification are stored against the piece ID. Failure or timeout enters the fault state.
5. The piece moves to the sorting position.
6. A predicted normal piece continues to the accepted exit. The accepted counter and history are updated once.
7. A predicted defective piece is pushed towards the reject area with the conveyor stopped. Full extension confirms rejection, increments the rejected count and records the outcome once.
8. The pusher retracts. After it reaches home, the rejected piece is cleared from the controller.
9. The interface stops the sequence after returning to idle. Another Start command begins a new cycle.

The recorded timestamp is the accumulated simulation time at acceptance, rejection confirmation or abortion. It is not the individual cycle duration.

## Stop and fault behaviour

Stop pauses sequence progression and transport while preserving the current piece and completed decisions. Disabling the pusher output causes simulated retraction. Resume requires the pusher to be home.

An inference already running may finish during a pause. Its valid result may be stored, but transport remains disabled until Resume.

Emergency stop disables motion commands and latches a fault. Clearing the emergency input alone does not restart the process.

Fault recovery requires:

1. Clearing the fault cause.
2. Waiting for the pusher to return home.
3. Explicitly removing the active piece, if one is present.
4. Pressing Reset.
5. Pressing Start separately to resume operation.

An unfinished removed piece is recorded as aborted. If rejection was already confirmed and counted before the fault, removal does not also count that piece as aborted.

Implemented fault paths include inference failure, invalid results, incorrect piece IDs, inference timeout and movement timeout. Missing or invalid image files produce an inference fault during a sorting cycle.

The default inference timeout is 10 simulated seconds. The movement timeout is 15 simulated seconds per movement phase. Phase timers pause when the sequence is stopped.

Conveyor jam injection prevents position updates. If the current transport phase exceeds its timeout, the controller disables the motor command and latches `Movement timeout.` Reset remains blocked until the jam is cleared.

Contradictory pusher limit switches can be injected from PLC Simulation. Both limit signals become TRUE and the controller immediately latches a fault, including when the line is empty. Start, loading, manual piece removal and Reset are blocked while the conflict is active.

Clearing the injection restores position-derived sensor readings but leaves the fault latched. Recovery requires the pusher to be home, removal of any active piece and Reset. A separate Start command is required. A conflict before rejection confirmation must not increment the rejected counter.

Independent sensor-failure injection is not implemented.

These behaviours describe an educational simulation. A real machine requires independent hardware safety functions and a machine-specific risk assessment. The Python application is not a safety controller.

## SCADA screens

| Screen | Implemented contents |
| --- | --- |
| Main | Shared controls, emergency stop, line status, counters, result and alarm |
| Inspection | Standalone image preview, score, threshold and classification |
| Sorting | Conveyor animation, piece ID, pusher, controls, result and counters |
| Statistics | Accepted, rejected and aborted counts, rejection rate and history |
| PLC Simulation | Alphabetically ordered live signals, conveyor jam and contradictory pusher sensor injection |

Inspection and Sorting provide the two process views. The Inspection tab currently operates independently: it does not automatically display the active conveyor piece or add entries to production history.

Production rejection rate is rejected / (accepted + rejected), displayed as unavailable before the first completed piece. Aborted pieces are excluded.

This statistic is distinct from model accuracy, precision and recall, which require labelled evaluation data. Accepted and rejected outcomes reflect model predictions rather than verified fabric condition.

All production counters and history are session-only and are cleared when the application closes.

## Dataset and baseline evaluation

The local TILDA 400 dataset contains 25,600 patches. The binary labels are normal = 0 and defective = 1.

The split contains 17,920 training images, 3,776 validation images and 3,904 test images. Source groups are inferred from filenames, with exact-duplicate groups joined before splitting.

Dataset provenance, version, license and the interpretation of source groups still require confirmation.

The fixed checkpoint and validation-selected threshold were evaluated on the test subset:

| Metric | Result |
| --- | ---: |
| Precision | 66.78% |
| Recall | 54.57% |
| F1 | 60.06% |
| Accuracy | 93.29% |
| Missed defective patches | 164 of 361 |

The model is an academic baseline and misses a substantial proportion of defects. It is not validated for production. Test results must not be used to adjust the existing model or threshold.

See [dataset documentation](dataset.md) and [evaluation report](evaluation.md).

## Verification

Ten automated controller tests have passed:

- Normal-piece counting exactly once.
- Rejection counting and pause during retraction.
- Preservation of piece ID and position during Stop.
- Emergency recovery requiring removal, Reset and a separate Start.
- Rejection of an incorrect inference piece ID.
- Inference timeout.
- Conveyor jam timeout and recovery.
- Pusher sensor conflict blocking motion and recovery commands.
- Conflict during pusher extension without false rejection counts.

The tests use synthetic scores and do not evaluate the classifier. Conveyor/pusher interlocking is also checked while advancing the simulated sequence in the cycle tests.

Manual checks have demonstrated image classification, invalid-size rejection, accepted and rejected cycles, emergency fault latching, aborted-piece history and live PLC signal display. Conveyor stopping during jam injection has been observed; the complete manual jam timeout and recovery sequence should be included in the final demonstration checklist.

A manual check with no active piece demonstrated contradictory pusher signals, immediate fault latching, persistence of the fault after clearing the injection, and return to idle after Reset.

The [manual integration validation record](manual_validation.md) documents
the checks performed on 2026-12-02, including observed scores, separate
session totals, a dataset-labelled defect accepted by the classifier,
and checks still requiring confirmation.

## Remaining work

- Consider independent sensor-failure injection as a further extension.
- Complete final integration checks, including controls shared between Main and Sorting.
- Confirm dataset provenance and licensing.
- Document the exact environment and artifact reproduction procedure.
- Add references for materials actually used, including relevant bootcamp resources and technical documentation.
- Prepare the presentation and verify coverage against the original assignment requirements.