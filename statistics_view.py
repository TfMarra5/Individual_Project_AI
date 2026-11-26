from pathlib import Path
import tkinter as tk
from tkinter import ttk


class StatisticsView:
    def __init__(self, frame, simulation):
        self.frame = frame
        self.simulation = simulation
        self.displayed_rows = 0

        ttk.Label(
            frame,
            text="Production Statistics",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        self.summary = tk.StringVar()
        ttk.Label(
            frame, textvariable=self.summary, wraplength=740
        ).pack(anchor="w", pady=(12, 6))

        self.rate = tk.StringVar()
        ttk.Label(
            frame, textvariable=self.rate
        ).pack(anchor="w", pady=(0, 12))

        table_frame = ttk.Frame(frame)
        table_frame.pack(fill="both", expand=True)

        columns = (
            "piece_id",
            "image",
            "score",
            "prediction",
            "outcome",
            "time",
        )
        self.table = ttk.Treeview(
            table_frame,
            columns=columns,
            show="headings",
            height=12,
        )

        headings = {
            "piece_id": ("Piece ID", 65),
            "image": ("Image", 190),
            "score": ("Score", 85),
            "prediction": ("Prediction", 100),
            "outcome": ("Outcome", 100),
            "time": ("Sim. time (s)", 100),
        }

        for column, (title, width) in headings.items():
            self.table.heading(column, text=title)
            self.table.column(column, width=width, minwidth=60)

        vertical = ttk.Scrollbar(
            table_frame, orient="vertical", command=self.table.yview
        )
        horizontal = ttk.Scrollbar(
            table_frame, orient="horizontal", command=self.table.xview
        )
        self.table.configure(
            yscrollcommand=vertical.set,
            xscrollcommand=horizontal.set,
        )

        self.table.grid(row=0, column=0, sticky="nsew")
        vertical.grid(row=0, column=1, sticky="ns")
        horizontal.grid(row=1, column=0, sticky="ew")
        table_frame.rowconfigure(0, weight=1)
        table_frame.columnconfigure(0, weight=1)

        ttk.Label(
            frame,
            text=(
                "Rejection rate = rejected / (accepted + rejected). "
                "Aborted pieces are excluded. This is not model accuracy."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(12, 6))

        ttk.Label(
            frame,
            text=(
                "Session history only: closing the application clears it. "
                "Time is measured by the simulation clock. "
                "Scores are not calibrated probabilities."
            ),
            wraplength=740,
        ).pack(anchor="w")

        self.refresh()

    def refresh(self):
        sim = self.simulation
        completed = sim.accepted + sim.rejected

        self.summary.set(
            f"Completed: {completed} | Accepted: {sim.accepted} | "
            f"Rejected: {sim.rejected} | Aborted: {sim.aborted}"
        )

        rate = sim.rejection_rate
        rate_text = "N/A" if rate is None else f"{rate:.2%}"
        self.rate.set(f"Rejection rate: {rate_text}")

        for record in sim.history[self.displayed_rows:]:
            score = record["score"]
            defective = record["defective"]

            prediction = "PENDING"
            if defective is not None:
                prediction = "DEFECTIVE" if defective else "NORMAL"

            self.table.insert(
                "",
                "end",
                values=(
                    record["piece_id"],
                    Path(record["image_path"]).name,
                    "—" if score is None else f"{score:.6f}",
                    prediction,
                    record["outcome"].upper(),
                    f"{record['simulation_time']:.2f}",
                ),
            )
            self.displayed_rows += 1

        self.after_id = self.frame.after(200, self.refresh)

    def close(self):
        self.frame.after_cancel(self.after_id)