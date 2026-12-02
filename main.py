import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, ttk
from sorting_view import SortingView
from statistics_view import StatisticsView
from plc_view import PLCView
from main_view import MainView
from ui_theme import ThemeManager

from PIL import Image, ImageTk

from fabric_inference import FabricInspector


ROOT = Path(__file__).resolve().parent


class FabricApp:
    def __init__(self, root):
        self.root = root
        self.inspector = None
        self.preview_photo = None

        root.title("Fabric Inspection — Individual Project AI")
        # Size from the screen so 1366x768 laptops and scaled displays fit.
        width = min(1500, max(900, root.winfo_screenwidth() - 80))
        height = min(900, max(560, root.winfo_screenheight() - 120))
        root.geometry(f"{width}x{height}+20+20")
        root.minsize(900, 560)

        self.theme = ThemeManager(root)
        self.theme_name = tk.StringVar(value="Dark")
        self.theme.apply(self.theme_name.get())

        header = ttk.Frame(root, style="Header.TFrame")
        header.pack(fill="x", padx=12, pady=(8, 6))

        ttk.Label(
            header,
            text="Fabric Inspection AI",
            font=("Segoe UI", 15, "bold"),
            style="Header.TLabel",
        ).pack(side="left")

        ttk.Label(
            header,
            text="  |  educational simulation",
            style="Subtitle.TLabel",
        ).pack(side="left")

        theme_controls = ttk.Frame(header, style="Header.TFrame")
        theme_controls.pack(side="right")

        ttk.Label(
            theme_controls,
            text="Appearance",
            style="Subtitle.TLabel",
        ).pack(side="left", padx=(0, 8))

        theme_selector = ttk.Combobox(
            theme_controls,
            textvariable=self.theme_name,
            values=("Light", "Dark"),
            state="readonly",
            width=8,
        )
        theme_selector.pack(side="left")
        theme_selector.bind("<<ComboboxSelected>>", self.change_theme)

        notebook = ttk.Notebook(root)
        notebook.pack(fill="both", expand=True, padx=12, pady=(0, 12))

        screens = {
            "Main": "Production overview and start/stop controls will appear here.",
            "Inspection": None,
            "Sorting": "The conveyor and reject actuator simulation will appear here.",
            "Statistics": "Production counts and inspection history will appear here.",
            "PLC Simulation": "Simulated sensor inputs and actuator outputs will appear here.",
        }

        for title, description in screens.items():
            frame = ttk.Frame(
                notebook, padding=0 if title == "Main" else 24
            )
            notebook.add(frame, text=title)

            if title == "Main":
                self.main_frame = frame
            elif title == "Inspection":
                self.build_inspection(frame)
            elif title == "Sorting":
                self.sorting_view = SortingView(
                    frame, lambda: self.inspector
                )
            elif title == "Statistics":
                self.statistics_view = StatisticsView(
                    frame, self.sorting_view.sim
                )
            elif title == "PLC Simulation":
                self.plc_view = PLCView(
                    frame, self.sorting_view.sim
                )
            else:
                ttk.Label(
                    frame, text=title, font=("Segoe UI", 18, "bold")
                ).pack(anchor="w")
                ttk.Label(
                    frame, text=description, wraplength=700
                ).pack(anchor="w", pady=16)

        self.main_view = MainView(self.main_frame, self.sorting_view)
        notebook.select(self.main_frame)
        
        self.change_theme()

        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self.load_model)

    def change_theme(self, event=None):
        self.theme.apply(self.theme_name.get())
        colors = self.theme.colors

        self.preview.configure(
            background=colors["canvas"],
            foreground=colors["muted"],
        )
        self.sorting_view.apply_theme(colors)
        self.main_view.apply_theme(colors)
        self.plc_view.apply_theme(colors)

    def close(self):
        self.main_view.close()
        self.plc_view.close()
        self.statistics_view.close()
        self.sorting_view.close()
        self.root.destroy()

        
    def build_inspection(self, frame):
        ttk.Label(
            frame, text="Image Inspection", font=("Segoe UI", 18, "bold")
        ).pack(anchor="w")

        self.model_status = tk.StringVar(value="Loading model...")
        ttk.Label(
            frame, textvariable=self.model_status, wraplength=740
        ).pack(anchor="w", pady=(8, 12))

        self.load_button = ttk.Button(
            frame,
            text="Load image and inspect",
            command=self.inspect_image,
            state="disabled",
            style="Accent.TButton",
        )
        self.load_button.pack(anchor="w")

        self.file_text = tk.StringVar(value="No image selected.")
        ttk.Label(
            frame, textvariable=self.file_text, wraplength=740
        ).pack(anchor="w", pady=(10, 12))

        content = ttk.Frame(frame)
        content.pack(fill="x")

        self.preview = tk.Label(
            content,
            text="64 x 64 image preview",
            background="#e5e7eb",
            foreground="#111827",
        )
        self.preview.pack(side="left", padx=(0, 24))

        details = ttk.Frame(content)
        details.pack(side="left", fill="both", expand=True)

        self.result_text = tk.StringVar(value="Prediction: —")
        self.score_text = tk.StringVar(value="Defect score (sigmoid): —")
        self.threshold_text = tk.StringVar(value="Threshold: —")

        ttk.Label(
            details,
            textvariable=self.result_text,
            font=("Segoe UI", 18, "bold"),
        ).pack(anchor="w", pady=(0, 16))
        ttk.Label(
            details, textvariable=self.score_text
        ).pack(anchor="w", pady=4)
        ttk.Label(
            details, textvariable=self.threshold_text
        ).pack(anchor="w", pady=4)
        ttk.Label(
            details,
            text="Decision: score >= threshold → defective",
            wraplength=400,
        ).pack(anchor="w", pady=(12, 4))

        ttk.Label(
            frame,
            text=(
                "Input: 64x64 patch, RGB, float32 / 255. "
                "The preview is enlarged for display only."
            ),
            wraplength=740,
        ).pack(anchor="w", pady=(20, 8))

        ttk.Label(
            frame,
            text=(
                "Academic baseline: defects may be missed. "
                "The sigmoid score is not a calibrated probability."
            ),
            wraplength=740,
        ).pack(anchor="w")

    def load_model(self):
        try:
            self.inspector = FabricInspector()
        except Exception as exc:
            self.model_status.set("Model unavailable. Inspection disabled.")
            messagebox.showerror(
                "Model loading error", str(exc), parent=self.root
            )
            return

        self.model_status.set(
            f"Model ready | CPU | Epoch {self.inspector.epoch} | "
            "Checkpoint SHA-256 verified"
        )
        self.threshold_text.set(
            f"Threshold: {self.inspector.threshold:.2f}"
        )
        self.load_button.configure(state="normal")

    def clear_result(self):
        self.preview.configure(image="", text="64 x 64 image preview")
        self.preview_photo = None
        self.result_text.set("Prediction: —")
        self.score_text.set("Defect score (sigmoid): —")

    def inspect_image(self):
        dataset_dir = ROOT / "data" / "raw"
        path = filedialog.askopenfilename(
            parent=self.root,
            title="Select a 64x64 fabric patch",
            initialdir=str(dataset_dir if dataset_dir.exists() else ROOT),
            filetypes=[
                ("Image files", "*.png *.jpg *.jpeg *.bmp *.tif *.tiff"),
                ("All files", "*.*"),
            ],
        )
        if not path:
            return

        self.clear_result()
        self.file_text.set(f"File: {Path(path).name}")

        try:
            result = self.inspector.predict(path)
            preview = result["image"].resize(
                (256, 256), Image.Resampling.NEAREST
            )
            self.preview_photo = ImageTk.PhotoImage(
                preview, master=self.root
            )
            self.preview.configure(image=self.preview_photo, text="")

            label = "DEFECTIVE" if result["label"] else "NORMAL"
            self.result_text.set(f"Prediction: {label}")
            self.score_text.set(
                f"Defect score (sigmoid): {result['score']:.6f}"
            )
        except Exception as exc:
            self.clear_result()
            self.file_text.set(f"Could not inspect: {Path(path).name}")
            messagebox.showerror(
                "Inspection error", str(exc), parent=self.root
            )


def main():
    root = tk.Tk()
    FabricApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()