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
        "actuator": "#8a99ad",
        "reject_bg": "#fee2e2",
        "reject_text": "#991b1b",
        "true": "#166534",
        "cyan": "#0e7490",
        "green": "#15803d",
        "red": "#b91c1c",
        "amber": "#b45309",
        "panel_alt": "#f1f5f9",
        "tint_info": "#e0f2fe", "tint_warning": "#fef3c7",
        "tint_fault": "#fee2e2", "tint_green": "#dcfce7",
        "tint_amber": "#fef3c7", "tint_blue": "#dbeafe",
        "tint_red": "#fee2e2",
    },
    "Dark": {
        "background": "#0a0e13",
        "surface": "#111821",
        "text": "#e6edf3",
        "muted": "#8b98a9",
        "border": "#232d3a",
        "button": "#222b36",
        "hover": "#2d3846",
        "accent": "#2563eb",
        "accent_hover": "#1d4ed8",
        "disabled": "#6b7788",
        "canvas": "#0b1118",
        "belt": "#26303c",
        "actuator": "#5b6879",
        "reject_bg": "#3b1d26",
        "reject_text": "#fda4af",
        "true": "#86efac",
        "cyan": "#22d3ee",
        "green": "#22c55e",
        "red": "#ef4444",
        "amber": "#f59e0b",
        "panel_alt": "#1b232d",
        "tint_info": "#0f1f2b", "tint_warning": "#2a2110",
        "tint_fault": "#2d151b", "tint_green": "#0f2a1a",
        "tint_amber": "#2a1c0a", "tint_blue": "#0c2234",
        "tint_red": "#3a1216",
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

        # Industrial dashboard styles.
        success = "#15803d" if name == "Light" else "#4ade80"
        danger = "#b91c1c" if name == "Light" else "#fb7185"

        s.configure("Dashboard.TFrame", background=p["background"])
        s.configure(
            "Panel.TFrame",
            background=p["surface"],
            borderwidth=1,
            relief="solid",
            bordercolor=p["border"],
        )

        for style, foreground, font in [
            ("Panel.TLabel", p["text"], ("Segoe UI", 11)),
            ("PanelMuted.TLabel", p["muted"], ("Segoe UI", 10)),
            ("PanelCaption.TLabel", p["muted"], ("Segoe UI", 9, "bold")),
            ("ProcessTitle.TLabel", p["text"], ("Segoe UI", 20, "bold")),
            ("MetricValue.TLabel", p["text"], ("Consolas", 26, "bold")),
            ("SuccessValue.TLabel", success, ("Consolas", 26, "bold")),
            ("DangerValue.TLabel", danger, ("Consolas", 26, "bold")),
            ("SignalOn.TLabel", success, ("Consolas", 11, "bold")),
            ("SignalOff.TLabel", p["muted"], ("Consolas", 11)),
            ("Alarm.TLabel", danger, ("Segoe UI", 10, "bold")),
        ]:
            s.configure(
                style, background=p["surface"],
                foreground=foreground, font=font,
            )

        s.configure(
            "DashboardTitle.TLabel",
            background=p["background"],
            foreground=p["text"],
            font=("Segoe UI", 14, "bold"),
        )
        s.configure(
            "DashboardFoot.TLabel",
            background=p["background"],
            foreground=p["muted"],
            font=("Segoe UI", 9),
        )
        s.configure(
            "Status.TLabel",
            background=p["button"],
            foreground=p["text"],
            font=("Consolas", 10, "bold"),
        )
        s.configure(
            "FaultStatus.TLabel",
            background=p["reject_bg"],
            foreground=p["reject_text"],
            font=("Consolas", 10, "bold"),
        )

        for style, normal, hover in [
            ("Start.TButton", "#166534", "#15803d"),
            ("Stop.TButton", "#92400e", "#b45309"),
        ]:
            s.configure(style, background=normal, foreground="#ffffff")
            s.map(
                style,
                background=[
                    ("disabled", p["button"]),
                    ("pressed", hover),
                    ("active", hover),
                ],
                foreground=[
                    ("disabled", p["disabled"]),
                    ("!disabled", "#ffffff"),
                ],
            )

        s.configure(
            "Emergency.TCheckbutton",
            foreground=danger,
            font=("Segoe UI", 10, "bold"),
        )
        s.map(
            "Emergency.TCheckbutton",
            foreground=[("!disabled", danger)],
        )

        s.configure(
            "Line.Horizontal.TProgressbar",
            background=p["accent"],
            troughcolor=p["button"],
            bordercolor=p["border"],
            lightcolor=p["accent"],
            darkcolor=p["accent"],
            thickness=18,
        )

        self._apply_dashboard_extras(name, p)

    def _apply_dashboard_extras(self, name, p):
        """Styles used by the integrated Main panel."""
        s = self.style
        light = name == "Light"
        mono = "Consolas"
        sans = "Segoe UI"

        for style, foreground, font in [
            ("CardValue.TLabel", p["text"], (mono, 20, "bold")),
            ("CardGreen.TLabel", p["green"], (mono, 20, "bold")),
            ("CardRed.TLabel", p["red"], (mono, 20, "bold")),
            ("CardAmber.TLabel", p["amber"], (mono, 20, "bold")),
            ("Verdict.TLabel", p["muted"], (sans, 22, "bold")),
            ("VerdictNormal.TLabel", p["green"], (sans, 22, "bold")),
            ("VerdictDefective.TLabel", p["red"], (sans, 22, "bold")),
            ("Mono.TLabel", p["text"], (mono, 10)),
            ("MonoMuted.TLabel", p["muted"], (mono, 9)),
            ("MonoStrong.TLabel", p["text"], (mono, 15, "bold")),
            ("SignalName.TLabel", p["text"], (sans, 9)),
            ("SigOn.TLabel", p["green"], (mono, 10, "bold")),
            ("SigOff.TLabel", p["muted"], (mono, 10)),
            ("SigFault.TLabel", p["red"], (mono, 10, "bold")),
            ("OutcomeAccepted.TLabel", p["green"], (mono, 10, "bold")),
            ("OutcomeRejected.TLabel", p["red"], (mono, 10, "bold")),
            ("OutcomeNeutral.TLabel", p["amber"], (mono, 10, "bold")),
        ]:
            s.configure(
                style, background=p["surface"], foreground=foreground,
                font=font,
            )

        s.configure(
            "AlarmBanner.TLabel",
            background=p["reject_bg"], foreground=p["reject_text"],
            font=(sans, 10, "bold"), padding=(10, 8),
        )
        s.configure(
            "AlarmOk.TLabel",
            background=p["panel_alt"], foreground=p["muted"],
            font=(sans, 10), padding=(10, 8),
        )
        s.configure(
            "DashboardTitle.TLabel",
            background=p["background"], foreground=p["text"],
            font=(sans, 11, "bold"),
        )
        s.configure(
            "DashboardFoot.TLabel",
            background=p["background"], foreground=p["muted"],
            font=(sans, 8),
        )
        s.configure(
            "Chip.TLabel",
            background=p["button"], foreground=p["text"],
            font=(mono, 9), padding=(8, 4),
        )
        s.configure(
            "DashboardMuted.TLabel",
            background=p["background"], foreground=p["muted"],
            font=(mono, 9),
        )
        s.configure(
            "StatusRun.TLabel",
            background="#dcfce7" if light else "#14532d",
            foreground=p["green"] if light else "#86efac",
            font=(mono, 10, "bold"),
        )
        s.configure(
            "StatusWarn.TLabel",
            background="#fef3c7" if light else "#78350f",
            foreground=p["amber"] if light else "#fcd34d",
            font=(mono, 10, "bold"),
        )

        # Outlined operator buttons: dark tint fill, coloured border.
        for style, color, tint in [
            ("OpStart.TButton", p["green"], p["tint_green"]),
            ("OpStop.TButton", p["amber"], p["tint_amber"]),
            ("OpReset.TButton", p["cyan"], p["tint_blue"]),
            ("OpNeutral.TButton", p["text"], p["panel_alt"]),
        ]:
            border = p["border"] if style == "OpNeutral.TButton" else color
            s.configure(
                style, background=tint, foreground=color,
                bordercolor=border, lightcolor=border, darkcolor=border,
                borderwidth=1, relief="solid", focuscolor=tint,
                font=(sans, 9, "bold"), padding=(6, 8),
            )
            s.map(
                style,
                background=[("active", p["hover"]), ("disabled", tint)],
                foreground=[("disabled", p["disabled"])],
            )

        # Emergency toggle button: full width, always red.
        s.configure(
            "Emergency.Toolbutton",
            background=p["tint_red"], foreground=p["red"],
            font=(sans, 10, "bold"), padding=(10, 10), anchor="center",
            bordercolor=p["red"], lightcolor=p["red"], darkcolor=p["red"],
            relief="solid", borderwidth=1,
        )
        s.map(
            "Emergency.Toolbutton",
            background=[
                ("selected", p["red"]),
                ("active", p["hover"]),
            ],
            foreground=[("selected", "#ffffff")],
        )

        # Compact tables for the dashboard.
        s.configure("Compact.Treeview", rowheight=22, font=(sans, 9))
        s.configure(
            "Compact.Treeview.Heading",
            font=(sans, 9, "bold"), padding=(6, 4),
        )
