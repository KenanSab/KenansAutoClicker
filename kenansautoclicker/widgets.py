"""Theme-aware controls shared by all three pages."""

import tkinter as tk
from tkinter import font

from .icons import draw_icon
from .theme import THEMES, UI_FONT


def rounded(canvas, x, y, width, height, radius, fill, outline=""):
    """A rounded Tk canvas rectangle, with straight sides between the corners."""
    right, bottom = x + width, y + height
    r = min(radius, width / 2, height / 2)
    # Each quarter turn is one cubic Bezier. Tk's raw spline mode keeps
    # the line segments straight even for tiny shapes like a switch thumb.
    d = 0.552285 * r
    canvas.create_polygon(
        x + r, y, x + r, y, right - r, y, right - r, y,
        right - r + d, y, right, y + r - d, right, y + r,
        right, y + r, right, bottom - r, right, bottom - r,
        right, bottom - r + d, right - r + d, bottom, right - r, bottom,
        right - r, bottom, x + r, bottom, x + r, bottom,
        x + r - d, bottom, x, bottom - r + d, x, bottom - r,
        x, bottom - r, x, y + r, x, y + r,
        x, y + r - d, x + r - d, y, x + r, y,
        smooth="raw", splinesteps=8, fill=fill, outline=outline)



class Panel(tk.Canvas):
    """Rounded background sized by its children. Optionally highlights enabled tools."""

    def __init__(self, parent, enabled=None, fill="surface", radius=14):
        super().__init__(parent, width=1, height=1, highlightthickness=0, bd=0)
        self.C = THEMES["dark"]
        self.enabled = enabled
        self.fill = fill
        self.radius = radius
        self.focused = False
        self.bind("<Configure>", self.draw)
        if enabled is not None:
            enabled.trace_add("write", self.draw)

    def draw(self, *_):
        self.delete("all")
        color = "border"
        if self.focused:
            color = "accent"
        elif self.enabled is not None and self.enabled.get():
            color = "outline"
        rounded(self, 1, 1, self.winfo_width() - 2, self.winfo_height() - 2,
                self.radius, self.C[self.fill], self.C[color])

    def focus_changed(self, event):
        self.focused = event.type == tk.EventType.FocusIn
        self.draw()

    def refresh_theme(self, C):
        self.C = C
        self.configure(bg=self.master.cget("bg"))
        self.draw()


class Control(tk.Canvas):
    """A focusable control with the same pointer and keyboard activation."""

    def __init__(self, parent, width, height, command):
        super().__init__(parent, width=width, height=height, highlightthickness=0,
                         bd=0, cursor="hand2", takefocus=True)
        self.command = command
        self.C = THEMES["dark"]
        self.hover = False
        self.focused = False
        self.bind("<Button-1>", self._click)
        self.bind("<Return>", self._activate)
        self.bind("<space>", self._activate)
        self.bind("<Enter>", self._state)
        self.bind("<Leave>", self._state)
        self.bind("<FocusIn>", self._state)
        self.bind("<FocusOut>", self._state)
        self.bind("<Configure>", self._state)

    def _activate(self, event):
        self._click(event)
        return "break"

    def _click(self, event=None):
        if self.command:
            self.command()

    def _state(self, event):
        if event.type in (tk.EventType.Enter, tk.EventType.Leave):
            self.hover = event.type == tk.EventType.Enter
        if event.type in (tk.EventType.FocusIn, tk.EventType.FocusOut):
            self.focused = event.type == tk.EventType.FocusIn
        self.draw()

    def refresh_theme(self, C):
        self.C = C
        self.configure(bg=self.master.cget("bg"))
        self.draw()

    @property
    def ring(self):
        return self.C["accent"] if self.focused else ""


class Toggle(Control):
    """A pill switch bound to a BooleanVar."""

    def __init__(self, parent, variable, command=None):
        super().__init__(parent, 44, 26, command)
        self.var = variable
        self.var.trace_add("write", lambda *_: self.draw())

    def _click(self, event=None):
        self.var.set(not self.var.get())
        super()._click(event)

    def draw(self):
        self.delete("all")
        on = self.var.get()
        if self.focused:
            rounded(self, 1, 1, 42, 24, 12, "", self.ring)
        track = self.C["primary" if on else "track"]
        rounded(self, 3, 3, 38, 20, 10, track)
        x = 31 if on else 13
        self.create_oval(x - 7, 6, x + 7, 20, fill="#ffffff", outline="")


class IconButton(Control):
    """Navigation tabs collapse to icons on compact windows."""

    def __init__(self, parent, kind, command):
        self.kind = kind
        self.label = "" if kind == "theme" else kind.title()
        self.active = False
        self.theme_is_dark = True
        self.font = font.Font(family=UI_FONT, size=10, weight="bold")
        self.full_width = 36 if not self.label else 50 + self.font.measure(self.label)
        super().__init__(parent, self.full_width, 36, command)

    def draw(self):
        self.delete("all")
        C = self.C
        width = self.winfo_width()
        if self.active or self.hover or self.focused:
            fill = C["accent_soft"] if self.active else C["surface2"]
            rounded(self, 1, 1, width - 2, 34, 9, fill, self.ring)
        fg = C["selected"] if self.active else C["text" if self.hover else "muted"]
        icon = {"home": "house", "settings": "settings", "presets": "layers",
                "theme": "sun" if self.theme_is_dark else "moon"}[self.kind]
        show_label = self.label and width >= self.full_width
        draw_icon(self, icon, 18, fg, x=12 if show_label else 9, y=9)
        if show_label:
            self.create_text(37, 18, text=self.label, anchor="w", font=self.font, fill=fg)

    def refresh_theme(self, C, is_dark=True):
        self.theme_is_dark = is_dark
        super().refresh_theme(C)


class ActionButton(Control):
    """A text button with an optional shortcut or record indicator."""

    def __init__(self, parent, text, command, *, primary=False, record=False):
        self.primary = primary
        self.record = record
        self.font = font.Font(family=UI_FONT, size=11 if primary else 9, weight="bold")
        self.shortcut_font = font.Font(family=UI_FONT, size=9, weight="bold")
        super().__init__(parent, 1, max(self.font.metrics("linespace") + 12,
                                        48 if primary else 32), command)
        self.set_text(text)

    def set_text(self, text, shortcut="", danger=False):
        self.text = text
        self.shortcut = shortcut
        self.danger = danger
        width = self.font.measure(text) + 24
        if self.record:
            width += 16
        if self.primary and shortcut:
            width = max(174, width + self.shortcut_font.measure(shortcut) + 75)
        self.configure(width=width)
        self.draw()

    def draw(self):
        self.delete("all")
        w, h = self.winfo_width(), self.winfo_height()
        C = self.C
        y = h / 2
        if self.primary:
            bg = C["danger" if self.danger else "primary"]
            border = C["text"] if self.focused else C["selected"] if self.hover else ""
            rounded(self, 1, 1, w - 2, h - 2, 10, bg, border)
            if not self.shortcut:
                self.create_text(w / 2, y, text=self.text, font=self.font, fill="white")
                return
            if self.danger:
                rounded(self, 20, y - 6, 12, 12, 3, "white")
            else:
                self.create_polygon(21, y - 7, 21, y + 7, 32, y, fill="white")
            self.create_text(43, y, text=self.text, font=self.font, fill="white", anchor="w")
            key_width = self.shortcut_font.measure(self.shortcut) + 16
            rounded(self, w - key_width - 16, y - 12, key_width, 24, 5, "", "#c5ceff")
            self.create_text(w - 16 - key_width / 2, y, text=self.shortcut,
                             font=self.shortcut_font, fill="white")
        else:
            rounded(self, 1, 1, w - 2, h - 2, 8, C["raised" if self.hover else "surface2"],
                    self.ring)
            if self.record:
                self.create_oval(13, y - 4, 21, y + 4, fill=C["coral"], outline="")
            self.create_text(w / 2 + (8 if self.record else 0), y, text=self.text,
                             font=self.font, fill=C["text"])


class Disclosure(tk.Frame):
    """A collapsible section with a full-width, keyboard-operable header."""

    def __init__(self, parent, text, variable):
        super().__init__(parent)
        self.var = variable
        self.C = THEMES["dark"]
        self.header = tk.Frame(self, cursor="hand2", takefocus=True)
        self.header.pack(fill="x")
        self.arrow = tk.Canvas(self.header, width=16, height=16, highlightthickness=0)
        self.arrow.pack(side="right")
        self.label = tk.Label(self.header, text=text, font=(UI_FONT, 9, "bold"),
                              anchor="w", padx=0, pady=3)
        self.label.pack(side="left")
        self.body = tk.Frame(self)
        for w in (self.header, self.arrow, self.label):
            w.bind("<Button-1>", self._toggle)
        for seq in ("<Return>", "<space>"):
            self.header.bind(seq, self._toggle)
        for seq in ("<FocusIn>", "<FocusOut>", "<Enter>", "<Leave>"):
            self.header.bind(seq, self.draw)
        self.var.trace_add("write", lambda *_: self.sync())

    def _toggle(self, _e=None):
        self.var.set(not self.var.get())

    def sync(self):
        if self.var.get():
            self.body.pack(fill="x", pady=(8, 0))
        else:
            self.body.pack_forget()
        self.draw()

    def draw(self, event=None):
        self.arrow.delete("all")
        hover = event and event.type == tk.EventType.Enter
        focus = self.header.focus_get() == self.header
        color = self.C["selected" if hover or focus else "muted"]
        self.label.configure(fg=color, underline=0 if focus else -1)
        draw_icon(self.arrow, "chevron-down" if self.var.get() else "chevron-right",
                  16, color, stroke=2.3)

    def refresh_theme(self, C):
        self.C = C
        for w in (self, self.header, self.body, self.label, self.arrow):
            w.configure(bg=C["surface"])
        self.draw()


class Segmented(Control):
    """One tab stop per group. Arrow keys move the selection."""

    def __init__(self, parent, variable, options, command=None):
        self.var = variable
        self.options = list(options)
        self.font = font.Font(family=UI_FONT, size=9, weight="bold")
        self.arrows = self.options == ["Up", "Down"]
        self.widths = [max(46, self.font.measure(o) + 22) for o in self.options]
        if len(self.options) <= 3:
            width = max(self.widths) + (18 if self.arrows else 0)
            if "ms" not in options:
                width = max(width, 70 if len(options) == 3 else 86)
            self.widths = [width] * len(options)
        super().__init__(parent, sum(self.widths) + 6,
                         max(34, self.font.metrics("linespace") + 16), command)
        self.var.trace_add("write", lambda *_: self.draw())
        self.bind("<Right>", lambda e: self._step(1))
        self.bind("<Left>", lambda e: self._step(-1))

    def _step(self, step):
        current = self.var.get()
        index = self.options.index(current) if current in self.options else 0
        self._pick(self.options[(index + step) % len(self.options)])

    def _click(self, event):
        if event.type == tk.EventType.KeyPress:
            self._step(1)
            return
        x = 3
        for option, width in zip(self.options, self.widths):
            x += width
            if event.x < x:
                self._pick(option)
                break

    def _pick(self, opt):
        self.var.set(opt)
        if self.command:
            self.command()

    def draw(self):
        self.delete("all")
        C = self.C
        h = self.winfo_height()
        rounded(self, 1, 1, self.winfo_width() - 2, h - 2, 8, C["field"],
                self.ring or C["border"])
        x = 3
        for opt, width in zip(self.options, self.widths):
            selected = opt == self.var.get()
            if selected:
                rounded(self, x, 3, width, h - 6, 6, C["accent_soft"])
            fg = C["selected" if selected else "muted"]
            if self.arrows:
                draw_icon(self, opt.lower(), 15, fg, x=x + 8, y=(h - 15) / 2)
            self.create_text(x + width / 2 + (8 if self.arrows else 0), h / 2,
                             text=opt, font=self.font, fill=fg)
            x += width


class StaticIcon(tk.Canvas):
    """A non-interactive icon, optionally on a tinted tile."""

    def __init__(self, parent, name, size=16, role="muted", tile=False):
        side = size + 16 if tile else size
        super().__init__(parent, width=side, height=side, highlightthickness=0, bd=0)
        self.name = name
        self.size = size
        self.role = role
        self.tile = tile

    def refresh_theme(self, C):
        self.configure(bg=self.master.cget("bg"))
        self.delete("all")
        pad = 8 if self.tile else 0
        if self.tile:
            rounded(self, 0, 0, self.size + 16, self.size + 16, 10, C[self.role + "_soft"])
        draw_icon(self, self.name, self.size, C[self.role], x=pad, y=pad)
