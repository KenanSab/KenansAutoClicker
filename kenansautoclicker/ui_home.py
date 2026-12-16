"""Responsive controls for mouse, keyboard, scrolling and macros."""

import tkinter as tk

from .keys import key_to_label
from .theme import UI_FONT


class HomePage:
    """Builds the Home page and the rows that appear conditionally."""


    # ---- HOME ---------------------------------------------------------- #
    def _build_home(self):
        page = tk.Frame(self.container); self._reg(page, "bg")
        body = self._make_scrollable(page)
        self.home_cards = []
        self.home_layout = None
        self.tool_stacks = [tk.Frame(body), tk.Frame(body)]
        for stack in self.tool_stacks:
            self._reg(stack, "bg")

        # ============ CLICKER ============
        c = self._card(body, "Auto Clicker", self.vars["mouse_enabled"], icon="mouse")

        ctrl = self._row(c, "Interval")
        self.click_interval_row = ctrl.row
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["click_val"], 6),
            self._unit(ctrl, self.vars["click_unit"])])
        self.speed_hint = tk.Label(c, text="", font=(UI_FONT, 8), anchor="w",
                                   justify="left", wraplength=340)
        self.speed_hint.pack(anchor="w"); self._reg(self.speed_hint, "warn_text")
        for name in ("click_val", "click_unit"):
            self.vars[name].trace_add("write", lambda *_: self._refresh_speed_hint())

        ctrl = self._row(c, "Mouse button")
        self.click_button_row = ctrl.row
        self._seg(ctrl, self.vars["mouse_button"], ["Left", "Right", "Middle"]).pack(side="right")

        ctrl = self._row(c, "Action")
        self.click_action_row = ctrl.row
        self._seg(ctrl, self.vars["click_action"], ["Click", "Hold", "Dwell"],
                  command=self._refresh_action_ui).pack(side="right")

        ctrl = self._row(c, "Rest for", "Pause to click")
        self.dwell_row = ctrl.row
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["dwell_secs"], 5),
            self._unit_label(ctrl, "sec, within"),
            self._entry(ctrl, self.vars["dwell_px"], 4),
            self._unit_label(ctrl, "px")])

        # ---- everything below is collapsed by default ----
        self._sep(c)
        adv = self._disclosure(c, "More options", self.vars["adv_click_open"])

        ctrl = self._row(adv, "Click")
        self._seg(ctrl, self.vars["click_type"], ["Single", "Double"]).pack(side="right")

        ctrl = self._row(adv, "Click at")
        self.target_row = ctrl.row
        self._seg(ctrl, self.vars["target_mode"], ["Cursor", "Fixed", "Multi"],
                  command=self._refresh_target_ui).pack(side="right")

        # --- Fixed point: pick + X/Y (packed under "Click at" on demand) ---
        ctrl = self._row(adv, "Position")
        self.pos_row = ctrl.row
        self._right_stack(ctrl, [
            self._icon_pill(ctrl, "Pick point", self._pick_point),
            self._entry(ctrl, self.vars["fixed_x"], 5),
            self._unit_label(ctrl, "x"),
            self._entry(ctrl, self.vars["fixed_y"], 5),
            self._unit_label(ctrl, "y")])

        # --- Multi point: add to a list ---
        ctrl = self._row(adv, "Points")
        self.points_row = ctrl.row
        self.points_lbl = tk.Label(ctrl, text="none yet", wraplength=144, font=(UI_FONT, 9))
        self._reg(self.points_lbl, "muted")
        self._right_stack(ctrl, [
            self._icon_pill(ctrl, "Add point", self._pick_point),
            self.points_lbl,
            self._icon_pill(ctrl, "Clear", self._clear_points)])

        # saved coordinates silently break when the display changes, so say so
        self.point_warn = tk.Frame(adv, highlightthickness=1, bd=0)
        self._reg(self.point_warn, "warn_box")
        self.point_warn_lbl = tk.Label(self.point_warn, text="", font=(UI_FONT, 8),
                                       justify="left", anchor="w", wraplength=216)
        self.point_warn_lbl.pack(side="left", padx=10, pady=8)
        self._reg(self.point_warn_lbl, "warn_text")
        self.point_fix_btn = self._icon_pill(self.point_warn, "Rescale",
                                             self._rescale_points)

        self._sub(adv, "Humanize")

        ctrl = self._row(adv, "Randomize interval", "Vary each pause")
        self._right_stack(ctrl, [
            self._pm(ctrl),
            self._entry(ctrl, self.vars["click_rand"], 5),
            self._unit_label(ctrl, "ms")])

        ctrl = self._row(adv, "Jitter", "Vary the click position")
        self._right_stack(ctrl, [
            self._pm(ctrl),
            self._entry(ctrl, self.vars["jitter_px"], 4),
            self._unit_label(ctrl, "px"),
            self._toggle(ctrl, self.vars["jitter_on"])])

        ctrl = self._row(adv, "Random hold", "Vary the press duration")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["hold_min"], 4),
            self._unit_label(ctrl, "–"),
            self._entry(ctrl, self.vars["hold_max"], 4),
            self._unit_label(ctrl, "ms"),
            self._toggle(ctrl, self.vars["hold_rand_on"])])

        ctrl = self._row(adv, "Move smoothly", "Glide between points")
        self._toggle(ctrl, self.vars["smooth_move"]).pack(side="right")

        ctrl = self._row(adv, "Burst", "Pause after a batch")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["burst_n"], 4),
            self._unit_label(ctrl, "×, rest"),
            self._entry(ctrl, self.vars["burst_pause"], 4),
            self._unit_label(ctrl, "s"),
            self._toggle(ctrl, self.vars["burst_on"])])

        # ============ KEY ============
        k = self._card(body, "Auto Key Presser", self.vars["key_enabled"],
                       icon="keyboard", tint="violet")

        # Basic: which key, and how fast. Modes and randomization are opt-in.
        ctrl = self._row(k, "Key to press")
        self.key_row = ctrl.row
        self.key_display = tk.Label(ctrl, text=key_to_label(self.spam_key),
                                    font=(UI_FONT, 10, "bold"), width=7, padx=10, pady=5)
        self._reg(self.key_display, "chip")
        self._right_stack(ctrl, [
            self.key_display,
            self._icon_pill(ctrl, "Change key", lambda: self._start_recording("spam"))])

        ctrl = self._row(k, "Interval")
        self.key_interval_row = ctrl.row
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["key_val_int"], 6),
            self._unit(ctrl, self.vars["key_unit"])])

        self.key_summary = tk.Label(k, anchor="w", font=(UI_FONT, 9), justify="left",
                                    wraplength=340)
        self._reg(self.key_summary, "muted")
        self.key_sep = self._sep(k)
        adv_k = self._disclosure(k, "More options", self.vars["adv_key_open"])

        ctrl = self._row(adv_k, "Mode")
        self.key_mode_row = ctrl.row
        self._seg(ctrl, self.vars["key_mode"], ["Key", "Hold", "Sequence", "Combo", "Text"],
                  command=self._refresh_key_ui).pack(side="right")

        ctrl = self._row(adv_k, "Value")
        self.keyval_row = ctrl.row
        self.keyval_entry = self._entry(ctrl, self.vars["key_value"], 24)
        self.keyval_entry.pack(side="right")
        self.vars["key_value"].trace_add("write", lambda *_: self._update_key_summary())
        self.keyval_hint = tk.Label(adv_k, text="", font=(UI_FONT, 8), anchor="w")
        self._reg(self.keyval_hint, "faint")

        ctrl = self._row(adv_k, "Randomize interval", "Vary each pause")
        self._right_stack(ctrl, [
            self._pm(ctrl),
            self._entry(ctrl, self.vars["key_rand"], 5),
            self._unit_label(ctrl, "ms")])

        # ============ SCROLL ============
        sc = self._card(body, "Auto Scroll", self.vars["scroll_enabled"],
                        icon="scroll", tint="teal")

        ctrl = self._row(sc, "Direction")
        self._seg(ctrl, self.vars["scroll_dir"], ["Up", "Down"]).pack(side="right")

        ctrl = self._row(sc, "Interval")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["scroll_val"], 6),
            self._unit(ctrl, self.vars["scroll_unit"])])

        self._sep(sc)
        adv_s = self._disclosure(sc, "More options", self.vars["adv_scroll_open"])

        ctrl = self._row(adv_s, "Amount", "Notches per scroll")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["scroll_amount"], 4)])

        ctrl = self._row(adv_s, "Randomize interval", "Vary each pause")
        self._right_stack(ctrl, [
            self._pm(ctrl),
            self._entry(ctrl, self.vars["scroll_rand"], 5),
            self._unit_label(ctrl, "ms")])

        # ============ MACRO ============
        mc = self._card(body, "Macro", self.vars["macro_enabled"],
                        icon="wave", tint="coral")

        ctrl = self._row(mc, "Recording")
        self.macro_lbl = tk.Label(ctrl, text="No recording", font=(UI_FONT, 9),
                                  wraplength=175, justify="left")
        self._reg(self.macro_lbl, "muted")
        self.macro_rec_btn = self._icon_pill(ctrl, "Record", self._toggle_recording, record=True)
        self._right_stack(ctrl, [self.macro_lbl, self.macro_rec_btn])

        ctrl = self._row(mc, "Repeat", "Set to 0 to loop until stopped")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["macro_repeat"], 5)])

        self._sep(mc)
        adv_m = self._disclosure(mc, "More options", self.vars["adv_macro_open"])

        ctrl = self._row(adv_m, "Speed", "2× plays at double speed")
        self._right_stack(ctrl, [
            self._entry(ctrl, self.vars["macro_speed"], 5),
            self._unit_label(ctrl, "x")])

        ctrl = self._row(adv_m, "Record movement", "Include cursor movement")
        self._toggle(ctrl, self.vars["macro_moves"]).pack(side="right")

        ctrl = self._row(adv_m, "Macro file")
        self._right_stack(ctrl, [
            self._icon_pill(ctrl, "Save", self._save_macro),
            self._icon_pill(ctrl, "Load", self._load_macro)])

        body.bind("<Configure>", self._layout_tools, add="+")
        self.advanced_tools = [self.vars[key] for key in (
            "adv_click_open", "adv_key_open", "adv_scroll_open", "adv_macro_open")]
        for option in self.advanced_tools:
            option.trace_add("write", self._layout_tools)
        self._layout_tools()
        return page

    def _layout_tools(self, *_):
        """Use equal rows at rest and independent stacks for expanded tools."""
        body = self.home_cards[0].master
        width = body.winfo_width() if body.winfo_width() > 1 else self.start_width
        columns = 2 if width >= self.wide_threshold else 1
        stacked = columns == 2 and any(option.get() for option in self.advanced_tools)
        if self.home_layout == (columns, stacked):
            return
        self.home_layout = (columns, stacked)
        body.grid_columnconfigure(0, weight=1, uniform="tools")
        body.grid_columnconfigure(1, weight=columns - 1,
                                  uniform="tools" if columns == 2 else "")
        for col, stack in enumerate(self.tool_stacks):
            if stacked:
                stack.grid(row=0, column=col, sticky="new")
                stack.grid_columnconfigure(0, weight=1)
            else:
                stack.grid_forget()

        for index, card in enumerate(self.home_cards):
            row, col = divmod(index, columns)
            left = 21 if col == 0 else 8
            right = 21 if col == columns - 1 else 8
            bottom = 20 if index >= len(self.home_cards) - columns else 0
            parent = self.tool_stacks[col] if stacked else body
            card.grid(in_=parent, row=row, column=0 if stacked else col,
                      sticky="nsew", padx=(left, right), pady=(16, bottom))

    # ---- conditional UI ------------------------------------------------- #
    def _refresh_point_warning(self):
        """Show or hide the display-change warning under the points."""
        if not hasattr(self, "point_warn"):
            return
        warning = self._point_warning()
        self.point_warn.pack_forget()
        self.point_fix_btn.pack_forget()
        mode = self.vars["target_mode"].get()
        if warning and mode in ("Fixed", "Multi"):
            message, can_rescale = warning
            self.point_warn_lbl.configure(text=message)
            if can_rescale:
                self.point_fix_btn.pack(side="right", padx=(0, 10))
            anchor = self.pos_row if mode == "Fixed" else self.points_row
            if anchor.winfo_manager():          # only anchor to a packed row
                self.point_warn.pack(fill="x", pady=(2, 6), after=anchor)
            else:
                self.point_warn.pack(fill="x", pady=(2, 6))

    def _refresh_target_ui(self):
        """Show the position controls that match the chosen target, in place."""
        mode = self.vars["target_mode"].get()
        self.pos_row.pack_forget()
        self.points_row.pack_forget()
        if mode == "Fixed":
            self.pos_row.pack(fill="x", pady=5, after=self.target_row)
        elif mode == "Multi":
            self.points_row.pack(fill="x", pady=5, after=self.target_row)
        self._refresh_points()

    def _refresh_action_ui(self):
        """Only Click uses an interval; only Dwell uses the rest settings."""
        action = self.vars["click_action"].get()
        self.click_interval_row.pack_forget()
        self.dwell_row.pack_forget()
        self.speed_hint.pack_forget()

        if action == "Click":
            self.click_interval_row.pack(fill="x", pady=5, expand=True,
                                         before=self.click_button_row)
            self._refresh_speed_hint()
        elif action == "Dwell":
            self.dwell_row.pack(fill="x", pady=5, after=self.click_action_row)

    def _refresh_speed_hint(self):
        """Warn when the interval is faster than most software will register.

        A common complaint about auto clickers is that nothing happens at very
        high speeds, because the target application silently drops the extra
        clicks. Saying so is friendlier than letting people conclude the app is
        broken.
        """
        if not hasattr(self, "speed_hint"):
            return
        if self.vars["click_action"].get() != "Click":
            self.speed_hint.pack_forget()
            return
        secs = self._interval_of("click_val", "click_unit")
        if 0 < secs < 0.01:
            self.speed_hint.configure(
                text=f"About {1 / secs:.0f} clicks per second. Many apps and "
                     "games ignore clicks this fast.")
            self.speed_hint.pack(anchor="w", before=self.click_button_row)
        else:
            self.speed_hint.pack_forget()

    def _refresh_key_ui(self):
        """Rebuild the key rows for the chosen mode.

        The rows live in two different containers: the key chip and interval are
        basic controls on the card, while the value field sits in the advanced
        section. `before=`/`after=` only work between siblings, so each row is
        anchored against something in its own parent that is always packed.
        """
        mode = self.vars["key_mode"].get()
        hints = {"Sequence": "space or comma separated, e.g.  q w e r",
                 "Combo": "join with +, e.g.  ctrl+shift+a",
                 "Text": "any words, typed out each time"}
        holding = mode == "Hold"
        needs_value = mode not in ("Key", "Hold")

        for row in (self.key_row, self.keyval_row, self.key_interval_row):
            row.pack_forget()
        self.keyval_hint.pack_forget()

        self._update_key_summary()
        if not needs_value:
            self.key_row.pack(fill="x", pady=5, expand=True, before=self.key_sep)
        # holding a key down is continuous, so an interval means nothing
        if not holding:
            self.key_interval_row.pack(fill="x", pady=5, expand=True, before=self.key_sep)

        # --- in the advanced section, anchored to the mode row ---
        if needs_value:
            self.keyval_row.pack(fill="x", pady=5, after=self.key_mode_row)
            self.keyval_hint.configure(text=hints.get(mode, ""))
            self.keyval_hint.pack(anchor="w", after=self.keyval_row)

    def _update_key_summary(self):
        mode = self.vars["key_mode"].get()
        if mode == "Key":
            self.key_summary.pack_forget()
            return
        value = self.vars["key_value"].get()
        if mode == "Hold":
            summary = "Holds the key until you stop."
        elif value:
            summary = f"{mode} · {value[:40]}"
        else:
            summary = f"{mode} · Set a value in More options"
        self.key_summary.configure(text=summary)
        self.key_summary.pack(anchor="w", before=self.key_sep, pady=5)

    def _refresh_limit_ui(self):
        mode = self.vars["stop_mode"].get()
        self.limit_entry_c.pack_forget(); self.limit_entry_t.pack_forget()
        self.limit_row.pack_forget()
        if mode == "Never":
            return
        self.limit_row.pack(fill="x", pady=5, after=self.stop_mode_row)
        if mode == "Count":
            self.limit_entry_c.pack(side="right"); self.limit_unit.configure(text="actions")
        else:
            self.limit_entry_t.pack(side="right"); self.limit_unit.configure(text="seconds")
