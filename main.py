import tkinter as tk
from tkinter import ttk


def main():
    root = tk.Tk()
    root.title("Fabric Inspection — Individual Project AI")
    root.geometry("1000x650")
    root.minsize(800, 500)

    ttk.Label(
        root, text="Fabric Inspection", font=("Segoe UI", 24, "bold")
    ).pack(anchor="w", padx=24, pady=(20, 4))
    ttk.Label(
        root, text="Initial interface — AI model and PLC simulation not yet connected"
    ).pack(anchor="w", padx=24, pady=(0, 20))

    notebook = ttk.Notebook(root)
    notebook.pack(fill="both", expand=True, padx=24, pady=(0, 24))
    screens = {
        "Main": "Production overview and start/stop controls will appear here.",
        "Inspection": "Fabric images and model predictions will appear here.",
        "Sorting": "The conveyor and reject actuator simulation will appear here.",
        "Statistics": "Production counts and inspection history will appear here.",
        "PLC Simulation": "Simulated sensor inputs and actuator outputs will appear here.",
    }
    for title, description in screens.items():
        frame = ttk.Frame(notebook, padding=24)
        notebook.add(frame, text=title)
        ttk.Label(frame, text=title, font=("Segoe UI", 18, "bold")).pack(anchor="w")
        ttk.Label(frame, text=description, wraplength=700).pack(anchor="w", pady=16)

    root.mainloop()


if __name__ == "__main__":
    main()
