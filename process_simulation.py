from dataclasses import dataclass
from enum import Enum
import math


class State(str, Enum):
    IDLE = "idle"
    TO_INSPECTION = "to_inspection"
    INSPECTING = "inspecting"
    TO_SORTING = "to_sorting"
    TO_EXIT = "to_exit"
    EXTENDING = "extending"
    RETRACTING = "retracting"
    FAULT = "fault"


@dataclass
class Piece:
    piece_id: int
    image_path: str
    position: float = 0.0
    score: float | None = None
    defective: bool | None = None
    counted: bool = False


class ProcessSimulation:
    CAMERA_POSITION = 30.0
    SORTING_POSITION = 70.0
    EXIT_POSITION = 100.0

    def __init__(
        self,
        speed=20.0,
        pusher_duration=1.0,
        inference_timeout=10.0,
        movement_timeout=15.0,
    ):
        values = (speed, pusher_duration, inference_timeout, movement_timeout)
        if any(not math.isfinite(v) or v <= 0 for v in values):
            raise ValueError("Simulation parameters must be finite and positive.")

        self.speed = speed
        self.pusher_duration = pusher_duration
        self.inference_timeout = inference_timeout
        self.movement_timeout = movement_timeout

        self.state = State.IDLE
        self.running = False
        self.emergency_stop = False
        self.alarm = ""
        self.piece = None
        self.next_id = 1
        self.pusher_position = 0.0
        self.phase_elapsed = 0.0
        self.simulation_time = 0.0
        self.camera_trigger = False
        self.accepted = 0
        self.rejected = 0
        self.aborted = 0
        self.history = []
        self.conveyor_jammed = False
        self.pusher_sensor_conflict = False       

    @property
    def pusher_home(self):
        return self.pusher_sensor_conflict or self.pusher_position <= 0.0

    @property
    def pusher_extended(self):
        return self.pusher_sensor_conflict or self.pusher_position >= 1.0

    @property
    def conveyor_motor(self):
        return (
            self.running
            and not self.emergency_stop
            and self.pusher_home
            and self.state in {
                State.TO_INSPECTION,
                State.TO_SORTING,
                State.TO_EXIT,
            }
        )

    @property
    def reject_pusher(self):
        return (
            self.running
            and not self.emergency_stop
            and self.state == State.EXTENDING
        )

    @property
    def rejection_rate(self):
        completed = self.accepted + self.rejected
        return self.rejected / completed if completed else None

    @property
    def tags(self):
        position = self.piece.position if self.piece else None
        return {
            "emergency_stop": self.emergency_stop,
            "inspection_sensor": position == self.CAMERA_POSITION,
            "sorting_sensor": position == self.SORTING_POSITION,
            "exit_sensor": position == self.EXIT_POSITION,
            "reject_sensor": self.pusher_extended and self.piece is not None,
            "pusher_home": self.pusher_home,
            "pusher_sensor_conflict": self.pusher_sensor_conflict,
            "pusher_extended": self.pusher_extended,
            "conveyor_motor": self.conveyor_motor and not self.pusher_sensor_conflict,
            "camera_trigger": self.camera_trigger,
            "reject_pusher": self.reject_pusher and not self.pusher_sensor_conflict,
            "running_light": self.running,
            "fault_light": self.state == State.FAULT,
            "alarm_message": self.alarm,
            "piece_id": self.piece.piece_id if self.piece else None,
            "inference_ready":
             (
                self.piece is not None and self.piece.defective is not None
            ),
            "conveyor_jammed": self.conveyor_jammed,
        }

    def _transition(self, state):
        self.state = state
        self.phase_elapsed = 0.0

    def set_pusher_sensor_conflict(self, active):
        self.pusher_sensor_conflict = bool(active)
        if self.pusher_sensor_conflict:
            self.fail("Contradictory pusher limit switches.")

    def start(self):
        if self.pusher_sensor_conflict:
            raise ValueError("Clear the pusher sensor conflict first.")
        if self.emergency_stop or self.state == State.FAULT:
            raise ValueError("Clear the fault and reset before starting.")
        if not self.pusher_home:
            raise ValueError("Wait until the pusher returns home.")
        if self.conveyor_jammed:
            raise ValueError("Clear the conveyor jam before starting.")
        self.running = True

    def stop(self):
        self.running = False
        self.camera_trigger = False

    def load_piece(self, image_path):
        if self.pusher_sensor_conflict:
            raise ValueError("Clear the pusher sensor conflict first.")
        if not self.running or self.state != State.IDLE or self.piece:
            raise ValueError("Loading requires a running, empty, idle line.")
        if not self.pusher_home:
            raise ValueError("The pusher must be home.")
        self.piece = Piece(self.next_id, str(image_path))
        self.next_id += 1
        self._transition(State.TO_INSPECTION)
        return self.piece.piece_id

    def submit_result(self, piece_id, score, threshold):
        if self.state == State.FAULT:
            return False

        if (
            self.state != State.INSPECTING
            or self.piece is None
            or self.piece.piece_id != piece_id
        ):
            self.fail("Unexpected or stale inference result.")
            return False

        if (
            not math.isfinite(score)
            or not 0 <= score <= 1
            or not math.isfinite(threshold)
            or not 0 < threshold < 1
        ):
            self.fail("Invalid inference score or threshold.")
            return False

        self.piece.score = float(score)
        self.piece.defective = score >= threshold
        self._transition(State.TO_SORTING)
        return True

    def fail(self, message):
        self.stop()
        self.alarm = str(message)
        self._transition(State.FAULT)

    def set_emergency_stop(self, active):
        self.emergency_stop = bool(active)
        if self.emergency_stop:
            self.fail("Emergency stop activated.")

    def _record(self, outcome):
        self.history.append({
            "piece_id": self.piece.piece_id,
            "image_path": self.piece.image_path,
            "score": self.piece.score,
            "defective": self.piece.defective,
            "outcome": outcome,
            "simulation_time": self.simulation_time,
        })

    def remove_faulted_piece(self):
        if self.pusher_sensor_conflict:
            raise ValueError("Clear the pusher sensor conflict first.")
        if self.state != State.FAULT:
            raise ValueError("Manual removal is only available during a fault.")
        if not self.pusher_home:
            raise ValueError("Wait until the pusher returns home.")
        if self.piece:
            # A confirmed rejection must not also be counted as aborted.
            if not self.piece.counted:
                self.aborted += 1
                self._record("aborted")
            self.piece = None

    def reset(self):
        if self.pusher_sensor_conflict:
            raise ValueError("Clear the pusher sensor conflict first.")
        if self.state != State.FAULT:
            return
        if self.conveyor_jammed:
            raise ValueError("Clear the conveyor jam before reset.")
        if self.emergency_stop or not self.pusher_home or self.piece:
            raise ValueError(
                "Release emergency stop, wait for pusher home, "
                "and remove the active piece before reset."
            )
        self.alarm = ""
        self.running = False
        self._transition(State.IDLE)

    def tick(self, dt):
        if not math.isfinite(dt) or dt <= 0:
            raise ValueError("dt must be finite and positive.")

        self.simulation_time += dt
        self.camera_trigger = False
        
        if self.pusher_sensor_conflict and self.state != State.FAULT:
            self.fail("Contradictory pusher limit switches.")

        # A disabled valve retracts the simulated pusher, including on Stop.
        if not self.reject_pusher:
            self.pusher_position = max(
                0.0, self.pusher_position - dt / self.pusher_duration
            )

        if not self.running or self.state == State.FAULT:
            return
        if self.state == State.IDLE:
            return

        self.phase_elapsed += dt

        if self.state == State.INSPECTING:
            if self.phase_elapsed >= self.inference_timeout:
                self.fail("Inference timeout.")
            return

        if self.phase_elapsed >= self.movement_timeout:
            self.fail("Movement timeout.")
            return

        if self.state == State.EXTENDING:
            self.pusher_position = min(
                1.0, self.pusher_position + dt / self.pusher_duration
            )
            if self.pusher_extended:
                if not self.piece.counted:
                    self.rejected += 1
                    self.piece.counted = True
                    self._record("rejected")
                self._transition(State.RETRACTING)
            return

        if self.state == State.RETRACTING:
            if self.pusher_home:
                self.piece = None
                self._transition(State.IDLE)
            return

        if not self.conveyor_motor or self.conveyor_jammed:
            return

        target = {
            State.TO_INSPECTION: self.CAMERA_POSITION,
            State.TO_SORTING: self.SORTING_POSITION,
            State.TO_EXIT: self.EXIT_POSITION,
        }[self.state]

        self.piece.position = min(
            target, self.piece.position + self.speed * dt
        )
        if self.piece.position < target:
            return

        if self.state == State.TO_INSPECTION:
            self._transition(State.INSPECTING)
            self.camera_trigger = True
        elif self.state == State.TO_SORTING:
            if self.piece.defective is None:
                self.fail("No valid inspection result.")
            elif self.piece.defective:
                self._transition(State.EXTENDING)
            else:
                self._transition(State.TO_EXIT)
        elif self.state == State.TO_EXIT:
            self.accepted += 1
            self.piece.counted = True
            self._record("accepted")
            self.piece = None
            self._transition(State.IDLE)