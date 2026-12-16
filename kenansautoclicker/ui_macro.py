"""Recording and playing macros: the controls, the countdown, the safeguards."""

import threading
from tkinter import filedialog, messagebox

from .recorder import Player, Recorder, load_macro, save_macro, summarize


class MacroControls:
    """Record/playback behavior, mixed into the application window."""

    # ---- recording ------------------------------------------------------- #
    def _toggle_recording(self):
        if self.recording_target:
            return
        if self.recorder is not None or self.macro_countdown_id is not None:
            self.stop_all()
        elif self._busy():
            self.status_text.set("Stop automation before recording")
            self.root.after(1800, self._refresh_running_ui)
        else:
            self._begin_countdown(3)

    def _begin_countdown(self, n):
        """Count down before recording starts.

        Without this the click on the Record button would be the first thing
        recorded, and every playback would begin by clicking that button again.
        """
        if self.macro_countdown_id is not None:
            self.root.after_cancel(self.macro_countdown_id)
            self.macro_countdown_id = None
        if n <= 0:
            self._start_macro_recording()
            return
        self.macro_rec_btn.set_text("Cancel")
        self.status_text.set(f"Recording in {n}…")
        self.macro_countdown_id = self.root.after(
            1000, lambda: self._begin_countdown(n - 1))
        self._refresh_running_ui()

    def _start_macro_recording(self):
        # never record the hotkeys, or stopping would replay as a keystroke
        ignore = {self.master_hotkey, self.panic_hotkey,
                  self.mouse_hotkey, self.key_hotkey}
        self.recorder = Recorder(capture_moves=bool(self.vars["macro_moves"].get()),
                                 ignore_keys=ignore)
        self.recorder.start()
        self.macro_rec_btn.set_text("Stop recording")
        self._refresh_running_ui()
        self._refresh_macro_label()

    def _stop_recording(self):
        if self.recorder is None:
            return
        self.macro_events = self.recorder.stop()
        self.recorder = None
        self.macro_rec_btn.set_text("Record")
        self._refresh_running_ui()
        self._refresh_macro_label()
        if self.macro_events:
            self.status_text.set(f"Recorded {summarize(self.macro_events)}")
            self.vars["macro_enabled"].set(True)
        else:
            self.status_text.set("No input recorded")
        self.root.after(2500, self._refresh_running_ui)

    def _hotkey_label(self):
        from .keys import key_to_label
        return key_to_label(self.master_hotkey)

    def _refresh_macro_label(self):
        if not hasattr(self, "macro_lbl"):
            return
        if self.recorder is not None and self.recorder.recording:
            self.macro_lbl.configure(text=f"recording… {len(self.recorder.events)} events")
            self.root.after(400, self._refresh_macro_label)
        else:
            label = summarize(self.macro_events) if self.macro_events else "No recording"
            self.macro_lbl.configure(text=label)

    # ---- playback -------------------------------------------------------- #
    def _macro_loop(self, events, repeat, speed):
        """Replay the snapshot taken on the UI thread."""
        player = Player(self.mouse_ctl, self.kbd_ctl)

        def keep_going():
            return self.macro_active and self.macro_thread is threading.current_thread()

        def finished():
            if keep_going():
                self._finished_from_thread()

        player.play(events, keep_going, speed=speed, repeat=repeat,
                    on_finished=finished)

    # ---- files ----------------------------------------------------------- #
    def _save_macro(self):
        if not self.macro_events:
            messagebox.showinfo("Macro", "Record something first.")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".json", filetypes=[("Macro", "*.json")],
            initialfile="my_macro.json")
        if not path:
            return
        try:
            save_macro(path, self.macro_events)
            self.status_text.set("Macro saved")
            self.root.after(1600, self._refresh_running_ui)
        except OSError as exc:
            messagebox.showerror("Macro", f"Could not save:\n{exc}")

    def _load_macro(self):
        path = filedialog.askopenfilename(filetypes=[("Macro", "*.json")])
        if not path:
            return
        try:
            events = load_macro(path)
        except (OSError, ValueError) as exc:
            messagebox.showerror("Macro", f"Could not read that file:\n{exc}")
            return
        if not events:
            messagebox.showerror("Macro", "That file has no usable events in it.")
            return
        self.macro_events = events
        self.vars["macro_enabled"].set(True)
        self._refresh_macro_label()
        self.status_text.set(f"Loaded {summarize(events)}")
        self.root.after(2000, self._refresh_running_ui)
