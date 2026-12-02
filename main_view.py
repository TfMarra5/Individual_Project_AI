"""Integrated SCADA-style production panel (the Main tab).

The panel only *observes* the ProcessSimulation owned by SortingView. It does
not tick the controller, run inference or keep a second simulation. Commands
call exactly the same methods as the Sorting tab.
"""

from collections import OrderedDict
from pathlib import Path
import tkinter as tk
from tkinter import ttk

from PIL import Image, ImageTk

from conveyor_canvas import ConveyorCanvas
from neon import NeonButton, RoundedFrame, mix
from event_log import FAULT, INFO, WARNING

REFRESH_MS = 50          # same cadence as the Sorting update loop
HIDDEN_REFRESH_MS = 250  # polling interval while the tab is not visible
MIN_WIDTH = 1000         # content floor; below it the panel scrolls
MIN_HEIGHT = 760
MAX_TABLE_ROWS = 200
MAX_EVENT_ENTRIES = 200
IMAGE_CACHE_SIZE = 8

SIGNALS = [
    ("running_light", "SEQUENCE RUNNING", "normal"),
    ("conveyor_motor", "CONVEYOR MOTOR", "normal"),
    ("reject_pusher", "PUSHER EXTENSION", "normal"),
    ("pusher_home", "PUSHER HOME", "normal"),
    ("pusher_extended", "PUSHER EXTENDED", "normal"),
    ("inspection_sensor", "INSPECTION SENSOR", "normal"),
    ("sorting_sensor", "SORTING SENSOR", "normal"),
    ("emergency_stop", "EMERGENCY STOP", "danger"),
    ("fault_light", "FAULT LIGHT", "danger"),
]


class ScrollableFrame(ttk.Frame):
    """Fills the available space; scrolls only when the content cannot fit."""

    BAR = 16

    def __init__(self, parent, min_width, min_height):
        super().__init__(parent, style="Dashboard.TFrame")
        self.min_width = min_width
        self.min_height = min_height
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)

        self.canvas = tk.Canvas(self, highlightthickness=0, borderwidth=0)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.vbar = ttk.Scrollbar(
            self, orient="vertical", command=self.canvas.yview
        )
        self.hbar = ttk.Scrollbar(
            self, orient="horizontal", command=self.canvas.xview
        )
        self.canvas.configure(
            yscrollcommand=self.vbar.set, xscrollcommand=self.hbar.set
        )
        self.inner = ttk.Frame(self.canvas, style="Dashboard.TFrame")
        self._window = self.canvas.create_window(
            0, 0, window=self.inner, anchor="nw"
        )
        self.bind("<Configure>", self._layout)

    def _layout(self, event=None):
        total_w = self.winfo_width()
        total_h = self.winfo_height()
        if total_w < 50 or total_h < 50:
            return

        # Fixed floors. Using the content request would feed back through
        # the wrapping labels and grow without bound.
        min_w = self.min_width
        min_h = self.min_height

        need_v = total_h < min_h
        need_h = (total_w - (self.BAR if need_v else 0)) < min_w
        if need_h:
            need_v = (total_h - self.BAR) < min_h

        view_w = total_w - (self.BAR if need_v else 0)
        view_h = total_h - (self.BAR if need_h else 0)
        inner_w = max(view_w, min_w)
        inner_h = max(view_h, min_h)

        self.canvas.itemconfigure(self._window, width=inner_w, height=inner_h)
        self.canvas.configure(scrollregion=(0, 0, inner_w, inner_h))

        if need_v:
            self.vbar.grid(row=0, column=1, sticky="ns")
        else:
            self.vbar.grid_remove()
            self.canvas.yview_moveto(0)
        if need_h:
            self.hbar.grid(row=1, column=0, sticky="ew")
        else:
            self.hbar.grid_remove()
            self.canvas.xview_moveto(0)


class MainView:
    def __init__(self, frame, sorting_view):
        self.frame = frame
        self.sorting = sorting_view
        self.colors = sorting_view.colors
        self.closed = False
        self.after_id = None

        self._cache = {}
        self.rounded = []
        self.neon_buttons = []
        self._images = OrderedDict()
        self._image_path = None
        self._photo = None
        self._photo_key = None
        self._insp_key = None
        self._score_key = None
        self._score_args = (None, None, None)
        self._hist_shown = 0
        self._event_serial = 0
        self._event_entries = 0

        frame.configure(style="Dashboard.TFrame", padding=0)
        frame.columnconfigure(0, weight=1)
        frame.rowconfigure(0, weight=1)

        self.scroller = ScrollableFrame(frame, MIN_WIDTH, MIN_HEIGHT)
        self.scroller.grid(row=0, column=0, sticky="nsew")
        root = self.scroller.inner
        root.configure(padding=(8, 6))
        # Column ratios: 21% / 56% / 23%.
        root.columnconfigure(0, weight=21, uniform="cols")
        root.columnconfigure(1, weight=56, uniform="cols")
        root.columnconfigure(2, weight=23, uniform="cols")
        root.rowconfigure(1, weight=1)

        self._build_status_bar(root)
        self._build_left(root)
        self._build_center(root)
        self._build_right(root)

        ttk.Label(
            root,
            text=(
                "Educational simulation, no physical PLC  /  Rejection rate "
                "= rejected / (accepted + rejected), not accuracy  /  "
                "Sigmoid score is not a calibrated probability"
            ),
            style="DashboardFoot.TLabel",
        ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(4, 0))

        frame.bind("<Map>", lambda _e: self._schedule(0), add="+")
        self._schedule(0)

    # ------------------------------------------------------------------
    # construction helpers
    # ------------------------------------------------------------------
    def panel(self, parent, title, note=None):
        outer = RoundedFrame(parent, self.colors)
        self.rounded.append(outer)
        inner = outer.body
        inner.columnconfigure(0, weight=1)
        inner.rowconfigure(1, weight=1)

        header = ttk.Frame(inner)
        header.grid(row=0, column=0, sticky="ew", pady=(0, 6))
        header.columnconfigure(1, weight=1)
        ttk.Label(
            header, text=title, style="PanelCaption.TLabel"
        ).grid(row=0, column=0, sticky="w")
        if note:
            ttk.Label(
                header, text=note, style="PanelMuted.TLabel"
            ).grid(row=0, column=1, sticky="e")

        body = ttk.Frame(inner)
        body.grid(row=1, column=0, sticky="nsew")
        return outer, body

    def _button(self, parent, text, command, kind, variable=None):
        button = NeonButton(
            parent, text, command, kind, self.colors, variable=variable
        )
        self.neon_buttons.append(button)
        return button

    def _build_status_bar(self, root):
        bar = ttk.Frame(root, style="Dashboard.TFrame")
        bar.grid(row=0, column=0, columnspan=3, sticky="ew", pady=(0, 8))
        bar.columnconfigure(2, weight=1)

        ttk.Label(
            bar, text="LINE-01 // FABRIC DEFECT VISION SCADA",
            style="DashboardTitle.TLabel",
        ).grid(row=0, column=0, sticky="w", padx=(0, 12))

        self.state_text = tk.StringVar(value="IDLE")
        self.state_label = ttk.Label(
            bar, textvariable=self.state_text, style="Status.TLabel",
            padding=(12, 5), width=20, anchor="center",
        )
        self.state_label.grid(row=0, column=1, sticky="w")

        self.model_text = tk.StringVar(value="MODEL LOADING")
        ttk.Label(
            bar, textvariable=self.model_text, style="Chip.TLabel",
        ).grid(row=0, column=3, sticky="e", padx=(8, 8))

        self.time_text = tk.StringVar(value="SIM TIME 0.0 s")
        ttk.Label(
            bar, textvariable=self.time_text, style="DashboardMuted.TLabel",
        ).grid(row=0, column=4, sticky="e")

    def _build_left(self, root):
        left = ttk.Frame(root, style="Dashboard.TFrame")
        left.grid(row=1, column=0, sticky="nsew", padx=(0, 10))
        left.columnconfigure(0, weight=1)
        left.rowconfigure(1, weight=1)

        # ---- operator panel ----------------------------------------
        outer, body = self.panel(left, "OPERATOR PANEL")
        outer.grid(row=0, column=0, sticky="ew", pady=(0, 10))
        body.columnconfigure((0, 1), weight=1, uniform="op")

        self._button(
            body, "SELECT IMAGE", self.sorting.select_image, "neutral",
        ).grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, 6))

        self.file_label = ttk.Label(
            body, textvariable=self.sorting.file_text,
            style="PanelMuted.TLabel", wraplength=170,
        )
        self.file_label.grid(row=1, column=0, columnspan=2, sticky="w",
                             pady=(0, 8))
        body.bind(
            "<Configure>",
            lambda e: self.file_label.configure(
                wraplength=max(80, e.width - 4)
            ),
        )

        self._button(
            body, "START / RESUME", self.sorting.start, "green",
        ).grid(row=2, column=0, sticky="ew", padx=(0, 4), pady=(0, 4))
        self._button(
            body, "STOP", self.sorting.sim.stop, "amber",
        ).grid(row=2, column=1, sticky="ew", padx=(4, 0), pady=(0, 4))
        self._button(
            body, "RESET", self.sorting.reset, "cyan",
        ).grid(row=3, column=0, sticky="ew", padx=(0, 4), pady=(0, 4))
        self._button(
            body, "REMOVE PIECE", self.sorting.remove_piece, "neutral",
        ).grid(row=3, column=1, sticky="ew", padx=(4, 0), pady=(0, 4))

        self.estop_button = self._button(
            body, "EMERGENCY STOP", self._toggle_emergency, "red",
            variable=self.sorting.estop,
        )
        self.estop_button.grid(row=4, column=0, columnspan=2, sticky="ew",
                               pady=(4, 8))

        recovery = ttk.Label(
            body,
            text=(
                "Recovery: clear cause → pusher home → remove "
                "piece → Reset → Start"
            ),
            style="PanelMuted.TLabel", wraplength=170, justify="left",
        )
        recovery.grid(row=5, column=0, columnspan=2, sticky="w")
        body.bind(
            "<Configure>",
            lambda e: (
                self.file_label.configure(wraplength=max(80, e.width - 4)),
                recovery.configure(wraplength=max(80, e.width - 4)),
            ),
        )

        # ---- controller signals ------------------------------------
        outer, body = self.panel(left, "CONTROLLER SIGNALS")
        outer.grid(row=1, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)

        self.leds = {}
        self.sig_rows = []
        for index, (key, title, kind) in enumerate(SIGNALS):
            row = tk.Frame(
                body, background=self.colors["surface"],
                highlightthickness=1,
                highlightbackground=self.colors["border"],
            )
            row.grid(row=index, column=0, sticky="ew", pady=(0, 3))
            row.columnconfigure(0, weight=1)
            ttk.Label(
                row, text=title, style="SignalName.TLabel",
            ).grid(row=0, column=0, sticky="w", padx=(8, 4), pady=3)
            value = ttk.Label(row, text="OFF", style="SigOff.TLabel")
            value.grid(row=0, column=1, padx=(0, 6))
            led = tk.Canvas(
                row, width=14, height=14, highlightthickness=0,
                background=self.colors["surface"],
            )
            led.ring = led.create_oval(
                0, 0, 13, 13, width=1, outline=self.colors["surface"],
            )
            oval = led.create_oval(2, 2, 11, 11, width=1)
            led.grid(row=0, column=2, padx=(0, 8))
            self.leds[key] = (led, oval, value, kind)
            self.sig_rows.append(row)

        # ---- outcome distribution ------------------------------------
        outer, body = self.panel(left, "OUTCOME DISTRIBUTION")
        outer.grid(row=2, column=0, sticky="ew", pady=(10, 0))
        body.columnconfigure(0, weight=1)
        self.dist_canvas = tk.Canvas(
            body, height=74, highlightthickness=0,
            background=self.colors["surface"],
        )
        self.dist_canvas.grid(row=0, column=0, sticky="ew")
        self.dist_canvas.bind("<Configure>", lambda _e: self._draw_dist(True))
        self._dist_args = (0, 0, 0)
        self._dist_key = None

    def _build_center(self, root):
        center = ttk.Frame(root, style="Dashboard.TFrame")
        center.grid(row=1, column=1, sticky="nsew", padx=(0, 10))
        center.columnconfigure(0, weight=1)
        center.rowconfigure(0, weight=3, minsize=200)
        center.rowconfigure(2, weight=2, minsize=196)
        center.rowconfigure(3, weight=2, minsize=92)

        # ---- conveyor ------------------------------------------------
        outer, body = self.panel(
            center, "CONVEYOR LINE",
            note="positions in normalised units (0-100)",
        )
        outer.grid(row=0, column=0, sticky="nsew", pady=(0, 10))
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)
        self.conveyor = ConveyorCanvas(
            body, self.colors, height=150, width=300
        )
        self.conveyor.grid(row=0, column=0, sticky="nsew")

        # ---- counters ------------------------------------------------
        cards = ttk.Frame(center, style="Dashboard.TFrame")
        cards.grid(row=1, column=0, sticky="ew", pady=(0, 10))
        self.metrics = {}
        for column, (key, title, style) in enumerate([
            ("accepted", "ACCEPTED", "CardGreen.TLabel"),
            ("rejected", "REJECTED", "CardRed.TLabel"),
            ("aborted", "ABORTED", "CardAmber.TLabel"),
            ("rate", "REJECTION RATE", "CardValue.TLabel"),
        ]):
            cards.columnconfigure(column, weight=1, uniform="metric")
            card = RoundedFrame(cards, self.colors, pad=9)
            self.rounded.append(card)
            card.grid(row=0, column=column, sticky="ew",
                      padx=(0, 8 if column < 3 else 0))
            ttk.Label(
                card.body, text=title, style="PanelCaption.TLabel",
            ).pack(anchor="w")
            variable = tk.StringVar(value="—")
            self.metrics[key] = variable
            ttk.Label(
                card.body, textvariable=variable, style=style,
            ).pack(anchor="w", pady=(0, 0))

        # ---- inspection ----------------------------------------------
        outer, body = self.panel(center, "INSPECTION")
        outer.grid(row=2, column=0, sticky="nsew", pady=(0, 10))
        body.columnconfigure(0, weight=2, uniform="insp")
        body.columnconfigure(1, weight=3, uniform="insp")
        body.rowconfigure(0, weight=1)

        self.image_holder = RoundedFrame(body, self.colors, radius=10, pad=6)
        self.rounded.append(self.image_holder)
        self.image_holder.grid(row=0, column=0, sticky="nsew", padx=(0, 14))
        self.image_canvas = tk.Canvas(
            self.image_holder.body, width=90, height=90,
            highlightthickness=0, background=self.colors["canvas"],
        )
        self.image_canvas.pack(fill="both", expand=True)
        self.image_canvas.bind("<Configure>", lambda _e: self._draw_image())

        info = ttk.Frame(body)
        info.grid(row=0, column=1, sticky="nsew")
        info.columnconfigure(0, weight=1)

        top = ttk.Frame(info)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(0, weight=1)
        self.verdict_text = tk.StringVar(value="NO PIECE")
        self.verdict_label = ttk.Label(
            top, textvariable=self.verdict_text, style="Verdict.TLabel",
        )
        self.verdict_label.grid(row=0, column=0, sticky="w")
        self.outcome_text = tk.StringVar(value="")
        self.outcome_label = ttk.Label(
            top, textvariable=self.outcome_text,
            style="OutcomeNeutral.TLabel",
        )
        self.outcome_label.grid(row=0, column=1, sticky="e")

        self.piece_text = tk.StringVar(value="No active piece")
        ttk.Label(
            info, textvariable=self.piece_text, style="Mono.TLabel",
        ).grid(row=1, column=0, sticky="w", pady=(0, 6))

        score_row = ttk.Frame(info)
        score_row.grid(row=2, column=0, sticky="ew")
        score_row.columnconfigure(0, weight=1)
        ttk.Label(
            score_row, text="Defect score (sigmoid)",
            style="PanelMuted.TLabel",
        ).grid(row=0, column=0, sticky="w")
        self.score_text = tk.StringVar(value="—")
        ttk.Label(
            score_row, textvariable=self.score_text, style="MonoStrong.TLabel",
        ).grid(row=0, column=1, sticky="e")

        self.score_canvas = tk.Canvas(
            info, height=36, highlightthickness=0,
            background=self.colors["surface"],
        )
        self.score_canvas.grid(row=3, column=0, sticky="ew", pady=(4, 0))
        self.score_canvas.bind("<Configure>", lambda _e: self._draw_score())

        self.threshold_text = tk.StringVar(value="Threshold unavailable")
        ttk.Label(
            info, textvariable=self.threshold_text,
            style="PanelMuted.TLabel",
        ).grid(row=4, column=0, sticky="w")

        # ---- recent pieces -------------------------------------------
        outer, body = self.panel(
            center, "RECENT PIECES",
            note="completed and aborted, newest first",
        )
        outer.grid(row=3, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(0, weight=1)

        columns = ("id", "image", "score", "prediction", "outcome", "time")
        self.table = ttk.Treeview(
            body, columns=columns, show="headings", height=2,
            style="Compact.Treeview", selectmode="browse",
        )
        for name, title, width, stretch in [
            ("id", "Piece", 56, False),
            ("image", "Image", 110, True),
            ("score", "Score", 90, False),
            ("prediction", "Prediction", 96, False),
            ("outcome", "Outcome", 90, False),
            ("time", "Sim. time (s)", 92, False),
        ]:
            self.table.heading(name, text=title, anchor="w")
            self.table.column(
                name, width=width, minwidth=40, stretch=stretch, anchor="w"
            )
        bar = ttk.Scrollbar(body, orient="vertical", command=self.table.yview)
        self.table.configure(yscrollcommand=bar.set)
        self.table.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")

    def _build_right(self, root):
        right = ttk.Frame(root, style="Dashboard.TFrame")
        right.grid(row=1, column=2, sticky="nsew")
        right.columnconfigure(0, weight=1)
        right.rowconfigure(0, weight=1)

        outer, body = self.panel(right, "ALARMS & EVENTS")
        outer.grid(row=0, column=0, sticky="nsew")
        body.columnconfigure(0, weight=1)
        body.rowconfigure(1, weight=1)

        self.alarm_text = tk.StringVar(value="No active alarm")
        self.alarm_label = ttk.Label(
            body, textvariable=self.alarm_text, style="AlarmOk.TLabel",
            wraplength=200, justify="left",
        )
        self.alarm_label.grid(row=0, column=0, columnspan=2, sticky="ew",
                              pady=(0, 8))
        body.bind(
            "<Configure>",
            lambda e: self.alarm_label.configure(
                wraplength=max(80, e.width - 24)
            ),
        )

        self.events_text = tk.Text(
            body, width=12, height=4, wrap="word", state="disabled",
            relief="flat", borderwidth=0, highlightthickness=0,
            padx=8, pady=6, cursor="arrow", takefocus=0,
        )
        self.events_text.grid(row=1, column=0, sticky="nsew")
        bar = ttk.Scrollbar(
            body, orient="vertical", command=self.events_text.yview
        )
        self.events_text.configure(yscrollcommand=bar.set)
        bar.grid(row=1, column=1, sticky="ns")
        self._configure_event_tags()

    # ------------------------------------------------------------------
    # theme
    # ------------------------------------------------------------------
    def apply_theme(self, colors):
        self.colors = colors
        self.scroller.canvas.configure(background=colors["background"])
        for frame in self.rounded:
            frame.set_colors(colors)
        for button in self.neon_buttons:
            button.set_colors(colors)
        self.conveyor.set_colors(colors)
        self.image_canvas.configure(background=colors["canvas"])
        self._insp_key = None
        self.score_canvas.configure(background=colors["surface"])
        for led, _oval, _value, _kind in self.leds.values():
            led.configure(background=colors["surface"])
        for row in self.sig_rows:
            row.configure(
                background=colors["surface"],
                highlightbackground=colors["border"],
            )
        self.dist_canvas.configure(background=colors["surface"])
        self._draw_dist(True)
        self._configure_event_tags()
        self._configure_table_tags()
        self._cache.clear()
        self._draw_image()
        self._draw_score(force=True)

    def _configure_event_tags(self):
        p = self.colors
        t = self.events_text
        t.configure(
            background=p["surface"], foreground=p["text"],
            selectbackground=p["accent"], selectforeground="#ffffff",
        )
        t.tag_configure("gap", font=("Segoe UI", 3))
        for level, tint, color in [
            ("info", p["tint_info"], p["cyan"]),
            ("warning", p["tint_warning"], p["amber"]),
            ("fault", p["tint_fault"], p["red"]),
        ]:
            t.tag_configure(
                f"card_{level}", background=tint, lmargin1=10, lmargin2=10,
                rmargin=8, spacing1=2, spacing3=2,
            )
            t.tag_configure(
                f"lvl_{level}", foreground=color, font=("Consolas", 9, "bold"),
            )
        t.tag_configure("time", foreground=p["muted"], font=("Consolas", 9))
        t.tag_configure("msg", font=("Segoe UI", 9))

    def _configure_table_tags(self):
        p = self.colors
        self.table.tag_configure("accepted", foreground=p["green"])
        self.table.tag_configure("rejected", foreground=p["red"])
        self.table.tag_configure("aborted", foreground=p["amber"])

    # ------------------------------------------------------------------
    # commands
    # ------------------------------------------------------------------
    def _toggle_emergency(self):
        self.sorting.sim.set_emergency_stop(self.sorting.estop.get())

    # ------------------------------------------------------------------
    # refresh loop (observation only)
    # ------------------------------------------------------------------
    def _schedule(self, delay_ms):
        if self.closed:
            return
        if self.after_id is not None:
            self.frame.after_cancel(self.after_id)
        self.after_id = self.frame.after(delay_ms, self.refresh)

    def refresh(self):
        self.after_id = None
        if self.closed:
            return
        if not self.frame.winfo_ismapped():
            self._schedule(HIDDEN_REFRESH_MS)
            return

        sim = self.sorting.sim
        self.conveyor.render(sim)
        self._update_header(sim)
        self._update_counters(sim)
        self._update_signals(sim)
        self._update_inspection(sim)
        self._update_table(sim)
        self._update_alarm(sim)
        self._pull_events()
        self._schedule(REFRESH_MS)

    def _changed(self, key, value):
        if self._cache.get(key) == value:
            return False
        self._cache[key] = value
        return True

    def _update_header(self, sim):
        faulted = sim.state.value == "fault"
        name = sim.state.value.replace("_", " ").upper()
        if faulted:
            text, style = "FAULT", "FaultStatus.TLabel"
        elif sim.running:
            text, style = name, "StatusRun.TLabel"
        elif sim.piece is not None:
            text, style = f"{name} / PAUSED", "StatusWarn.TLabel"
        else:
            text, style = name, "Status.TLabel"
        if self._changed("state", (text, style)):
            self.state_text.set(text)
            self.state_label.configure(style=style)

        inspector = self.sorting.get_inspector()
        if inspector is None:
            model = "MODEL LOADING OR UNAVAILABLE"
        else:
            model = (
                f"FabricCNN · CPU · Epoch "
                f"{getattr(inspector, 'epoch', '?')} · Threshold "
                f"{inspector.threshold:.2f} · SHA-256 verified"
            )
        if self._changed("model", model):
            self.model_text.set(model)

        stamp = f"SIM TIME {sim.simulation_time:6.1f} s"
        if self._changed("time", stamp):
            self.time_text.set(stamp)

    def _update_counters(self, sim):
        rate = sim.rejection_rate
        values = {
            "accepted": str(sim.accepted),
            "rejected": str(sim.rejected),
            "aborted": str(sim.aborted),
            "rate": "N/A" if rate is None else f"{rate:.1%}",
        }
        for key, text in values.items():
            if self._changed("metric_" + key, text):
                self.metrics[key].set(text)
        self._dist_args = (sim.accepted, sim.rejected, sim.aborted)
        self._draw_dist()

    def _draw_dist(self, force=False):
        canvas = self.dist_canvas
        accepted, rejected, aborted = self._dist_args
        width = max(canvas.winfo_width(), 120)
        key = (accepted, rejected, aborted, width, id(self.colors))
        if not force and key == self._dist_key:
            return
        self._dist_key = key
        p = self.colors
        canvas.delete("all")
        total = max(accepted + rejected + aborted, 1)
        for i, (name, count, color) in enumerate([
            ("accepted", accepted, p["green"]),
            ("rejected", rejected, p["red"]),
            ("aborted", aborted, p["amber"]),
        ]):
            y = 4 + i * 24
            canvas.create_text(2, y, text=name, anchor="nw",
                               fill=p["muted"], font=("Consolas", 9))
            canvas.create_text(width - 2, y, text=str(count), anchor="ne",
                               fill=p["text"], font=("Consolas", 9))
            canvas.create_rectangle(2, y + 15, width - 2, y + 19,
                                    fill=p["button"], outline="")
            if count:
                canvas.create_rectangle(
                    2, y + 15, 2 + (width - 4) * count / total, y + 19,
                    fill=color, outline="",
                )

    def _update_signals(self, sim):
        tags = sim.tags
        p = self.colors
        for key, (led, oval, value, kind) in self.leds.items():
            active = bool(tags.get(key))
            if not self._changed("sig_" + key, active):
                continue
            if active:
                color = p["red"] if kind == "danger" else p["green"]
                style = "SigFault.TLabel" if kind == "danger" else "SigOn.TLabel"
            else:
                color = p["canvas"]
                style = "SigOff.TLabel"
            led.itemconfigure(
                oval, fill=color,
                outline=color if active else p["border"],
            )
            led.itemconfigure(
                led.ring,
                outline=mix(color, p["surface"], 0.55) if active
                else p["surface"],
            )
            value.configure(text="ON" if active else "OFF", style=style)

        estop = sim.emergency_stop
        if self._changed("estop_text", estop):
            self.estop_button.set_text(
                "E-STOP ACTIVE: RELEASE" if estop else "EMERGENCY STOP"
            )

    def _update_alarm(self, sim):
        alarm = sim.alarm
        if self._changed("alarm", alarm):
            if alarm:
                self.alarm_text.set(alarm)
                self.alarm_label.configure(style="AlarmBanner.TLabel")
            else:
                self.alarm_text.set("No active alarm")
                self.alarm_label.configure(style="AlarmOk.TLabel")

    # ------------------------------------------------------------------
    # inspection panel
    # ------------------------------------------------------------------
    def _current_piece(self, sim):
        piece = sim.piece
        if piece is not None:
            return {
                "id": piece.piece_id, "path": piece.image_path,
                "score": piece.score, "defective": piece.defective,
                "outcome": "IN PROCESS",
            }
        if sim.history:
            last = sim.history[-1]
            return {
                "id": last["piece_id"], "path": last["image_path"],
                "score": last["score"], "defective": last["defective"],
                "outcome": last["outcome"].upper(),
            }
        return None

    def _update_inspection(self, sim):
        view = self._current_piece(sim)
        inspector = self.sorting.get_inspector()
        threshold = getattr(inspector, "threshold", None)
        key = (
            None if view is None else tuple(sorted(view.items())),
            threshold,
        )
        if key == self._insp_key:
            return
        self._insp_key = key

        if view is None:
            verdict, vstyle = "NO PIECE", "Verdict.TLabel"
            piece_line = "No active piece"
            outcome = ""
            score_text = "—"
            image_path = None
        else:
            if view["score"] is None:
                verdict, vstyle = "PENDING", "Verdict.TLabel"
            elif view["defective"]:
                verdict, vstyle = "DEFECTIVE", "VerdictDefective.TLabel"
            else:
                verdict, vstyle = "NORMAL", "VerdictNormal.TLabel"
            piece_line = (
                f"ITEM #{view['id']:04d}  |  "
                f"{Path(view['path']).name}"
            )
            outcome = view["outcome"]
            score_text = (
                "pending" if view["score"] is None
                else f"{view['score']:.6f}"
            )
            image_path = view["path"]

        border = {
            "VerdictDefective.TLabel": self.colors["red"],
            "VerdictNormal.TLabel": self.colors["green"],
        }.get(vstyle, self.colors["border"])
        neon = vstyle in (
            "VerdictDefective.TLabel", "VerdictNormal.TLabel"
        )
        self.image_holder.restyle(
            border=border if neon else None, glow=border if neon else None
        )
        self.verdict_text.set(verdict)
        self.verdict_label.configure(style=vstyle)
        self.piece_text.set(piece_line)
        self.score_text.set(score_text)

        self.outcome_text.set(outcome)
        ostyle = {
            "ACCEPTED": "OutcomeAccepted.TLabel",
            "REJECTED": "OutcomeRejected.TLabel",
        }.get(outcome, "OutcomeNeutral.TLabel")
        self.outcome_label.configure(style=ostyle)

        if threshold is None:
            self.threshold_text.set("Threshold unavailable")
        else:
            self.threshold_text.set(
                f"Threshold {threshold:.2f} (fixed)  ·  "
                f"score ≥ {threshold:.2f} → DEFECTIVE"
            )

        self._score_args = (
            None if view is None else view["score"],
            threshold,
            None if view is None else view["defective"],
        )
        self._draw_score(force=True)

        if image_path != self._image_path:
            self._image_path = image_path
            self._load_image(image_path)
        self._draw_image()

    def _load_image(self, path):
        """Read each piece image from disk once and keep a small cache."""
        if path is None or path in self._images:
            if path in self._images:
                self._images.move_to_end(path)
            return
        try:
            with Image.open(path) as source:
                self._images[path] = source.convert("RGB")
        except Exception:
            self._images[path] = None
        while len(self._images) > IMAGE_CACHE_SIZE:
            self._images.popitem(last=False)

    def _draw_image(self):
        canvas = self.image_canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 20)
        height = max(canvas.winfo_height(), 20)
        path = self._image_path
        image = self._images.get(path) if path else None

        if image is None:
            text = "NO IMAGE" if path is None else "IMAGE UNAVAILABLE"
            canvas.create_text(
                width / 2, height / 2, text=text,
                fill=self.colors["muted"], font=("Consolas", 9, "bold"),
            )
            self._photo = None
            self._photo_key = None
            return

        side = max(32, min(width, height) - 12)
        key = (path, side)
        if key != self._photo_key:
            scale = min(side / image.width, side / image.height)
            size = (
                max(1, int(image.width * scale)),
                max(1, int(image.height * scale)),
            )
            self._photo = ImageTk.PhotoImage(
                image.resize(size, Image.Resampling.NEAREST), master=canvas
            )
            self._photo_key = key
        canvas.create_image(width // 2, height // 2, image=self._photo)

    def _draw_score(self, force=False):
        canvas = self.score_canvas
        score, threshold, defective = self._score_args
        width = max(canvas.winfo_width(), 120)
        key = (score, threshold, defective, width, id(self.colors))
        if not force and key == self._score_key:
            return
        self._score_key = key

        p = self.colors
        canvas.delete("all")
        pad = 6
        x0, x1 = pad, width - pad
        y0, y1 = 16, 28
        span = x1 - x0

        canvas.create_rectangle(
            x0, y0, x1, y1, fill=p["button"], outline=p["border"],
        )
        if score is not None:
            fill = p["red"] if defective else p["green"]
            canvas.create_rectangle(
                x0 - 2, y0 - 2,
                x0 + span * max(0.0, min(1.0, score)) + 2, y1 + 2,
                fill=mix(fill, p["surface"], 0.72), outline="",
            )
            canvas.create_rectangle(
                x0, y0, x0 + span * max(0.0, min(1.0, score)), y1,
                fill=fill, outline="",
            )
        if threshold is not None:
            tx = x0 + span * threshold
            canvas.create_line(tx, y0 - 5, tx, y1 + 5, fill=p["amber"],
                               width=2)
            anchor = "e" if threshold > 0.8 else "w"
            canvas.create_text(
                tx + (-4 if anchor == "e" else 4), 7,
                text=f"threshold {threshold:.2f}", fill=p["amber"],
                font=("Consolas", 8, "bold"), anchor=anchor,
            )
        canvas.create_text(x0, 38, text="0", fill=p["muted"],
                           font=("Consolas", 8), anchor="w")
        canvas.create_text(x1, 38, text="1", fill=p["muted"],
                           font=("Consolas", 8), anchor="e")

    # ------------------------------------------------------------------
    # recent pieces and event log
    # ------------------------------------------------------------------
    def _update_table(self, sim):
        history = sim.history
        if len(history) == self._hist_shown:
            return
        self._configure_table_tags()
        for entry in history[self._hist_shown:]:
            score = entry["score"]
            defective = entry["defective"]
            self.table.insert(
                "", 0,
                values=(
                    f"#{entry['piece_id']:04d}",
                    Path(entry["image_path"]).name,
                    "—" if score is None else f"{score:.6f}",
                    "—" if defective is None
                    else ("DEFECTIVE" if defective else "NORMAL"),
                    entry["outcome"].upper(),
                    f"{entry['simulation_time']:.2f}",
                ),
                tags=(entry["outcome"],),
            )
        self._hist_shown = len(history)
        children = self.table.get_children()
        for extra in children[MAX_TABLE_ROWS:]:
            self.table.delete(extra)

    def _pull_events(self):
        new_events = self.sorting.events.since(self._event_serial)
        if not new_events:
            return
        text = self.events_text
        at_bottom = text.yview()[1] >= 0.98
        text.configure(state="normal")
        for event in new_events:
            level = event.level.lower()
            card = f"card_{level}"
            text.insert("end", f"{event.level}", (card, f"lvl_{level}"))
            text.insert(
                "end", f"   {event.sim_time:.2f} s\n", (card, "time"),
            )
            text.insert("end", f"{event.message}\n", (card, "msg"))
            text.insert("end", "\n", ("gap",))
            self._event_entries += 1
            self._event_serial = event.serial
        while self._event_entries > MAX_EVENT_ENTRIES:
            text.delete("1.0", "4.0")
            self._event_entries -= 1
        text.configure(state="disabled")
        if at_bottom:
            text.see("end")

    # ------------------------------------------------------------------
    def close(self):
        self.closed = True
        if self.after_id is not None:
            self.frame.after_cancel(self.after_id)
            self.after_id = None
