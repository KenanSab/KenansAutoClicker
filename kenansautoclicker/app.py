"""The application window: state, wiring, hotkeys and the run controls.

Layout, page content, the input engine and persistence each live in their own
module and are mixed in here, so this file stays about *coordination*.
"""

import threading
import time
import tkinter as tk
from tkinter import font, ttk

from pynput import keyboard, mouse
from pynput.keyboard import Controller as KeyboardController, Key, KeyCode
from pynput.mouse import Controller as MouseController

from .engine import Engine
from .keys import key_to_label
from .screens import current_geometry, describe, scale_points
from .storage import Storage
from .theme import APP_NAME, THEMES, UI_FONT
from .ui_base import UIBase
from .ui_home import HomePage
from .ui_macro import MacroControls
from .ui_presets import PresetsPage
from .ui_settings import SettingsPage
from .widgets import ActionButton, IconButton, rounded


class AutoClickerApp(UIBase, HomePage, SettingsPage, PresetsPage,
                     MacroControls, Engine, Storage):
    def __init__(self, root: tk.Tk):
        self.root = root
        self.theme_name = "dark"
        self.C = THEMES[self.theme_name]

        self.mouse_active = False
        self.key_active = False
        self.scroll_active = False
        self.macro_active = False
        self.recorder = None
        self.macro_events = []
        self.macro_countdown_id = None
        self.countdown_id = None
        self.click_thread = None
        self.key_thread = None
        self.scroll_thread = None
        self.macro_thread = None

        self.run_clicks = 0
        self.total_clicks = 0
        self._cps_last_count = 0
        self._cps_last_time = time.time()

        self.recording_target = None

        self.spam_key = KeyCode.from_char("a")
        self.master_hotkey = Key.f6
        self.panic_hotkey = Key.f9
        self.mouse_hotkey = Key.f7
        self.key_hotkey = Key.f8

        self._hold_mode = False
        self._separate = False
        self._master_down = self._mouse_hk_down = self._key_hk_down = False
        self._fitted = False

        self.points = []
        self.points_geometry = None   # screen size when they were captured

        self.mouse_ctl = MouseController()
        self.kbd_ctl = KeyboardController()

        self._themed = {}
        self._custom = set()
        self.root.bind_all("<Destroy>", self._forget_widget, add="+")
        self.vars = {}

        self._build_ui()
        self._load_config()
        self._start_global_listener()
        self.apply_theme()
        self._tick_cps()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---- tk variables --------------------------------------------------- #
    def _sv(self, name, default):
        v = tk.StringVar(value=default); self.vars[name] = v; return v

    def _bv(self, name, default):
        v = tk.BooleanVar(value=default); self.vars[name] = v; return v

    def _init_vars(self):
        # mouse
        self._bv("mouse_enabled", True)
        self._sv("click_val", "100"); self._sv("click_unit", "ms")
        self._sv("click_rand", "0")
        self._sv("mouse_button", "Left"); self._sv("click_type", "Single")
        self._sv("click_action", "Click")   # Click, Hold, or Dwell
        self._sv("dwell_secs", "1.0"); self._sv("dwell_px", "8")
        self._sv("target_mode", "Cursor")
        self._sv("fixed_x", "0"); self._sv("fixed_y", "0")
        self._bv("smooth_move", False)
        self._bv("jitter_on", False); self._sv("jitter_px", "3")
        self._bv("hold_rand_on", False); self._sv("hold_min", "10"); self._sv("hold_max", "40")
        self._bv("burst_on", False); self._sv("burst_n", "10"); self._sv("burst_pause", "1")
        self._bv("adv_click_open", False)
        # key
        self._bv("key_enabled", False)
        self._sv("key_mode", "Key")
        self._sv("key_value", "")
        self._sv("key_val_int", "100"); self._sv("key_unit", "ms")
        self._sv("key_rand", "0")
        self._bv("adv_key_open", False)
        # scroll
        self._bv("scroll_enabled", False)
        self._sv("scroll_dir", "Down")
        self._sv("scroll_val", "200"); self._sv("scroll_unit", "ms")
        self._sv("scroll_amount", "3"); self._sv("scroll_rand", "0")
        self._bv("adv_scroll_open", False)
        # macro
        self._bv("macro_enabled", False)
        self._sv("macro_repeat", "1"); self._sv("macro_speed", "1")
        self._bv("macro_moves", False)
        self._bv("adv_macro_open", False)
        # settings
        self._sv("activation", "Toggle")
        self._bv("separate_hotkeys", False)
        self._sv("stop_mode", "Never")
        self._sv("stop_count", "100"); self._sv("stop_time", "10")
        self._sv("countdown", "0")
        self._bv("always_top", False)
        self._bv("adv_hotkeys_open", False)
        self._bv("adv_behav_open", False)
        # presets
        self._sv("preset_search", "")
        self._sv("preset_filter", "All")
        self._sv("preset_sort", "Popular")
        self.status_text = self._sv("status", "Ready")

    # ---- window shell ---------------------------------------------------- #
    def _build_ui(self):
        self.root.title(APP_NAME)
        # Allow more space for large system fonts while keeping a compact layout.
        em = font.Font(family=UI_FONT, size=10).measure("0000000000")
        self.wide_threshold = max(856, 10 * em)
        self.start_width = min(max(924, self.wide_threshold + 40),
                               int(self.root.winfo_screenwidth() * 0.94))
        self.root.geometry(f"{self.start_width}x640")
        self.root.minsize(540, 420)
        self._init_vars()
        self.style = ttk.Style()
        try:
            self.style.theme_use("clam")
        except tk.TclError:
            pass
        # define the slim scrollbar style up front — widgets reference it on creation
        try:
            self.style.layout("App.Vertical.TScrollbar", [
                ("Vertical.Scrollbar.trough", {"sticky": "ns", "children": [
                    ("Vertical.Scrollbar.thumb", {"expand": "1", "sticky": "nswe"})]})])
        except tk.TclError:
            pass

        self.topbar = tk.Frame(self.root)
        self.topbar.pack(fill="x")
        self._reg(self.topbar, "surface")
        logo = tk.Canvas(self.topbar, width=36, height=36, highlightthickness=0)
        logo.pack(side="left", padx=(21, 10), pady=15)
        self._reg(logo, "surface")
        rounded(logo, 0, 0, 36, 36, 10, "#5366de")
        logo.create_polygon(13, 12, 14, 27, 18, 24, 21, 30, 25, 28, 21, 22, 27, 21,
                            fill="white")
        for x, y, end_x, end_y in ((8, 8, 10, 10), (15, 5, 15, 8),
                                    (6, 15, 9, 15), (20, 10, 22, 8)):
            logo.create_line(x, y, end_x, end_y, fill="white", width=2, capstyle="round")
        self.title_lbl = tk.Label(self.topbar, text=APP_NAME, font=(UI_FONT, 14, "bold"))
        self.title_lbl.pack(side="left")
        self._reg(self.title_lbl, "title")

        icons = tk.Frame(self.topbar)
        icons.pack(side="right", padx=18)
        self._reg(icons, "surface")
        self.home_btn = IconButton(icons, "home", lambda: self.show_page("home"))
        self.presets_btn = IconButton(icons, "presets", lambda: self.show_page("presets"))
        self.settings_btn = IconButton(icons, "settings", lambda: self.show_page("settings"))
        self.theme_btn = IconButton(icons, "theme", self.toggle_theme)
        self.nav_buttons = (self.home_btn, self.presets_btn, self.settings_btn)
        for button in self.nav_buttons:
            button.pack(side="left", padx=2)
        divider = tk.Frame(icons, width=1, height=22)
        divider.pack(side="left", padx=12)
        self._reg(divider, "border_fill")
        self.theme_btn.pack(side="left")
        self._custom.update((*self.nav_buttons, self.theme_btn))
        self.topbar.bind("<Configure>", self._size_navigation)

        self.divider = tk.Frame(self.root, height=1); self.divider.pack(fill="x")
        self._reg(self.divider, "border_fill")

        # ---------- pages ----------
        self.container = tk.Frame(self.root); self.container.pack(fill="both", expand=True)
        self._reg(self.container, "bg")
        self.active_canvas = None
        self.pages = {
            "home": self._build_home(),
            "presets": self._build_presets(),
            "settings": self._build_settings(),
        }
        self._bind_wheel()
        self.show_page("home")
        self.root.bind("<Map>", self._on_first_map, add="+")

        # ---------- footer ----------
        self.actionbar = tk.Frame(self.root)
        self.actionbar.pack(fill="x", side="bottom")
        self._reg(self.actionbar, "surface")
        self.footdiv = tk.Frame(self.root, height=1)
        self.footdiv.pack(fill="x", side="bottom")
        self._reg(self.footdiv, "border_fill")
        self.action_btn = ActionButton(self.actionbar, "Start", self.master_toggle, primary=True)
        self.action_btn.pack(side="right", padx=21, pady=16)
        self._custom.add(self.action_btn)
        self.panic_lbl = tk.Label(self.actionbar, font=(UI_FONT, 9))
        self.panic_lbl.pack(side="right", padx=4)
        self._reg(self.panic_lbl, "muted")

        left = tk.Frame(self.actionbar)
        left.pack(side="left", padx=(21, 6), fill="x", expand=True)
        self._reg(left, "surface")
        self.status_dot = tk.Canvas(left, width=12, height=12, highlightthickness=0)
        self.status_dot.grid(row=0, column=0, padx=(0, 6), sticky="w")
        self._reg(self.status_dot, "surface")
        self.status_lbl = tk.Label(left, textvariable=self.status_text, anchor="w",
                                   font=(UI_FONT, 11, "bold"))
        self.status_lbl.grid(row=0, column=1, sticky="w")
        self._reg(self.status_lbl, "title")
        self.cps_var = tk.StringVar()
        self.cps_lbl = tk.Label(left, textvariable=self.cps_var, font=(UI_FONT, 9), anchor="w")
        self.cps_lbl.grid(row=1, column=1, sticky="w", pady=(2, 0))
        self._reg(self.cps_lbl, "muted")
        left.grid_columnconfigure(1, weight=1)
        left.bind("<Configure>", lambda e: self.status_lbl.configure(
            wraplength=max(80, e.width - 24)))

    def _size_navigation(self, event):
        required = self.title_lbl.winfo_reqwidth() + 194
        required += sum(b.full_width for b in self.nav_buttons)
        for button in self.nav_buttons:
            button.configure(width=button.full_width if event.width >= required else 36)

    def _on_first_map(self, event):
        if event.widget is self.root and not self._fitted:
            self._fitted = True
            self.root.after_idle(self._fit_window)

    def _fit_window(self):
        """Fit the current Home layout once at launch, within the screen."""
        self.root.update_idletasks()
        canvas = self.pages["home"].canvas
        box = canvas.bbox("all")
        if box and self.root.winfo_ismapped():
            chrome = self.topbar.winfo_reqheight() + self.actionbar.winfo_reqheight() + 2
            limit = int(self.root.winfo_screenheight() * 0.85)
            height = max(420, min(box[3] - box[1] + chrome, limit))
            self.root.geometry(f"{self.root.winfo_width()}x{height}")

    # ---- global listener, recording, point picking ----------------------- #
    def _start_global_listener(self):
        self.listener = keyboard.Listener(on_press=self._on_press, on_release=self._on_release)
        self.listener.daemon = True
        self.listener.start()

    def _on_press(self, key):
        if self.recording_target:
            self._capture_key(key); return
        if key == self.panic_hotkey:
            self.root.after(0, self.stop_all); return
        if key == self.master_hotkey and not self._master_down:
            self._master_down = True
            if self.recorder is not None or self.macro_countdown_id is not None:
                self.root.after(0, self.stop_all)
            elif self._hold_mode:
                self.root.after(0, lambda: self.start_all(countdown=False))
            else:
                self.root.after(0, self.master_toggle)
            return
        if self._separate:
            if key == self.mouse_hotkey and not self._mouse_hk_down:
                self._mouse_hk_down = True
                self.root.after(0, lambda: self._toggle_one("mouse"))
            elif key == self.key_hotkey and not self._key_hk_down:
                self._key_hk_down = True
                self.root.after(0, lambda: self._toggle_one("key"))

    def _on_release(self, key):
        if key == self.master_hotkey:
            self._master_down = False
            if self._hold_mode:
                self.root.after(0, self.stop_all)
        elif key == self.mouse_hotkey:
            self._mouse_hk_down = False
        elif key == self.key_hotkey:
            self._key_hk_down = False

    def _capture_key(self, key):
        target = self.recording_target
        self.recording_target = None
        setattr(self, {"spam": "spam_key", "master": "master_hotkey", "panic": "panic_hotkey",
                       "mouse_hk": "mouse_hotkey", "key_hk": "key_hotkey"}[target], key)
        self.root.after(0, self._refresh_key_labels)

    def _start_recording(self, target):
        if self._busy():
            self.status_text.set("Stop before changing keys")
            self.root.after(1800, self._refresh_running_ui)
            return
        self.recording_target = target
        self.status_text.set("Press any key…")
        if target == "spam":
            self.key_display.configure(text="…")

    def _refresh_key_labels(self):
        self.key_display.configure(text=key_to_label(self.spam_key))
        for disp, t in ((self.hk_master, "master"), (self.hk_panic, "panic"),
                        (self.hk_mouse, "mouse_hk"), (self.hk_key, "key_hk")):
            disp.configure(text=key_to_label(self._hk_of(t)))
        self._refresh_running_ui()

    def _pick_point(self):
        self.status_text.set("Click anywhere on screen…")
        mode = self.vars["target_mode"].get()

        def on_click(x, y, button, pressed):
            if pressed:
                self.root.after(0, lambda: self._got_point(x, y, mode))
                return False
        ml = mouse.Listener(on_click=on_click); ml.daemon = True; ml.start()

    def _got_point(self, x, y, mode):
        x, y = int(x), int(y)
        if mode == "Multi":
            self.points.append((x, y))
        else:
            self.vars["fixed_x"].set(str(x)); self.vars["fixed_y"].set(str(y))
            self.points = [(x, y)]
        # remember the display these were picked on, so a later change is visible
        self.points_geometry = list(current_geometry(self.root))
        self._refresh_points()
        self.status_text.set(f"Saved ({x}, {y})")
        self.root.after(1200, self._refresh_running_ui)

    def _clear_points(self):
        self.points = []
        self.points_geometry = None
        self._refresh_points()

    def _point_warning(self):
        """Message about saved points no longer matching the display, if any."""
        return describe(self.points, self.points_geometry,
                        current_geometry(self.root))

    def _rescale_points(self):
        """Scale saved points to the current screen and forget the old size."""
        now = current_geometry(self.root)
        self.points = scale_points(self.points, self.points_geometry, now)
        if self.points and self.vars["target_mode"].get() == "Fixed":
            self.vars["fixed_x"].set(str(self.points[0][0]))
            self.vars["fixed_y"].set(str(self.points[0][1]))
        self.points_geometry = list(now)
        self._refresh_points()

    def _refresh_points(self):
        txt = "  ".join(f"({x},{y})" for x, y in self.points) or "none yet"
        if len(txt) > 46:
            txt = f"{len(self.points)} points saved"
        self.points_lbl.configure(text=txt)
        if hasattr(self, "point_warn"):
            self._refresh_point_warning()

    # ---- start / stop ----------------------------------------------------- #
    def _running(self):
        return self.mouse_active or self.key_active or self.scroll_active or self.macro_active

    def _busy(self):
        return (self._running() or self.countdown_id is not None
                or self.macro_countdown_id is not None or self.recorder is not None)

    def master_toggle(self):
        if self._busy():
            self.stop_all()
        else:
            self.start_all()

    def start_all(self, countdown=True):
        if self._busy() or self.recording_target:
            return
        want = (bool(self.vars["mouse_enabled"].get()),
                bool(self.vars["key_enabled"].get()),
                bool(self.vars["scroll_enabled"].get()),
                bool(self.vars["macro_enabled"].get()) and bool(self.macro_events))
        if not any(want):
            message = ("Record or load a macro first" if self.vars["macro_enabled"].get()
                       else "Turn on a tool first")
            self.status_text.set(message)
            self.root.after(1800, self._refresh_running_ui)
            return
        cd = int(self._num(self.vars["countdown"])) if countdown else 0
        self._countdown(cd, *want) if cd > 0 else self._begin(*want)

    def _countdown(self, n, want_mouse, want_key, want_scroll=False, want_macro=False):
        self.countdown_id = None
        if n <= 0:
            self._begin(want_mouse, want_key, want_scroll, want_macro); return
        self.countdown_id = self.root.after(
            1000, self._countdown, n - 1, want_mouse, want_key, want_scroll, want_macro)
        self._refresh_running_ui()
        self.status_text.set(f"Starting in {n}…")

    def _begin(self, want_mouse, want_key, want_scroll=False, want_macro=False):
        self.run_clicks = 0
        self._cps_last_count = 0
        self._cps_last_time = time.time()

        if want_mouse and not self.mouse_active:
            cfg = self._mouse_cfg()
            # holding is a different job to clicking: press once and wait,
            # rather than loop
            target = {"Hold": self._hold_mouse,
                      "Dwell": self._dwell_loop}.get(cfg["action"], self._click_loop)
            self.mouse_active = True
            self.click_thread = threading.Thread(target=target, args=(cfg,), daemon=True)
            self.click_thread.start()

        if want_key and not self.key_active:
            cfg = self._key_cfg()
            target = self._hold_key if cfg["mode"] == "Hold" else self._key_loop
            self.key_active = True
            self.key_thread = threading.Thread(target=target, args=(cfg,), daemon=True)
            self.key_thread.start()

        if want_scroll and not self.scroll_active:
            self.scroll_active = True
            self.scroll_thread = threading.Thread(target=self._scroll_loop,
                                                  args=(self._scroll_cfg(),), daemon=True)
            self.scroll_thread.start()

        if want_macro and not self.macro_active and self.macro_events:
            self.macro_active = True
            repeat = int(self._num(self.vars["macro_repeat"], 1))
            speed = self._num(self.vars["macro_speed"], 1.0) or 1.0
            self.macro_thread = threading.Thread(target=self._macro_loop,
                                                 args=(list(self.macro_events), repeat, speed),
                                                 daemon=True)
            self.macro_thread.start()

        self._refresh_running_ui()

    def _toggle_one(self, which):
        if self.recorder or self.macro_countdown_id is not None or self.countdown_id is not None:
            return
        if which == "mouse":
            if self.mouse_active:
                self.mouse_active = False
            elif self.vars["mouse_enabled"].get():
                self._begin(True, False, False, False)
        else:
            if self.key_active:
                self.key_active = False
            elif self.vars["key_enabled"].get():
                self._begin(False, True, False, False)
        self._refresh_running_ui()

    def stop_all(self):
        if self.countdown_id is not None:
            self.root.after_cancel(self.countdown_id)
            self.countdown_id = None
        if self.macro_countdown_id is not None:
            self.root.after_cancel(self.macro_countdown_id)
            self.macro_countdown_id = None
            self.macro_rec_btn.set_text("Record")
        self.mouse_active = False
        self.key_active = False
        self.scroll_active = False
        self.macro_active = False
        if self.recorder is not None:
            self._stop_recording()
        else:
            self._refresh_running_ui()

    def _refresh_running_ui(self):
        # pages are built before the footer exists, and building a page can
        # trigger a theme pass, so this may run before there is a button
        if not hasattr(self, "action_btn"):
            return
        pending = self.countdown_id is not None or self.macro_countdown_id is not None
        busy = self._busy()
        label = "Cancel" if pending else "Stop" if busy else "Start"
        self.action_btn.set_text(label, key_to_label(self.master_hotkey), danger=busy)
        self.panic_lbl.configure(text=f"Emergency stop   {key_to_label(self.panic_hotkey)}")
        if self.recorder is not None:
            self.status_text.set(f"Recording · {self._hotkey_label()} to stop")
        elif not pending and not self.recording_target:
            self.status_text.set("Running" if busy else "Ready")
        self.status_dot.delete("all")
        color = "coral" if self.recorder else "success" if busy else "muted"
        self.status_dot.create_oval(2, 2, 10, 10, fill=self.C[color], outline="")

    def _auto_finished(self):
        if self._running():
            self.stop_all()
            self.status_text.set("Finished")
            self.root.after(2000, self._refresh_running_ui)

    # ---- counters --------------------------------------------------------- #
    def _tick_cps(self):
        now = time.time(); dt = now - self._cps_last_time
        cps = (self.run_clicks - self._cps_last_count) / dt if dt > 0 and self._running() else 0
        self._cps_last_count = self.run_clicks; self._cps_last_time = now
        self.cps_var.set(f"{cps:.1f} CPS  ·  {self.total_clicks:,} total")
        if hasattr(self, "stat_lbl"):
            self.stat_lbl.configure(text=f"{self.total_clicks:,}")
        self.root.after(500, self._tick_cps)

    def _reset_stats(self):
        self.total_clicks = 0
        self.cps_var.set("0.0 CPS  ·  0 total")


def main():
    root = tk.Tk()
    AutoClickerApp(root)
    root.mainloop()
