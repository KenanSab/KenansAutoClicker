"""The Presets page: browse, preview, apply, export and share setups.

A preset only ever describes *how clicking and typing behave*. Applying one
shows exactly what will change first, and can never alter your hotkeys, theme
or window preferences — see `presets.PRESET_ALLOWED_KEYS`.
"""

import threading
import tkinter as tk
from tkinter import filedialog, messagebox

from . import cloud
from .presets import (BUILTIN_PRESETS, RISK_NOTE, clean_preset,
                      export_preset, fetch_community, load_local_presets,
                      save_local_preset)
from .theme import UI_FONT
from .widgets import ActionButton, StaticIcon


class PresetsPage:
    """Builds the Presets page and the preview dialog."""

    # ---- page ----------------------------------------------------------- #
    def _build_presets(self):
        page = tk.Frame(self.container)
        self._reg(page, "bg")
        body = self._make_scrollable(page)
        panel = self._panel(body)
        panel.pack(fill="x", padx=21, pady=(16, 0))
        card = tk.Frame(panel)
        card.pack(fill="x", padx=20, pady=16)
        self._reg(card, "surface")

        head = tk.Frame(card)
        head.pack(fill="x")
        self._reg(head, "surface")
        title = tk.Label(head, text="Presets", font=(UI_FONT, 13, "bold"))
        title.pack(side="left")
        self._reg(title, "title")
        self._icon_pill(head, "Import file", self._import_preset).pack(side="right")
        self._icon_pill(head, "Save current as preset", self._export_current).pack(
            side="right", padx=8)

        filters = tk.Frame(card)
        filters.pack(fill="x", pady=13)
        self._reg(filters, "surface")
        search = self._field_search(filters)
        categories = self._seg(filters, self.vars["preset_filter"],
                               ["All", "Accessibility", "Productivity", "Testing", "Mine"])
        filters.grid_columnconfigure(0, weight=1)
        search.grid(row=0, column=0, sticky="ew")

        def arrange_filters(event):
            if event.width >= categories.winfo_reqwidth() + 240:
                categories.grid(row=0, column=1, padx=(12, 0), pady=0)
            else:
                categories.grid(row=1, column=0, sticky="w", padx=0, pady=(8, 0))

        filters.bind("<Configure>", arrange_filters)
        community = tk.Frame(card)
        community.pack(fill="x")
        self._reg(community, "surface")
        self.browse_btn = self._icon_pill(community, "Browse community", self._browse_community)
        self.browse_btn.pack(side="left")
        self._seg(community, self.vars["preset_sort"], ["Popular", "Newest"],
                  command=self._browse_community).pack(side="left", padx=8)
        self.preset_status = tk.Label(card, font=(UI_FONT, 9), justify="left", wraplength=436)
        self._reg(self.preset_status, "muted")
        self.preset_list = tk.Frame(body)
        self.preset_list.pack(fill="x", padx=21, pady=(0, 20))
        self._reg(self.preset_list, "bg")
        self.preset_list.bind("<Configure>", self._layout_presets)
        self.community_presets = []
        self.local_presets = load_local_presets()
        self._loading_presets = False
        self._library_error = False
        self.preset_tiles = []
        for field in ("preset_search", "preset_filter"):
            self.vars[field].trace_add("write", lambda *_: self._render_presets())
        self._render_presets()
        return page

    def _field_search(self, parent):
        wrap = self._panel(parent, fill="field", radius=8)
        content = tk.Frame(wrap)
        content.pack(fill="x", padx=10, pady=7)
        self._reg(content, "field_bg")
        ico = StaticIcon(content, "search", 16, role="faint")
        ico.pack(side="left", padx=(0, 8))
        self._custom.add(ico)
        entry = tk.Entry(content, textvariable=self.vars["preset_search"], relief="flat",
                         font=(UI_FONT, 10), highlightthickness=0, bd=0)
        entry.pack(side="left", fill="x", expand=True)
        self._reg(entry, "field")
        entry.bind("<FocusIn>", wrap.focus_changed)
        entry.bind("<FocusOut>", wrap.focus_changed)
        entry.bind("<Escape>", lambda e: self._clear_search())
        return wrap

    def _clear_search(self):
        self.vars["preset_filter"].set("All")
        self.vars["preset_search"].set("")

    def _library_message(self, message):
        self.preset_status.configure(text=message)
        self.preset_status.pack(anchor="w", pady=(10, 0))

    # ---- list rendering -------------------------------------------------- #
    def _all_presets(self):
        out = [dict(p, source="builtin") for p in BUILTIN_PRESETS]
        out += [dict(p, source="mine") for p in self.local_presets]
        out += self.community_presets
        return out

    def _visible_presets(self):
        term = self.vars["preset_search"].get().strip().lower()
        want = self.vars["preset_filter"].get()
        shown = []
        for p in self._all_presets():
            if want == "Mine" and p.get("source") != "mine":
                continue
            if want not in ("All", "Mine") and p.get("category") != want:
                continue
            if term:
                hay = " ".join([p.get("name", ""), p.get("description", ""),
                                p.get("category", ""), p.get("author", ""),
                                " ".join(p.get("tags", []))]).lower()
                if term not in hay:
                    continue
            shown.append(p)
        return shown

    def _render_presets(self):
        shown = self._visible_presets()
        # Avoid recreating all widgets on every keypress and profile restore.
        if shown and shown == getattr(self, "_shown_presets", None):
            return
        self._shown_presets = shown
        for widget in self.preset_list.winfo_children():
            widget.destroy()
        self.preset_tiles = [self._preset_card(p) for p in shown]
        if self.preset_tiles:
            self._layout_presets()
        else:
            self._empty_library()
        self.apply_theme()

    def _layout_presets(self, event=None):
        if not self.preset_tiles:
            return
        width = self.preset_list.winfo_width()
        columns = 2 if width >= self.wide_threshold - 42 else 1
        self.preset_list.grid_columnconfigure(0, weight=1, uniform="presets")
        self.preset_list.grid_columnconfigure(1, weight=columns - 1,
                                              uniform="presets" if columns == 2 else "")
        for i, tile in enumerate(self.preset_tiles):
            row, col = divmod(i, columns)
            tile.grid(row=row, column=col, sticky="nsew", pady=(14, 0),
                      padx=(8 if col else 0, 8 if col < columns - 1 else 0))

    def _empty_library(self):
        term = self.vars["preset_search"].get().strip()
        mine = self.vars["preset_filter"].get() == "Mine"
        if not mine and (self._loading_presets or self._library_error):
            return  # The community status already explains what is happening.
        if mine and not self.local_presets:
            message = "Import a preset file to add it to Mine."
        else:
            message = f"No presets match “{term[:60]}”." if term else "No presets match this filter."
        panel = self._panel(self.preset_list)
        panel.pack(fill="x", pady=(14, 0))
        content = tk.Frame(panel)
        content.pack(pady=21)
        self._reg(content, "surface")
        label = tk.Label(content, text=message, font=(UI_FONT, 10), wraplength=420)
        label.pack()
        self._reg(label, "muted")
        if not (mine and not self.local_presets):
            self._icon_pill(content, "Clear filters", self._clear_search).pack(pady=(8, 0))

    def _preset_card(self, p):
        outer = self._panel(self.preset_list)
        head = tk.Frame(outer)
        head.pack(fill="x", padx=16, pady=(14, 0))
        self._reg(head, "surface")
        self._icon_pill(head, "Preview", lambda: self._preview_preset(p)).pack(side="right")
        name = tk.Label(head, text=p.get("name", "Untitled"), font=(UI_FONT, 11, "bold"),
                        anchor="w", justify="left", wraplength=270)
        name.pack(side="left", fill="x", expand=True)
        self._reg(name, "title")

        desc = tk.Label(outer, text=p.get("description", ""), font=(UI_FONT, 9),
                        anchor="w", justify="left", wraplength=350)
        desc.pack(fill="x", padx=16, pady=(6, 0))
        self._reg(desc, "muted")

        meta = tk.Frame(outer)
        meta.pack(side="bottom", fill="x", padx=16, pady=(12, 14))
        self._reg(meta, "surface")
        badge = tk.Label(meta, text=p.get("category", "Community"), padx=7, pady=2,
                         font=(UI_FONT, 8, "bold"))
        badge.pack(side="left")
        self._reg(badge, "chip")
        if p.get("source") == "community" and p.get("id"):
            self._icon_pill(meta, "Report", lambda: self._report_preset(p)).pack(side="right")
        byline = "Built-in" if p.get("source") == "builtin" else "by " + p.get("author", "unknown")
        installs = p.get("installs")
        if isinstance(installs, int):
            byline += f"  ·  {installs:,} installs"
        by = tk.Label(meta, text=byline, font=(UI_FONT, 9), wraplength=180, justify="left")
        by.pack(side="left", padx=8)
        self._reg(by, "faint")
        if p.get("risky"):
            msg = tk.Label(outer, text=RISK_NOTE, font=(UI_FONT, 9), justify="left",
                           wraplength=320, padx=10, pady=8)
            msg.pack(fill="x", padx=16, pady=(10, 0))
            self._reg(msg, "warn_text")
        return outer

    # ---- preview + apply -------------------------------------------------- #
    #: How each stored value should read in the preview, so the dialog says
    #: "Mouse button: Left -> Right" rather than showing raw variable names.
    FRIENDLY = {
        "mouse_enabled": "Auto clicker", "key_enabled": "Auto key presser",
        "click_action": "Action", "dwell_secs": "Dwell time (s)", "dwell_px": "Dwell radius (px)",
        "scroll_enabled": "Auto scroll", "scroll_dir": "Scroll direction",
        "scroll_val": "Scroll interval", "scroll_unit": "Scroll interval unit",
        "scroll_amount": "Scroll amount", "scroll_rand": "Scroll variation (ms)",
        "click_val": "Click interval", "click_unit": "Click interval unit",
        "click_rand": "Click randomize (ms)", "mouse_button": "Mouse button",
        "click_type": "Click type", "target_mode": "Click at",
        "fixed_x": "Fixed X", "fixed_y": "Fixed Y", "smooth_move": "Move smoothly",
        "jitter_on": "Jitter", "jitter_px": "Jitter (px)",
        "hold_rand_on": "Random hold", "hold_min": "Hold min (ms)",
        "hold_max": "Hold max (ms)", "burst_on": "Burst mode",
        "burst_n": "Burst size", "burst_pause": "Burst pause (s)",
        "key_mode": "Key mode", "key_value": "Key value",
        "key_val_int": "Key interval", "key_unit": "Key interval unit",
        "key_rand": "Key randomize (ms)", "stop_mode": "Stop after",
        "stop_count": "Stop count", "stop_time": "Stop time (s)",
        "countdown": "Countdown (s)",
    }

    @staticmethod
    def _show(val):
        if isinstance(val, bool):
            return "on" if val else "off"
        return str(val) if str(val) != "" else "(empty)"

    def _diff_for(self, preset):
        """What would actually change, as (label, current, new) rows."""
        rows = []
        for key, new in preset.get("settings", {}).items():
            var = self.vars.get(key)
            if var is None:
                continue
            cur = var.get()
            if isinstance(cur, bool):
                new_cast = bool(new) if isinstance(new, bool) else str(new).lower() in ("1", "true", "yes", "on")
            else:
                new_cast = str(new)
            if cur == new_cast:
                continue
            rows.append((self.FRIENDLY.get(key, key), self._show(cur), self._show(new_cast), key, new_cast))
        return rows

    def _preview_preset(self, preset):
        rows = self._diff_for(preset)
        C = self.C
        win = tk.Toplevel(self.root, bg=C["bg"])
        win.title("Preview preset")
        win.transient(self.root)
        width, height = 526, 448
        x = self.root.winfo_rootx() + (self.root.winfo_width() - width) // 2
        y = self.root.winfo_rooty() + (self.root.winfo_height() - height) // 2
        win.geometry(f"{width}x{height}+{max(0, x)}+{max(0, y)}")
        win.minsize(500, 360)
        win.bind("<Escape>", lambda event: win.destroy())

        def apply():
            win.destroy()
            self._apply_preset(rows, preset)

        foot = tk.Frame(win, bg=C["surface"])
        foot.pack(fill="x", side="bottom")
        if rows:
            ok = ActionButton(foot, "Apply preset", apply, primary=True)
            ok.refresh_theme(C)
            ok.pack(side="right", padx=(8, 20), pady=12)
        cancel = ActionButton(foot, "Cancel" if rows else "Close", win.destroy)
        cancel.refresh_theme(C)
        cancel.pack(side="right", padx=(0, 0 if rows else 20), pady=12)
        win.grab_set()
        cancel.focus_set()

        body = self._make_scrollable(win)
        body.configure(bg=C["bg"])
        win.canvas.configure(bg=C["bg"])
        for key, pixels in (("<Down>", 32), ("<Up>", -32),
                            ("<Next>", 220), ("<Prior>", -220)):
            win.bind(key, lambda e, dy=pixels: self._scroll_pixels(win.canvas, dy))

        tk.Label(body, text=preset.get("name", "Preset"), font=(UI_FONT, 14, "bold"),
                 bg=C["bg"], fg=C["text"], justify="left", wraplength=448).pack(
                     anchor="w", padx=20, pady=(16, 2))
        details = ["by " + preset.get("author", "unknown"), *preset.get("tags", [])]
        tk.Label(body, text="  ·  ".join(details), font=(UI_FONT, 9), justify="left",
                 bg=C["bg"], fg=C["faint"], wraplength=448).pack(anchor="w", padx=20)
        if preset.get("risky"):
            tk.Label(body, text=RISK_NOTE, font=(UI_FONT, 9), bg=C["warn_bg"],
                     fg=C["warn_fg"], wraplength=416, justify="left", padx=10, pady=10).pack(
                         fill="x", padx=20, pady=(12, 0))

        if not rows:
            tk.Label(body, text="Your current settings already match this preset.",
                     font=(UI_FONT, 10), bg=C["bg"], fg=C["muted"]).pack(
                         anchor="w", padx=20, pady=24)
            return

        table = tk.Frame(body, bg=C["surface"])
        table.pack(fill="x", padx=20, pady=(16, 8))
        for col, (label, weight) in enumerate((("Setting", 4), ("Current", 3), ("New", 3))):
            table.columnconfigure(col, weight=weight, uniform="changes")
            tk.Label(table, text=label, font=(UI_FONT, 9, "bold"), anchor="w",
                     bg=C["surface2"], fg=C["muted"], padx=12, pady=8).grid(
                         row=0, column=col, sticky="nsew")
        for index, (label, current, new, _, _) in enumerate(rows, 1):
            for col, value in enumerate((label, current, new)):
                color = ("text", "muted", "selected")[col]
                tk.Label(table, text=value, font=(UI_FONT, 9), bg=C["surface"],
                         fg=C[color], justify="left", wraplength=146 if col == 0 else 104,
                         anchor="w", padx=12, pady=7).grid(row=index, column=col, sticky="nsew")
        tk.Label(body, text="Your hotkeys, theme and window settings stay the same.",
                 font=(UI_FONT, 9), wraplength=436, bg=C["bg"], fg=C["faint"]).pack(
                     anchor="w", padx=20, pady=(4, 16))

    def _apply_preset(self, rows, preset):
        for _label, _cur, _new, key, value in rows:
            var = self.vars.get(key)
            if var is not None:
                try:
                    var.set(value)
                except tk.TclError:
                    pass
        self._sync_flags()
        self._refresh_target_ui(); self._refresh_key_ui(); self._refresh_limit_ui()
        self._refresh_action_ui()

        # count the install, in the background and without ever complaining:
        # a broken counter must not spoil applying a preset
        if preset.get("source") == "community" and preset.get("id"):
            threading.Thread(target=cloud.record_install,
                             args=(preset["id"],), daemon=True).start()
        self.status_text.set(f"Applied “{preset.get('name', 'preset')}”")
        self.root.after(2200, self._refresh_running_ui)
        self.show_page("home")

    def _report_preset(self, preset):
        """Flag a community preset for the maintainer to look at."""
        name = preset.get("name", "this preset")
        if not messagebox.askyesno(
                "Report preset",
                f"Report \u201c{name}\u201d for review?\n\n"
                "Use this for presets that are spam, misleading, or do something "
                "other than what they describe. Enough reports hide it until it "
                "has been checked."):
            return

        def work():
            ok, error = cloud.report_preset(preset.get("id", ""), reason="in-app report")
            message = ("Reported. Thank you." if ok
                       else f"Could not send the report ({error}).")
            self.root.after(0, lambda: self._library_message(message))

        threading.Thread(target=work, daemon=True).start()

    # ---- community / import / export -------------------------------------- #
    def _browse_community(self):
        """Load the community library, falling back rather than failing.

        Order of preference: the live database, then whatever was cached last
        time, then the older static index published on GitHub. The library is a
        convenience, so none of these being available should ever stop someone
        using the app.
        """
        if self._loading_presets:
            return
        self._loading_presets = True
        self._library_error = False
        self._library_sort = self.vars["preset_sort"].get()
        self._library_message("Loading community presets…")
        if not self.preset_tiles:
            self._render_presets()
        sort = "installs" if self.vars["preset_sort"].get() == "Popular" else "new"

        def work():
            if cloud.configured():
                items, error = cloud.fetch_library(sort=sort)
                if not error:
                    self.root.after(0, lambda: self._community_done(items, None, "live"))
                    return
                cached, age = cloud.load_cache()
                if cached:
                    self.root.after(0, lambda: self._community_done(cached, error, "cache",
                                                                    age=age))
                    return
            items, error = fetch_community()          # the static GitHub index
            self.root.after(0, lambda: self._community_done(items, error, "static"))

        threading.Thread(target=work, daemon=True).start()

    def _community_done(self, items, error, source, age=None):
        self._loading_presets = False
        if self._library_sort != self.vars["preset_sort"].get():
            self._browse_community()
            return
        self.browse_btn.set_text("Refresh community")
        if source == "cache":
            hours = int((age or 0) // 3600)
            when = "just now" if hours < 1 else f"about {hours}h ago"
            self._library_message(
                f"Offline. Showing {len(items)} presets saved {when}.")
        elif error:
            self._library_error = True
            self.browse_btn.set_text("Retry community")
            self._library_message(f"Could not reach the library ({error}). Saved presets still work.")
            if not self.preset_tiles:
                self._render_presets()
            return
        else:
            suffix = "" if len(items) == 1 else "s"
            self._library_message(f"Loaded {len(items)} community preset{suffix}.")
        self.community_presets = items
        self._render_presets()

    def _export_current(self):
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Preset", "*.json")],
            initialfile="my_preset.json")
        if not path:
            return
        try:
            export_preset(path, self.vars, name=None)
            self._library_message("Preset saved to file.")
        except OSError as e:
            messagebox.showerror("Preset", f"Could not save:\n{e}")

    def _import_preset(self):
        path = filedialog.askopenfilename(filetypes=[("Preset", "*.json")])
        if not path:
            return
        try:
            import json
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except (OSError, ValueError) as e:
            messagebox.showerror("Preset", f"Could not read that file:\n{e}")
            return
        preset = clean_preset(data, source="mine")
        if preset is None:
            messagebox.showerror("Preset", "That file isn't a valid preset.")
            return
        save_local_preset(preset)
        self.local_presets = load_local_presets()
        self.vars["preset_filter"].set("Mine")
        self.vars["preset_search"].set("")
        self._library_message(f"Imported “{preset['name']}”.")
