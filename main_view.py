from tkinter import ttk


class MainView:
    def __init__(self, frame, sorting_view):
        self.frame = frame
        self.sorting = sorting_view

        ttk.Label(
            frame, text="Production Overview",
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w", pady=(0, 16))

        controls = ttk.Frame(frame)
        controls.pack(anchor="w", pady=(0, 12))

        for text, command in [
            ("Select image", self.sorting.select_image),
            ("Start / Resume", self.sorting.start),
            ("Stop", self.sorting.sim.stop),
            ("Remove piece", self.sorting.remove_piece),
            ("Reset", self.sorting.reset),
        ]:
            ttk.Button(
                controls,
                text=text,
                command=command,
                style="Accent.TButton" if text == "Start / Resume" else "TButton",
            ).pack(side="left", padx=(0, 6))

        ttk.Checkbutton(
            frame,
            text="Emergency stop",
            variable=self.sorting.estop,
            command=lambda: self.sorting.sim.set_emergency_stop(
                self.sorting.estop.get()
            ),
        ).pack(anchor="w", pady=(0, 16))

        for variable in [
            self.sorting.file_text,
            self.sorting.status,
            self.sorting.result,
            self.sorting.counts,
            self.sorting.alarm,
        ]:
            ttk.Label(
                frame, textvariable=variable, wraplength=740
            ).pack(anchor="w", pady=6)

        ttk.Separator(frame).pack(fill="x", pady=20)

        ttk.Label(
            frame,
            text=(
                "1. Select a 64x64 fabric patch.\n"
                "2. Press Start and follow the animation in Sorting.\n"
                "3. Review completed pieces in Statistics.\n\n"
                "Stop pauses the current cycle. After a fault, clear its "
                "cause, remove the active piece and press Reset. "
                "A separate Start is required to run again."
            ),
            wraplength=740,
            justify="left",
        ).pack(anchor="w")

        ttk.Label(
            frame,
            text=(
                "Academic baseline: sorting follows model predictions, "
                "which may be incorrect. No physical PLC is connected."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(20, 0))