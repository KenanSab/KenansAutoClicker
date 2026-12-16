"""Shared layout primitives: cards, rows, scrolling, control factories.

Every page is built from these, so spacing and alignment stay consistent.
"""

import tkinter as tk
from tkinter import ttk

from .theme import THEMES, TOUCHPAD_SPEED, UI_FONT
from .widgets import ActionButton, Disclosure, IconButton, Panel, Segmented, StaticIcon, Toggle


class UIBase:
    """Layout helpers mixed into the application window."""


    def _make_scrollable(self, parent):
        """Wrap `parent` in a scrolling canvas and remember it for wheel routing."""
        canvas = tk.Canvas(parent, highlightthickness=0, bd=0); self._reg(canvas, "bg")
        sb = ttk.Scrollbar(parent, orient="vertical", command=canvas.yview,
                           style="App.Vertical.TScrollbar")
        inner = tk.Frame(canvas); self._reg(inner, "bg")
        win = canvas.create_window((0, 0), window=inner, anchor="nw")

        def scroll_bounds(first, last):
            sb.set(first, last)
            if float(first) <= 0 and float(last) >= 1:
                sb.place_forget()
            else:
                sb.place(relx=1, y=0, anchor="ne", relheight=1, width=9)

        canvas.configure(yscrollcommand=scroll_bounds)
        canvas.pack(side="left", fill="both", expand=True)

        inner.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind("<Configure>", lambda e: canvas.itemconfig(win, width=e.width))
        parent.canvas = canvas          # show_page() routes the wheel to this
        return inner

    def _scroll_pixels(self, canvas, dy):
        """Scroll by an exact pixel amount, clamped to the content."""
        box = canvas.bbox("all")
        if not box:
            return
        total = box[3] - box[1]
        view = canvas.winfo_height()
        if total <= view:
            return                       # nothing to scroll
        top = canvas.yview()[0] * total + dy
        top = max(0.0, min(float(total - view), top))
        canvas.yview_moveto(top / total)

    def _bind_wheel(self):
        """Route every kind of scroll input to whichever page is visible.

        Three separate things have to be handled:
          * <MouseWheel>     — a real wheel. Windows sends multiples of 120,
                               macOS sends small integers.
          * <Button-4/5>     — how X11 reports a wheel.
          * <TouchpadScroll> — what Tk 8.7+ on macOS sends for a precision
                               trackpad. It does NOT also send <MouseWheel>,
                               so binding only the above leaves every MacBook
                               unable to scroll.
        bind_all is global, so there is one handler routed via active_canvas
        rather than one binding per page (a second page would replace the first).
        """
        def canvas_now(event):
            if isinstance(event.widget, tk.Misc):
                return getattr(event.widget.winfo_toplevel(), "canvas", self.active_canvas)
            return self.active_canvas

        def wheel(event):
            canvas = canvas_now(event)
            if canvas is None:
                return
            num = getattr(event, "num", 0)
            delta = getattr(event, "delta", 0) or 0
            if num == 4:
                step = -3
            elif num == 5:
                step = 3
            elif delta:
                step = (-delta / 120 * 3) if abs(delta) >= 120 else (-delta * 3)
            else:
                return
            step = int(step)
            if step == 0:               # never let rounding swallow a scroll
                step = -1 if (delta or -num) > 0 else 1
            self._scroll_pixels(canvas, step * 22)

        def touchpad(event):
            canvas = canvas_now(event)
            if canvas is None:
                return
            # Tk packs both axes into one int; its own helper unpacks them.
            try:
                dx, dy = self.root.tk.call("::tk::PreciseScrollDeltas", event.delta)
                dy = int(dy)
            except (tk.TclError, ValueError, TypeError):
                return
            if dy:
                self._scroll_pixels(canvas, -dy * TOUCHPAD_SPEED)

        for seq in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind_all(seq, wheel)
        self.root.bind_all("<FocusIn>", self._reveal_focus, add="+")
        try:
            self.root.bind_all("<TouchpadScroll>", touchpad)
        except tk.TclError:
            pass                         # older Tk: wheel bindings cover it


    def _reveal_focus(self, event):
        """Keep tabbed-to controls in view, including expanded options."""
        canvas = self.active_canvas
        widget = event.widget
        if canvas is None or not str(widget).startswith(str(canvas) + "."):
            return
        top = widget.winfo_rooty() - canvas.winfo_rooty()
        bottom = top + widget.winfo_height() - canvas.winfo_height()
        if top < 0 or bottom > 0:
            self._scroll_pixels(canvas, top - 8 if top < 0 else bottom + 8)

    # ---- layout primitives --------------------------------------------- #
    def _panel(self, parent, enabled=None, **kwargs):
        panel = Panel(parent, enabled, **kwargs)
        self._custom.add(panel)
        return panel

    def _card(self, parent, title, toggle_var=None, *, icon=None, tint="accent"):
        """Home arranges its panels in a grid. Other pages stack them."""
        outer = self._panel(parent, toggle_var)
        if toggle_var is None:
            outer.pack(fill="x", padx=21, pady=(16, 0))
        else:
            self.home_cards.append(outer)

        head = tk.Frame(outer)
        head.pack(fill="x", padx=20, pady=(18, 0))
        self._reg(head, "surface")
        if icon:
            glyph = StaticIcon(head, icon, 20, tint, tile=True)
            glyph.pack(side="left", padx=(0, 11))
            self._custom.add(glyph)
        lbl = tk.Label(head, text=title, font=(UI_FONT, 12, "bold"), anchor="w")
        lbl.pack(side="left")
        self._reg(lbl, "title")
        if toggle_var is not None:
            self._toggle(head, toggle_var).pack(side="right")

        body = tk.Frame(outer)
        body.pack(fill="both", expand=True, padx=20, pady=(12, 14))
        self._reg(body, "surface")
        return body

    def _row(self, parent, label, hint=None):
        """One setting line: label (+optional hint) on the left, controls right."""
        r = tk.Frame(parent)
        r.pack(fill="x", pady=5, expand=True)
        self._reg(r, "surface")
        ctrl = tk.Frame(r)
        self._reg(ctrl, "surface")
        lf = tk.Frame(r)
        self._reg(lf, "surface")
        label_widget = tk.Label(lf, text=label, font=(UI_FONT, 10), anchor="w")
        label_widget.pack(anchor="w")
        self._reg(label_widget, "label")
        if hint:
            help_text = tk.Label(lf, text=hint, font=(UI_FONT, 9), anchor="w",
                                 justify="left", wraplength=180)
            help_text.pack(anchor="w")
            self._reg(help_text, "faint")

        def arrange(event):
            available = event.width - ctrl.winfo_reqwidth() - 8
            stacked = available < label_widget.winfo_reqwidth()
            if hint:
                wrap = max(40, (event.width if stacked else available) - 4)
                if int(help_text.cget("wraplength")) != wrap:
                    help_text.configure(wraplength=wrap)
            if (ctrl.pack_info()["side"] == "top") == stacked:
                return
            ctrl.pack_forget()
            lf.pack_forget()
            if stacked:
                lf.pack(fill="x")
                ctrl.pack(anchor="e", pady=(4, 0))
            else:
                ctrl.pack(side="right")
                lf.pack(side="left", fill="x", expand=True)

        ctrl.pack(side="right")
        lf.pack(side="left", fill="x", expand=True)
        r.bind("<Configure>", arrange)
        ctrl.row = r          # so callers can re-pack the whole line
        return ctrl

    def _right_stack(self, ctrl, widgets):
        """Pack widgets right-aligned, so trailing controls line up across rows."""
        for w in reversed(widgets):
            w.pack(side="right", padx=(6, 0))

    def _sep(self, parent):
        s = tk.Frame(parent, height=1); s.pack(fill="x", pady=9)
        self._reg(s, "border_fill")
        return s

    def _sub(self, parent, text):
        l = tk.Label(parent, text=text.upper(), font=(UI_FONT, 8, "bold"), anchor="w")
        l.pack(anchor="w", pady=(10, 2)); self._reg(l, "faint")

    def _disclosure(self, parent, text, var):
        """A collapsed section. Returns the body to pack rows into."""
        d = Disclosure(parent, text, var)
        d.pack(fill="x", pady=(4, 0))
        d.sync()
        self._custom.add(d)
        return d.body


    # ---- control factories --------------------------------------------- #
    def _toggle(self, parent, var, command=None):
        toggle = Toggle(parent, var, command)
        self._custom.add(toggle)
        return toggle

    def _seg(self, parent, var, options, command=None):
        picker = Segmented(parent, var, options, command)
        self._custom.add(picker)
        return picker

    def _entry(self, parent, var, width):
        panel = self._panel(parent, fill="field", radius=8)
        e = tk.Entry(panel, textvariable=var, width=width, relief="flat", justify="center",
                     font=(UI_FONT, 10), highlightthickness=0, bd=0)
        e.pack(padx=9, pady=7, fill="x", expand=True)
        e.bind("<FocusIn>", panel.focus_changed)
        e.bind("<FocusOut>", panel.focus_changed)
        panel.bind("<Button-1>", lambda event: e.focus_set())
        self._reg(e, "field")
        return panel

    def _unit(self, parent, var):
        return self._seg(parent, var, ["ms", "sec", "min"])

    def _unit_label(self, parent, text):
        l = tk.Label(parent, text=text, font=(UI_FONT, 9)); self._reg(l, "muted"); return l

    def _pm(self, parent):
        """The '±' prefix. Left unpacked so callers control placement."""
        l = tk.Label(parent, text="±", font=(UI_FONT, 10))
        self._reg(l, "muted"); return l

    def _icon_pill(self, parent, text, command, *, record=False):
        button = ActionButton(parent, text, command, record=record)
        self._custom.add(button)
        return button

    # ---- theming -------------------------------------------------------- #
    def _reg(self, widget, role):
        self._themed[widget] = role

    def _forget_widget(self, event):
        # Rebuilding search results or closing a preview destroys Tk widgets
        # before Python necessarily releases its last reference to them.
        self._themed.pop(event.widget, None)
        self._custom.discard(event.widget)

    def apply_theme(self):
        C = self.C
        self.root.configure(bg=C["bg"])
        roles = self._roles(C)
        for w, role in self._themed.items():
            w.configure(**roles[role])
        for w in self._custom:
            if isinstance(w, IconButton):
                w.refresh_theme(C, is_dark=self.theme_name == "dark")
            else:
                w.refresh_theme(C)
        # a flat, arrow-less scrollbar that blends into the page
        self.style.configure("App.Vertical.TScrollbar", troughcolor=C["bg"],
                             background=C["track"], bordercolor=C["bg"],
                             darkcolor=C["track"], lightcolor=C["track"],
                             relief="flat", borderwidth=0, arrowsize=8, width=8)
        self.style.map("App.Vertical.TScrollbar",
                       background=[("active", C["faint"]), ("!active", C["track"])])
        self._refresh_running_ui()

    @staticmethod
    def _roles(C):
        return {
            "bg": dict(bg=C["bg"]),
            "surface": dict(bg=C["surface"]),
            "border_fill": dict(bg=C["border"]),
            "title": dict(bg=C["surface"], fg=C["text"]),
            "label": dict(bg=C["surface"], fg=C["text"]),
            "muted": dict(bg=C["surface"], fg=C["muted"]),
            "faint": dict(bg=C["surface"], fg=C["faint"]),
            "field_bg": dict(bg=C["field"]),
            "field": dict(bg=C["field"], fg=C["text"], insertbackground=C["text"],
                          highlightbackground=C["border"], highlightcolor=C["accent"],
                          disabledbackground=C["surface2"]),
            "chip": dict(bg=C["accent_soft"], fg=C["selected"]),
            "warn_box": dict(bg=C["warn_bg"], highlightbackground=C["warn_border"],
                             highlightcolor=C["warn_border"]),
            "warn_text": dict(bg=C["warn_bg"], fg=C["warn_fg"]),
        }

    def toggle_theme(self):
        self.theme_name = "light" if self.theme_name == "dark" else "dark"
        self.C = THEMES[self.theme_name]
        self.apply_theme()

    def show_page(self, name):
        for p in self.pages.values():
            p.pack_forget()
        page = self.pages[name]
        page.pack(fill="both", expand=True)
        self.active_canvas = getattr(page, "canvas", None)
        for b, which in ((self.home_btn, "home"),
                         (self.presets_btn, "presets"),
                         (self.settings_btn, "settings")):
            b.active = (which == name)
            b.draw()

    def _apply_always_top(self):
        try:
            self.root.attributes("-topmost", bool(self.vars["always_top"].get()))
        except tk.TclError:
            pass

    def _sync_flags(self):
        self._hold_mode = self.vars["activation"].get() == "Hold"
        self._separate = bool(self.vars["separate_hotkeys"].get())
