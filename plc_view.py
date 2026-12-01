import tkinter as tk
from tkinter import ttk


class PLCView:
    def __init__(self, frame, simulation):
        self.frame = frame
        self.simulation = simulation

        ttk.Label(
            frame,
            text="PLC Simulation — Live Signals",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w")

        self.status = tk.StringVar()
        ttk.Label(
            frame, textvariable=self.status, wraplength=740
        ).pack(anchor="w", pady=12)

        self.jam_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame,
            text="Inject fault: conveyor jam",
            variable=self.jam_enabled,
            command=self.set_conveyor_jam,
        ).pack(anchor="w", pady=(0, 12))

        self.conflict_enabled = tk.BooleanVar(value=False)
        ttk.Checkbutton(
            frame,
            text="Inject fault: contradictory pusher sensors",
            variable=self.conflict_enabled,
            command=lambda: self.simulation.set_pusher_sensor_conflict(
                self.conflict_enabled.get()
            ),
        ).pack(anchor="w", pady=(0, 12))

        container = ttk.Frame(frame)
        container.pack(fill="both", expand=True)

        self.table = ttk.Treeview(
            container,
            columns=("signal", "value"),
            show="headings",
            height=15,
        )
        self.table.heading("signal", text="Signal")
        self.table.heading("value", text="Current value")
        self.table.column("signal", width=250, minwidth=180)
        self.table.column("value", width=400, minwidth=150)

        scrollbar = ttk.Scrollbar(
            container, orient="vertical", command=self.table.yview
        )
        self.table.configure(yscrollcommand=scrollbar.set)

        self.table.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")

        self.table.tag_configure("true", foreground="#166534")
        self.table.tag_configure("false", foreground="#64748b")

        ttk.Label(
            frame,
            text=(
                "Live signals and fault injection for the Sorting controller. "
                "Operate the line from the Sorting tab. "
                "This screen is not connected to a physical PLC."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(12, 6))

        ttk.Label(
            frame,
            text=(
                "Refresh: 50 ms. Short pulses may not be visible; "
                "this table is not an event recorder."
            ),
            wraplength=740,
        ).pack(anchor="w")

        self.refresh()

    def apply_theme(self, colors):
        self.table.tag_configure("true", foreground=colors["true"])
        self.table.tag_configure("false", foreground=colors["muted"])


    def set_conveyor_jam(self):
        self.simulation.conveyor_jammed = self.jam_enabled.get()

    def refresh(self):
        sim = self.simulation
        self.status.set(
            f"Controller state: {sim.state.value} | "
            f"Simulation time: {sim.simulation_time:.2f} s"
        )

        signals = dict(sim.tags)
        piece = sim.piece

        signals["image_path"] = piece.image_path if piece else None
        signals["defect_score"] = piece.score if piece else None

        if piece is None:
            result = "NO ACTIVE PIECE"
        elif piece.defective is None:
            result = "PENDING"
        else:
            result = "DEFECTIVE" if piece.defective else "NORMAL"
        signals["inspection_result"] = result

        for name, value in sorted(signals.items()):
            tag = ""
            if isinstance(value, bool):
                text = "TRUE" if value else "FALSE"
                tag = "true" if value else "false"
            elif value is None:
                text = "—"
            elif isinstance(value, float):
                text = f"{value:.6f}"
            else:
                text = str(value) if value != "" else "—"

            if self.table.exists(name):
                self.table.item(
                    name, values=(name, text), tags=(tag,)
                )
            else:
                self.table.insert(
                    "", "end", iid=name,
                    values=(name, text), tags=(tag,),
                )

        self.after_id = self.frame.after(50, self.refresh)

    def close(self):
        self.frame.after_cancel(self.after_id)