from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import time
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from ui_theme import PALETTES

from process_simulation import ProcessSimulation, State


ROOT = Path(__file__).resolve().parent


class SortingView:
    def __init__(self, frame, get_inspector):
        self.frame = frame
        self.get_inspector = get_inspector
        self.sim = ProcessSimulation()
        self.colors = PALETTES["Light"]
        self.selected_path = None
        self.future = None
        self.request_id = None
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.closed = False
        self.last_tick = time.monotonic()

        ttk.Label(
            frame, text="Conveyor and Sorting",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        controls = ttk.Frame(frame)
        controls.pack(fill="x", pady=12)

        for text, command in [
            ("Select image", self.select_image),
            ("Start / Resume", self.start),
            ("Stop", self.sim.stop),
            ("Remove piece", self.remove_piece),
            ("Reset", self.reset),
        ]:
            ttk.Button(
                controls,
                text=text,
                command=command,
                style="Accent.TButton" if text == "Start / Resume" else "TButton",
            ).pack(side="left", padx=(0, 6))

        self.estop = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame,
            text="Emergency stop",
            variable=self.estop,
            command=lambda: self.sim.set_emergency_stop(self.estop.get()),
        ).pack(anchor="w")

        self.file_text = tk.StringVar(value="No image selected.")
        ttk.Label(
            frame, textvariable=self.file_text, wraplength=740
        ).pack(anchor="w", pady=8)

        self.canvas = tk.Canvas(
            frame, height=280, background="#f1f5f9",
            highlightthickness=0,
        )
        self.canvas.pack(fill="x", pady=8)

        self.status = tk.StringVar()
        self.result = tk.StringVar(value="Inspection result: pending")
        self.counts = tk.StringVar()
        self.alarm = tk.StringVar()

        for variable in (self.status, self.result, self.counts, self.alarm):
            ttk.Label(
                frame, textvariable=variable, wraplength=740
            ).pack(anchor="w", pady=3)

        ttk.Label(
            frame,
            text=(
                "One piece per Start cycle. Stop preserves the active piece. "
                "After a fault: clear the cause, remove the piece, "
                "Reset, then Start."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(10, 0))

        self.render()
        self.after_id = frame.after(50, self.update)

    def show_error(self, exc):
        messagebox.showerror(
            "Simulation", str(exc), parent=self.frame
        )

    def select_image(self):
        if self.sim.piece is not None or self.sim.state != State.IDLE:
            self.show_error("Finish or recover the current cycle first.")
            return

        dataset_dir = ROOT / "data" / "raw"
        path = filedialog.askopenfilename(
            parent=self.frame,
            title="Select a 64x64 fabric patch",
            initialdir=str(dataset_dir if dataset_dir.exists() else ROOT),
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"),
                ("All files", "*.*"),
            ],
        )
        if path:
            self.selected_path = path
            self.file_text.set(f"Selected: {Path(path).name}")

    def start(self):
        try:
            if self.get_inspector() is None:
                raise ValueError("The model is not ready.")
            if self.sim.state == State.IDLE:
                if self.future is not None:
                    raise ValueError("Wait for the previous inference to finish.")
                if not self.selected_path:
                    raise ValueError("Select an image first.")

            self.sim.start()

            if self.sim.state == State.IDLE:
                piece_id = self.sim.load_piece(self.selected_path)
                self.result.set(
                    f"Piece {piece_id} | Inspection result: pending"
                )
        except Exception as exc:
            self.show_error(exc)

    def remove_piece(self):
        try:
            self.sim.remove_faulted_piece()
        except Exception as exc:
            self.show_error(exc)

    def reset(self):
        try:
            self.sim.reset()
        except Exception as exc:
            self.show_error(exc)

    def begin_inference(self):
        inspector = self.get_inspector()
        if inspector is None:
            self.sim.fail("Model unavailable.")
            return
        if self.future is not None:
            self.sim.fail("Previous inference is still running.")
            return

        # Capture the ID and image belonging to this specific piece.
        self.request_id = self.sim.piece.piece_id
        image_path = self.sim.piece.image_path
        self.result.set(f"Piece {self.request_id} | Inspecting...")
        self.future = self.executor.submit(inspector.predict, image_path)

    def collect_inference(self):
        if self.future is None or not self.future.done():
            return

        future = self.future
        piece_id = self.request_id
        self.future = None
        self.request_id = None

        # A late result after timeout, emergency or removal is discarded.
        current_request = (
            self.sim.state == State.INSPECTING
            and self.sim.piece is not None
            and self.sim.piece.piece_id == piece_id
        )

        try:
            prediction = future.result()
        except Exception as exc:
            if current_request:
                self.sim.fail(f"Inference failed: {exc}")
            return

        if not current_request:
            return

        if self.sim.submit_result(
            piece_id, prediction["score"], prediction["threshold"]
        ):
            label = "DEFECTIVE" if prediction["label"] else "NORMAL"
            self.result.set(
                f"Piece {piece_id} | {label} | "
                f"Score: {prediction['score']:.6f} | "
                f"Threshold: {prediction['threshold']:.2f}"
            )

    def update(self):
        if self.closed:
            return

        now = time.monotonic()
        # Bound each animation step after window dragging or UI delays.
        dt = min(max(now - self.last_tick, 0.001), 0.1)
        self.last_tick = now

        previous_state = self.sim.state
        self.sim.tick(dt)

        if self.sim.camera_trigger:
            self.begin_inference()

        self.collect_inference()

        # This first UI version runs one selected piece per Start.
        if previous_state != State.IDLE and self.sim.state == State.IDLE:
            self.sim.stop()

        self.render()
        self.after_id = self.frame.after(50, self.update)

    def apply_theme(self, colors):
        self.colors = colors
        self.canvas.configure(background=colors["canvas"])
        self.render()

    def render(self):
        sim = self.sim
        p = self.colors

        if sim.piece is None:
            self.result.set("No active piece. See Statistics for history.")

        self.status.set(
            f"State: {sim.state.value} | "
            f"Running: {sim.running} | "
            f"Motor: {sim.conveyor_motor} | "
            f"Pusher home: {sim.pusher_home}"
        )

        rate = sim.rejection_rate
        rate_text = "N/A" if rate is None else f"{rate:.1%}"
        self.counts.set(
            f"Accepted: {sim.accepted} | Rejected: {sim.rejected} | "
            f"Aborted: {sim.aborted} | Rejection rate: {rate_text}"
        )
        self.alarm.set(f"Alarm: {sim.alarm or 'none'}")

        canvas = self.canvas
        canvas.delete("all")
        width = max(canvas.winfo_width(), 700)
        left, right = 40, width - 70

        def x(position):
            return left + (right - left) * position / 100.0

        canvas.create_rectangle(
            left, 100, right, 160,
            fill=p["belt"],
            outline=p["border"],
        )

        for position, name in [
            (0, "Loading"),
            (30, "Camera"),
            (70, "Sorting"),
            (100, "Accepted"),
        ]:
            px = x(position)
            canvas.create_line(
                px, 80, px, 170,
                dash=(4, 4),
                fill=p["muted"],
            )
            canvas.create_text(
                px, 65, text=name, fill=p["text"]
            )

        sort_x = x(70)
        canvas.create_rectangle(
            sort_x - 40, 215, sort_x + 40, 265,
            fill=p["reject_bg"],
            outline=p["reject_text"],
        )
        canvas.create_text(
            sort_x, 245,
            text="Reject bin",
            fill=p["reject_text"],
        )

        extension = sim.pusher_position * 75
        canvas.create_rectangle(
            sort_x - 8, 85, sort_x + 8, 100 + extension,
            fill=p["actuator"],
            outline=p["border"],
        )

        if sim.piece is not None and not sim.piece.counted:
            piece = sim.piece
            color = (
                "#94a3b8" if piece.defective is None
                else "#ef4444" if piece.defective
                else "#22c55e"
            )
            px = x(piece.position)
            py = 130

            if sim.state == State.EXTENDING:
                py += sim.pusher_position * 90

            canvas.create_rectangle(
                px - 17, py - 17, px + 17, py + 17,
                fill=color,
                outline=p["text"],
            )
            canvas.create_text(
                px, py,
                text=str(piece.piece_id),
                fill="#0f172a",
            )


    def close(self):
        self.closed = True
        self.frame.after_cancel(self.after_id)
        self.executor.shutdown(wait=False, cancel_futures=True)