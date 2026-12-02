"""Reusable conveyor drawing shared by the Main and Sorting views.

The component only observes a ProcessSimulation. It never ticks or changes it.
Positions use the controller's normalised scale (0-100), not metres.
"""

import tkinter as tk

from neon import glow_round_rect, mix, round_rect
from process_simulation import State

STATIONS = ((0, "LOADING"), (30, "CAMERA"), (70, "SORTING"), (100, "ACCEPTED"))
LABEL_FONT = ("Segoe UI", 9, "bold")
SMALL_FONT = ("Consolas", 8, "bold")
PIECE_FONT = ("Consolas", 10, "bold")


def _clamp(value, low, high):
    return max(low, min(high, value))


class ConveyorCanvas(tk.Canvas):
    def __init__(self, parent, colors, **kwargs):
        kwargs.setdefault("highlightthickness", 0)
        kwargs.setdefault("height", 200)
        super().__init__(parent, background=colors["canvas"], **kwargs)
        self.colors = colors
        self.sim = None
        self._phase = 0.0
        self._last_time = None
        self.bind("<Configure>", lambda _event: self.render())

    def set_colors(self, colors):
        self.colors = colors
        self.configure(background=colors["canvas"])
        self.render()

    def render(self, sim=None):
        if sim is not None:
            self.sim = sim
        sim = self.sim
        # A hidden tab does not need to be redrawn; Map/Configure redraws it.
        if sim is None or not self.winfo_ismapped():
            return

        p = self.colors
        width = max(self.winfo_width(), 360)
        height = max(self.winfo_height(), 170)
        self.delete("all")

        # ---- geometry -------------------------------------------------
        margin = max(70, width * 0.07)
        left, right = margin, width - margin
        span = right - left

        def x(position):
            return left + span * position / 100.0

        belt_cy = max(82, height * 0.50)
        belt_h = 26
        belt_top, belt_bot = belt_cy - belt_h / 2, belt_cy + belt_h / 2
        box_top, box_bot = 12, 38
        tag_h = 22
        tag_top = max(belt_bot + 26, height - tag_h - 8)
        piece_half = 11
        travel = max(10, tag_top - 6 - piece_half - belt_cy)

        faulted = sim.state == State.FAULT
        moving = (
            sim.conveyor_motor
            and not sim.conveyor_jammed
            and not sim.pusher_sensor_conflict
        )

        # ---- belt phase (observation only) ------------------------------
        now = sim.simulation_time
        if self._last_time is not None and moving:
            delta = _clamp(now - self._last_time, 0.0, 0.2)
            self._phase = (self._phase + delta * sim.speed * span / 100.0) % 18
        self._last_time = now

        # ---- belt: pill with a dashed centre line -------------------------
        round_rect(
            self, left - 17, belt_top, right + 17, belt_bot, 13,
            fill=p["belt"], outline=p["border"],
        )
        for end in (left - 4, right + 4):
            self.create_oval(
                end - 6, belt_cy - 6, end + 6, belt_cy + 6,
                fill=p["canvas"], outline=p["muted"],
            )
        if moving:
            self.create_line(
                left + 14, belt_cy, right - 14, belt_cy, width=7,
                fill=mix(p["cyan"], p["belt"], 0.78),
            )
        self.create_line(
            left + 14, belt_cy, right - 14, belt_cy,
            fill=p["cyan"] if moving else p["muted"],
            dash=(10, 8), dashoffset=int(self._phase), width=2,
        )

        # ---- position captions (normalised units) -----------------------
        for position, name in STATIONS:
            self.create_text(
                x(position), belt_bot + 14, text=f"{name}  {position}",
                fill=p["muted"], font=SMALL_FONT,
            )

        # ---- camera ----------------------------------------------------
        camx = x(30)
        capturing = sim.state == State.INSPECTING
        if capturing:
            self.create_polygon(
                camx - 6, box_bot, camx + 6, box_bot,
                camx + 24, belt_top, camx - 24, belt_top,
                fill=p["cyan"], stipple="gray25", outline="",
            )
        if capturing:
            glow_round_rect(
                self, camx - 38, box_top, camx + 38, box_bot, 6,
                p["cyan"], p["canvas"], layers=3,
            )
        round_rect(
            self, camx - 38, box_top, camx + 38, box_bot, 6,
            fill=p["panel_alt"],
            outline=p["cyan"] if capturing else p["border"],
        )
        self.create_text(
            camx, (box_top + box_bot) / 2, text="CAMERA",
            fill=p["text"], font=SMALL_FONT,
        )

        # ---- rejector --------------------------------------------------
        sx = x(70)
        if sim.reject_pusher:
            glow_round_rect(
                self, sx - 42, box_top, sx + 42, box_bot, 6,
                p["red"], p["canvas"], layers=3,
            )
        round_rect(
            self, sx - 42, box_top, sx + 42, box_bot, 6,
            fill=p["panel_alt"],
            outline=p["red"] if sim.reject_pusher else p["border"],
        )
        self.create_text(
            sx, (box_top + box_bot) / 2, text="REJECTOR",
            fill=p["text"], font=SMALL_FONT,
        )
        retracted = belt_top - 4
        extended = belt_cy + travel - piece_half
        rod_end = retracted + sim.pusher_position * (extended - retracted)
        self.create_rectangle(
            sx - 5, box_bot, sx + 5, max(rod_end, box_bot + 4),
            fill=p["red"] if sim.reject_pusher else p["muted"],
            outline="",
        )

        # ---- output tags -------------------------------------------------
        round_rect(
            self, sx - 52, tag_top, sx + 52, tag_top + tag_h, 6,
            fill=p["reject_bg"], outline=p["reject_text"],
        )
        self.create_text(
            sx, tag_top + tag_h / 2, text=f"REJECT BIN  x{sim.rejected}",
            fill=p["reject_text"], font=SMALL_FONT,
        )
        ex = x(100)
        round_rect(
            self, ex - 46, tag_top, ex + 46, tag_top + tag_h, 6,
            fill=p["tint_green"], outline=p["green"],
        )
        self.create_text(
            ex, tag_top + tag_h / 2, text=f"PASS OUT  x{sim.accepted}",
            fill=p["green"], font=SMALL_FONT,
        )

        # ---- loading hopper ---------------------------------------------
        lx = x(0)
        self.create_rectangle(
            lx - 30, belt_top - 18, lx - 8, belt_cy - 4,
            fill=p["panel_alt"], outline=p["border"],
        )

        # ---- active piece -------------------------------------------------
        piece = sim.piece
        if piece is not None and not piece.counted:
            if piece.defective is None:
                color = p["muted"]
            elif piece.defective:
                color = p["red"]
            else:
                color = p["green"]
            px = x(piece.position)
            py = belt_cy
            if sim.state == State.EXTENDING:
                py += sim.pusher_position * travel
            glow_round_rect(
                self, px - piece_half, py - piece_half, px + piece_half,
                py + piece_half, 3, color, p["belt"], layers=3,
            )
            round_rect(
                self, px - piece_half, py - piece_half, px + piece_half,
                py + piece_half, 3, fill=color, outline=p["text"],
            )
            self.create_text(
                px, py, text=str(piece.piece_id), fill="#0b1220",
                font=PIECE_FONT,
            )

        if faulted:
            round_rect(
                self, 2, 2, width - 3, height - 3, 10,
                fill="", outline=p["red"], width=2,
            )
