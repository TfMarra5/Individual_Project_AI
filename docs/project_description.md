# AI Based Fabric Inspection and Sorting

## Task and scope

This project will implement a Python application that simulates an industrial line for inspecting and sorting individual fabric pieces. A trained image classifier will identify normal or defective fabric. A simulated PLC will control transport and sorting, while a Tkinter SCADA interface will display the process, signals and production statistics.

The initial system is entirely simulated. Dataset images represent camera captures; no physical camera, conveyor or PLC is required for the baseline implementation. The AI model is not trained yet. Real OPC UA communication with an S7-1500 PLC is an optional extension.

## Construction

The proposed line consists of a loading station, a motor-driven conveyor, an inspection station with a camera and controlled lighting, a sorting station with a pneumatic reject pusher, and separate accepted and rejected collection bins. Photoelectric sensors detect a piece at the inspection and sorting stations. Limit switches indicate whether the pusher is retracted or extended.

For a manageable first implementation, only one piece is processed at a time. Each piece has a unique ID, one input image and one inspection result. This prevents the result of one piece from being applied to another. The suitability of the selected dataset for representing fabric pieces will be documented during dataset selection.

## Input signals

These are application tag names, not physical PLC addresses.

| Tag | Type | Source | Meaning |
| --- | --- | --- | --- |
| start_command | Boolean pulse | SCADA | Request automatic operation |
| stop_command | Boolean pulse | SCADA | Request a controlled pause |
| reset_command | Boolean pulse | SCADA | Request fault recovery after its cause is cleared |
| emergency_stop | Boolean | Simulator/operator | Simulated emergency-stop condition |
| inspection_sensor | Boolean | Simulated photoelectric sensor | Piece is at the camera position |
| sorting_sensor | Boolean | Simulated photoelectric sensor | Piece is at the sorting position |
| pusher_home | Boolean | Simulated limit switch | Reject pusher is retracted |
| pusher_extended | Boolean | Simulated limit switch | Reject pusher is fully extended |
| exit_sensor | Boolean | Simulated photoelectric sensor | Accepted piece has reached the exit |
| reject_sensor | Boolean | Simulated photoelectric sensor | Rejected piece has entered the reject bin |
| image_path | String | Dataset image source | Image associated with the current piece |

## AI and controller interface

| Tag | Type | Meaning |
| --- | --- | --- |
| piece_id | Integer | Identifier shared by the image request and result |
| inference_ready | Boolean | A valid result is available for the current piece |
| defect_score | Float, 0 to 1 | Model score for the defective class; not assumed to be calibrated probability |
| inspection_result | Enum | Pending, normal, defective or error |
| inference_error | Boolean | Image loading or model inference failed |

The decision threshold will be selected using validation data and saved with the model configuration. Test data will be reserved for final evaluation. An absent, stale or invalid result must never be treated as a normal piece.

## Output signals

| Tag | Type | Destination | Meaning |
| --- | --- | --- | --- |
| conveyor_motor | Boolean | Simulated motor | Enable conveyor motion |
| camera_trigger | Boolean pulse | Image source | Request an image for the current piece |
| reject_pusher | Boolean | Simulated valve/actuator | Extend pusher when enabled; retract when disabled |
| running_light | Boolean | SCADA indicator | Automatic operation is active |
| fault_light | Boolean | SCADA indicator | A fault or emergency stop is latched |
| alarm_message | String | SCADA | Describe the condition requiring attention |

## Motion elements

- Conveyor motor: moves one fabric piece between the stations at a configurable simulated speed.
- Pneumatic pusher: diverts a defective piece into the reject bin and returns to its home position.

The camera and sensors do not move. Conveyor movement is interlocked with the pusher home signal. The conveyor must remain stopped while the pusher extends or retracts.

## Automatic sequence

1. Idle: motor and pusher outputs are off. Start is permitted only with no active fault and the pusher at home.
2. Loading and transport: assign a new piece ID and image, then move the piece towards the inspection station.
3. Inspection: stop at the inspection sensor, trigger image acquisition and run the trained classifier.
4. Decision: store the result against the piece ID. An inference error or timeout enters the fault state.
5. Transport to sorting: run the conveyor until the sorting sensor activates, then stop.
6. Normal piece: keep the pusher retracted and transport the piece to the exit sensor. Increment the accepted count once.
7. Defective piece: with the conveyor stopped, extend the pusher, confirm rejection and retract it. Increment the rejected count once after confirmed rejection. Wait for the home signal before loading another piece.
8. Completion: record the piece ID, image, score, decision and completion time; start the next cycle if automatic operation is still enabled.

## Stop and fault behavior

Stop pauses the sequence and disables motion outputs while preserving the current piece and completed steps. In the simulator, disabling the pusher commands retraction. Restart requires the home signal and resumes without counting or inspecting a completed piece twice.

Emergency stop immediately disables motion commands and latches a fault. Clearing the emergency-stop input alone does not restart the line. Reset requires the cause to be cleared, the pusher at home and the in-progress piece explicitly removed from the simulated line. That piece is recorded as aborted, not accepted or rejected. A separate Start command is required.

Inference timeout, missing image, contradictory pusher limit switches and movement timeout also stop the process and display an alarm. Timeout values will be configurable during implementation.

These behaviors describe an educational simulation. A real machine would require independent hardware safety functions and a machine-specific risk assessment; the Python application is not a safety controller.

## SCADA screens

| Screen | Planned contents |
| --- | --- |
| Main | Line status, Start/Stop/Reset, emergency-stop simulation, counters and alarms |
| Inspection | Current image, piece ID, defect score, threshold and inspection result |
| Sorting | Conveyor position, sorting sensor, pusher state and destination bins |
| Statistics | Accepted, rejected and aborted counts, rejection rate and completed-piece history |
| PLC Simulation | Input/output tag values and controlled fault injection |

Inspection and Sorting are the two required process screens. Rejection rate is rejected / (accepted + rejected), displayed as unavailable when no piece has completed. This production statistic is distinct from model accuracy, precision and recall, which require labelled evaluation data.

## Planned verification

- A normal piece reaches the accepted exit and is counted exactly once.
- A defective piece reaches the reject bin and is counted exactly once.
- The conveyor cannot move while the pusher is away from home.
- Stop and restart preserve the active piece without duplicate counts.
- Emergency-stop release does not restart the line automatically.
- Missing images, inference failures and sensor timeouts produce a fault rather than acceptance.
- A result with the wrong piece ID is not used for sorting.

## Next stage

Select a labelled fabric dataset, verify its license and class structure, inspect representative images and define a split that keeps patches from the same source image in a single subset. No dataset, trained model or performance result has been selected or produced in this stage.
