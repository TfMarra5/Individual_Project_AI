from tkinter import ttk


PALETTES = {
    "Light": {
        "background": "#eef2f6",
        "surface": "#ffffff",
        "text": "#172033",
        "muted": "#526176",
        "border": "#cbd5e1",
        "button": "#e8eef5",
        "hover": "#d8e3f0",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "disabled": "#94a3b8",
        "canvas": "#f4f7fb",
        "belt": "#d5dfeb",
        "actuator": "#526176",
        "reject_bg": "#fee2e2",
        "reject_text": "#991b1b",
        "true": "#166534",
    },
    "Dark": {
        "background": "#0f172a",
        "surface": "#182235",
        "text": "#e5edf8",
        "muted": "#a7b6cc",
        "border": "#40516b",
        "button": "#29384f",
        "hover": "#354965",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "disabled": "#77869c",
        "canvas": "#111c2e",
        "belt": "#31445e",
        "actuator": "#a7b6cc",
        "reject_bg": "#4c2532",
        "reject_text": "#fda4af",
        "true": "#86efac",
    },
}


class ThemeManager:
    def __init__(self, root):
        self.root = root
        self.style = ttk.Style(root)
        # Clam allows consistent custom colours on Windows.
        self.style.theme_use("clam")
        self.colors = PALETTES["Light"]

    def apply(self, name):
        p = PALETTES[name]
        self.colors = p
        s = self.style

        self.root.configure(background=p["background"])
        s.configure(
            ".",
            font=("Segoe UI", 10),
            background=p["surface"],
            foreground=p["text"],
        )
        s.configure("TFrame", background=p["surface"])
        s.configure("Header.TFrame", background=p["background"])
        s.configure(
            "Header.TLabel",
            background=p["background"],
            foreground=p["text"],
        )
        s.configure(
            "Subtitle.TLabel",
            background=p["background"],
            foreground=p["muted"],
        )
        s.configure("TLabel", background=p["surface"], foreground=p["text"])

        s.configure(
            "TButton",
            padding=(12, 8),
            background=p["button"],
            foreground=p["text"],
            bordercolor=p["border"],
            lightcolor=p["button"],
            darkcolor=p["button"],
            relief="flat",
        )
        s.map(
            "TButton",
            background=[
                ("disabled", p["surface"]),
                ("pressed", p["border"]),
                ("active", p["hover"]),
            ],
            foreground=[("disabled", p["disabled"])],
        )
        s.configure(
            "Accent.TButton",
            background=p["accent"],
            foreground="#ffffff",
        )
        s.map(
            "Accent.TButton",
            background=[
                ("disabled", p["button"]),
                ("pressed", p["accent_hover"]),
                ("active", p["accent_hover"]),
            ],
            foreground=[
                ("disabled", p["disabled"]),
                ("!disabled", "#ffffff"),
            ],
        )

        s.configure(
            "TCheckbutton",
            padding=(0, 5),
            background=p["surface"],
            foreground=p["text"],
            indicatorbackground=p["button"],
            indicatorforeground=p["text"],
        )
        s.map(
            "TCheckbutton",
            background=[("active", p["surface"])],
            foreground=[("disabled", p["disabled"])],
            indicatorbackground=[
                ("selected", p["accent"]),
                ("active", p["hover"]),
            ],
        )

        s.configure(
            "TNotebook",
            background=p["background"],
            borderwidth=0,
            tabmargins=(0, 0, 0, 8),
        )
        s.configure(
            "TNotebook.Tab",
            padding=(16, 10),
            background=p["button"],
            foreground=p["muted"],
        )
        s.map(
            "TNotebook.Tab",
            background=[
                ("selected", p["surface"]),
                ("active", p["hover"]),
            ],
            foreground=[
                ("selected", p["text"]),
                ("active", p["text"]),
            ],
        )

        s.configure(
            "Treeview",
            background=p["surface"],
            fieldbackground=p["surface"],
            foreground=p["text"],
            bordercolor=p["border"],
            rowheight=30,
        )
        s.map(
            "Treeview",
            background=[("selected", p["accent"])],
            foreground=[("selected", "#ffffff")],
        )
        s.configure(
            "Treeview.Heading",
            font=("Segoe UI", 10, "bold"),
            background=p["button"],
            foreground=p["text"],
            padding=(10, 8),
            relief="flat",
        )
        s.map(
            "Treeview.Heading",
            background=[("active", p["hover"])],
        )

        s.configure(
            "TCombobox",
            padding=6,
            fieldbackground=p["surface"],
            background=p["button"],
            foreground=p["text"],
            arrowcolor=p["text"],
            bordercolor=p["border"],
        )
        s.map(
            "TCombobox",
            fieldbackground=[("readonly", p["surface"])],
            foreground=[("readonly", p["text"])],
            selectbackground=[("readonly", p["surface"])],
            selectforeground=[("readonly", p["text"])],
        )
        self.root.option_add("*TCombobox*Listbox.background", p["surface"])
        self.root.option_add("*TCombobox*Listbox.foreground", p["text"])
        self.root.option_add("*TCombobox*Listbox.selectBackground", p["accent"])
        self.root.option_add("*TCombobox*Listbox.selectForeground", "#ffffff")

        for orientation in ("Vertical", "Horizontal"):
            s.configure(
                f"{orientation}.TScrollbar",
                background=p["button"],
                troughcolor=p["surface"],
                arrowcolor=p["text"],
                bordercolor=p["surface"],
            )
            s.map(
                f"{orientation}.TScrollbar",
                background=[("active", p["hover"])],
            )

        s.configure("TSeparator", background=p["border"])