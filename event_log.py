"""Bounded event log built by observing the existing ProcessSimulation.

The log never advances or modifies the simulation. SortingView calls
``observe()`` once per update cycle, after the controller has ticked, and the
log records only real transitions (state changes, operator conditions and
completed pieces), so the same message is not repeated on every refresh.
"""

from collections import deque
from dataclasses import dataclass

from process_simulation import State

INFO = "INFO"
WARNING = "WARNING"
FAULT = "FAULT"


@dataclass(frozen=True)
class Event:
    serial: int
    sim_time: float
    level: str
    message: str


class EventLog:
    def __init__(self, max_events=300):
        self.events = deque(maxlen=max_events)
        self._serial = 0
        self._prev = None
        self._history_seen = 0

    @property
    def serial(self):
        """Serial number of the newest event (0 when the log is empty)."""
        return self._serial

    def add(self, sim_time, level, message):
        self._serial += 1
        self.events.append(Event(self._serial, sim_time, level, message))

    def since(self, serial):
        """Events newer than ``serial``, oldest first."""
        return [e for e in self.events if e.serial > serial]

    def observe(self, sim):
        t = sim.simulation_time
        piece = sim.piece
        snap = {
            "state": sim.state,
            "running": sim.running,
            "estop": sim.emergency_stop,
            "jam": sim.conveyor_jammed,
            "conflict": sim.pusher_sensor_conflict,
        }

        if self._prev is None:
            self._prev = snap
            self._history_seen = len(sim.history)
            self.add(t, INFO, "Controller ready. Line idle.")
            return

        prev = self._prev

        # Operator conditions and injected faults.
        if prev["estop"] and not snap["estop"]:
            self.add(t, INFO, "Emergency stop released.")
        if snap["jam"] != prev["jam"]:
            if snap["jam"]:
                self.add(t, WARNING, "Conveyor jam injected.")
            else:
                self.add(t, INFO, "Conveyor jam cleared.")
        if snap["conflict"] != prev["conflict"]:
            if snap["conflict"]:
                self.add(t, WARNING, "Pusher sensor conflict injected.")
            else:
                self.add(t, INFO, "Pusher sensor conflict cleared.")

        # Controller state transitions.
        state_changed = snap["state"] != prev["state"]
        if state_changed:
            self._on_state(sim, prev["state"], snap["state"], t)

        # Sequence start, resume and stop.
        if snap["running"] != prev["running"]:
            if snap["running"]:
                if not state_changed and snap["state"] != State.IDLE:
                    self.add(t, INFO, "Sequence resumed.")
            else:
                # SortingView stops the controller after one finished cycle;
                # that is not an operator action worth logging.
                cycle_finished = (
                    snap["state"] == State.IDLE and piece is None
                )
                if snap["state"] != State.FAULT and not cycle_finished:
                    if piece is not None:
                        self.add(
                            t, WARNING,
                            f"Stop: piece {piece.piece_id} paused at "
                            f"position {piece.position:.1f}.",
                        )
                    else:
                        self.add(t, WARNING, "Sequence stopped.")

        # Completed pieces (accepted, rejected, aborted).
        for entry in sim.history[self._history_seen:]:
            et = entry["simulation_time"]
            pid = entry["piece_id"]
            score = entry["score"]
            score_text = "" if score is None else f" Score {score:.6f}."
            outcome = entry["outcome"]
            if outcome == "accepted":
                self.add(et, INFO, f"Piece {pid} ACCEPTED.{score_text}")
            elif outcome == "rejected":
                self.add(et, WARNING, f"Piece {pid} REJECTED.{score_text}")
            else:
                self.add(
                    et, WARNING,
                    f"Piece {pid} removed and recorded as ABORTED.",
                )
        self._history_seen = len(sim.history)

        self._prev = snap

    def _on_state(self, sim, old, new, t):
        piece = sim.piece
        pid = piece.piece_id if piece else None

        if new == State.TO_INSPECTION and piece:
            self.add(t, INFO, f"Piece {pid} loaded. Moving to camera.")
        elif new == State.INSPECTING and piece:
            self.add(t, INFO, f"Piece {pid} at camera. Inference requested.")
        elif new == State.TO_SORTING and piece and piece.score is not None:
            label = "DEFECTIVE" if piece.defective else "NORMAL"
            self.add(
                t, WARNING if piece.defective else INFO,
                f"Piece {pid} {label}. Score {piece.score:.6f}.",
            )
        elif new == State.EXTENDING and piece:
            self.add(t, WARNING, f"Piece {pid} defective. Pusher extending.")
        elif new == State.FAULT:
            self.add(t, FAULT, sim.alarm or "Fault latched.")
        elif new == State.IDLE and old == State.FAULT:
            self.add(t, INFO, "Fault reset. Controller idle.")
