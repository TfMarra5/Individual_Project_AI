"""Rounded panels, neon-style buttons and glow helpers (Tkinter only).

Tk has no alpha channel, so a "glow" is a few concentric outlines whose
colours are blended towards the background.
"""

import tkinter as tk
from tkinter import ttk


def _rgb(color):
    color = color.lstrip("#")
    return tuple(int(color[i:i + 2], 16) for i in (0, 2, 4))


def mix(a, b, t):
    """Blend colour ``a`` towards ``b`` (t=0 gives a, t=1 gives b)."""
    ra, rb = _rgb(a), _rgb(b)
    return "#%02x%02x%02x" % tuple(
        round(x + (y - x) * t) for x, y in zip(ra, rb)
    )


def round_points(x0, y0, x1, y1, r):
    r = max(0, min(r, (x1 - x0) / 2, (y1 - y0) / 2))
    return [
        x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r,
        x1, y1 - r, x1, y1, x1 - r, y1, x0 + r, y1,
        x0, y1, x0, y1 - r, x0, y0 + r, x0, y0,
    ]


def round_rect(canvas, x0, y0, x1, y1, r=8, **kwargs):
    return canvas.create_polygon(
        round_points(x0, y0, x1, y1, r), smooth=True, **kwargs
    )


def glow_round_rect(canvas, x0, y0, x1, y1, r, color, bg, layers=3, **kw):
    """Soft neon halo drawn *outside* the given rectangle."""
    for i in range(layers, 0, -1):
        round_rect(
            canvas, x0 - i, y0 - i, x1 + i, y1 + i, r + i,
            fill="", outline=mix(color, bg, 0.42 + 0.19 * (i - 1)), **kw,
        )


class RoundedFrame(tk.Canvas):
    """A panel with rounded corners. Put children in ``self.body``."""

    def __init__(self, parent, colors, radius=12, pad=10, **kwargs):
        super().__init__(
            parent, highlightthickness=0, borderwidth=0, width=1, height=20,
            **kwargs,
        )
        self.radius = radius
        self.pad = pad
        self.colors = colors
        self.border = None      # explicit border colour, else theme border
        self.glow = None        # glow colour or None
        self.body = ttk.Frame(self)
        self._window = self.create_window(
            pad, pad, window=self.body, anchor="nw"
        )
        self.configure(background=colors["background"])
        self.bind("<Configure>", self._redraw)
        self.body.bind("<Configure>", self._sync)

    def set_colors(self, colors):
        self.colors = colors
        self.border = None
        self.glow = None
        self.configure(background=colors["background"])
        self._redraw()

    def restyle(self, border=None, glow=None):
        if (border, glow) == (self.border, self.glow):
            return
        self.border, self.glow = border, glow
        self._redraw()

    def _sync(self, _event=None):
        needed = self.body.winfo_reqheight() + 2 * self.pad
        if abs(int(self.cget("height")) - needed) > 1:
            self.configure(height=needed)

    def _redraw(self, _event=None):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 20:
            return
        p = self.colors
        self.delete("bg")
        inset = 4 if self.glow else 1
        if self.glow:
            glow_round_rect(
                self, inset, inset, w - inset - 1, h - inset - 1,
                self.radius, self.glow, p["background"], layers=3, tags="bg",
            )
        round_rect(
            self, inset, inset, w - inset - 1, h - inset - 1, self.radius,
            fill=p["surface"], outline=self.border or p["border"],
            tags="bg",
        )
        self.tag_lower("bg")
        self.coords(self._window, self.pad + inset - 1, self.pad + inset - 1)
        self.itemconfigure(
            self._window,
            width=max(1, w - 2 * self.pad - 2 * (inset - 1)),
            height=max(1, h - 2 * self.pad - 2 * (inset - 1)),
        )


KINDS = {
    "green": ("green", "tint_green", "green"),
    "amber": ("amber", "tint_amber", "amber"),
    "cyan": ("cyan", "tint_blue", "cyan"),
    "red": ("red", "tint_red", "red"),
    "neutral": ("text", "panel_alt", "border"),
}


class NeonButton(tk.Canvas):
    """Rounded outlined button with a glow on hover; optional toggle."""

    def __init__(self, parent, text, command, kind, colors,
                 variable=None, height=40):
        super().__init__(
            parent, height=height, width=10, highlightthickness=0,
            borderwidth=0, cursor="hand2",
        )
        self.text = text
        self.command = command
        self.kind = kind
        self.colors = colors
        self.variable = variable
        self.hover = False
        self.pressed = False
        self.bind("<Configure>", lambda _e: self._draw())
        self.bind("<Enter>", lambda _e: self._set(hover=True))
        self.bind("<Leave>", lambda _e: self._set(hover=False, pressed=False))
        self.bind("<ButtonPress-1>", lambda _e: self._set(pressed=True))
        self.bind("<ButtonRelease-1>", self._release)
        if variable is not None:
            variable.trace_add("write", lambda *_a: self._draw())

    def set_text(self, text):
        if text != self.text:
            self.text = text
            self._draw()

    def set_colors(self, colors):
        self.colors = colors
        self._draw()

    def _set(self, **state):
        self.hover = state.get("hover", self.hover)
        self.pressed = state.get("pressed", self.pressed)
        self._draw()

    def _release(self, event):
        was_pressed = self.pressed
        self._set(pressed=False)
        inside = 0 <= event.x <= self.winfo_width() and \
            0 <= event.y <= self.winfo_height()
        if was_pressed and inside:
            if self.variable is not None:
                self.variable.set(not self.variable.get())
            self.command()

    def _draw(self):
        w, h = self.winfo_width(), self.winfo_height()
        if w < 20 or h < 10:
            return
        p = self.colors
        fg_key, tint_key, border_key = KINDS[self.kind]
        fg, tint, border = p[fg_key], p[tint_key], p[border_key]
        bg = p["surface"]
        selected = bool(self.variable.get()) if self.variable else False
        self.configure(background=bg)
        self.delete("all")

        inset = 4
        if selected:
            layers = 3
        elif self.hover or self.pressed:
            layers = 2
        else:
            layers = 0 if self.kind == "neutral" else 1
        if layers:
            glow_round_rect(
                self, inset, inset, w - inset - 1, h - inset - 1, 9,
                border, bg, layers=layers,
            )
        fill = border if selected else (p["hover"] if self.pressed else tint)
        round_rect(
            self, inset, inset, w - inset - 1, h - inset - 1, 9,
            fill=fill, outline=border, width=2 if self.hover else 1,
        )
        self.create_text(
            w / 2, h / 2, text=self.text,
            fill="#ffffff" if selected else fg,
            font=("Segoe UI", 9, "bold"),
        )
