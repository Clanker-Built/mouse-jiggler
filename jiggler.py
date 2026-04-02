#!/usr/bin/env python3
"""Mouse Jiggler - A standalone GTK3 app with system tray support."""

import cairo
import math
import os
import random
import shutil
import subprocess
import tempfile

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("AyatanaAppIndicator3", "0.1")
from gi.repository import Gtk, GLib, GdkPixbuf, AyatanaAppIndicator3

def _find_icon():
    """Locate the icon, checking installed path first, then local."""
    candidates = [
        "/usr/share/icons/hicolor/scalable/apps/mouse-jiggler.svg",
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "jiggler.svg"),
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "data", "mouse-jiggler.svg"),
    ]
    for path in candidates:
        if os.path.isfile(path):
            return path
    return candidates[-1]

ICON_PATH = _find_icon()
ICON_SIZE = 128
TRAY_STEPS = 60  # Number of distinct progress frames


class TrayIconGenerator:
    """Generates tray icons with an animated countdown arc."""

    def __init__(self):
        self.icon_dir = tempfile.mkdtemp(prefix="jiggler-icons-")
        self._cache = {}
        self._generate_static_icon()

    def _generate_static_icon(self):
        """Generate the idle icon (full cyan ring)."""
        self.idle_icon = os.path.join(self.icon_dir, "jiggler-idle.png")
        self._render_icon(self.idle_icon, 1.0)

    def _render_icon(self, path, progress):
        """Render an icon with a progress arc. progress is 0.0 to 1.0."""
        size = ICON_SIZE
        surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, size, size)
        ctx = cairo.Context(surface)
        cx, cy = size / 2, size / 2
        radius = size / 2 - 4

        # --- Background circle ---
        ctx.arc(cx, cy, radius, 0, 2 * math.pi)
        ctx.set_source_rgb(0.176, 0.176, 0.176)  # #2d2d2d
        ctx.fill()

        # --- Cyan countdown arc (background track, dim) ---
        ctx.set_line_width(4)
        ctx.set_source_rgba(0.31, 0.76, 0.97, 0.2)  # dim cyan
        ctx.arc(cx, cy, radius, 0, 2 * math.pi)
        ctx.stroke()

        # --- Cyan countdown arc (active portion) ---
        if progress > 0:
            ctx.set_source_rgba(0.31, 0.76, 0.97, 1.0)  # #4fc3f7
            ctx.set_line_width(4)
            start_angle = -math.pi / 2  # 12 o'clock
            end_angle = start_angle + 2 * math.pi * progress
            ctx.arc(cx, cy, radius, start_angle, end_angle)
            ctx.stroke()

        # --- Mouse body ---
        mouse_w, mouse_h = 30, 40
        mouse_x = cx - mouse_w / 2
        mouse_y = cy - mouse_h / 2 + 2
        mouse_r = mouse_w / 2

        ctx.new_path()
        # Rounded rectangle for mouse
        ctx.move_to(mouse_x + mouse_r, mouse_y)
        ctx.line_to(mouse_x + mouse_w - mouse_r, mouse_y)
        ctx.arc(mouse_x + mouse_w - mouse_r, mouse_y + mouse_r, mouse_r, -math.pi / 2, 0)
        ctx.line_to(mouse_x + mouse_w, mouse_y + mouse_h - mouse_r)
        ctx.arc(mouse_x + mouse_w - mouse_r, mouse_y + mouse_h - mouse_r, mouse_r, 0, math.pi / 2)
        ctx.line_to(mouse_x + mouse_r, mouse_y + mouse_h)
        ctx.arc(mouse_x + mouse_r, mouse_y + mouse_h - mouse_r, mouse_r, math.pi / 2, math.pi)
        ctx.line_to(mouse_x, mouse_y + mouse_r)
        ctx.arc(mouse_x + mouse_r, mouse_y + mouse_r, mouse_r, math.pi, 3 * math.pi / 2)
        ctx.close_path()
        ctx.set_source_rgb(0.878, 0.878, 0.878)  # #e0e0e0
        ctx.fill_preserve()
        ctx.set_source_rgb(0.741, 0.741, 0.741)  # #bdbdbd
        ctx.set_line_width(1.5)
        ctx.stroke()

        # --- Divider line ---
        ctx.set_source_rgb(0.741, 0.741, 0.741)
        ctx.set_line_width(1.5)
        ctx.move_to(cx, mouse_y)
        ctx.line_to(cx, mouse_y + mouse_h * 0.48)
        ctx.stroke()

        # --- Scroll wheel ---
        wheel_w, wheel_h = 4, 8
        ctx.new_path()
        ctx.arc(cx, mouse_y + 10, wheel_w / 2, 0, 2 * math.pi)
        # Make it a rounded rect approximation
        wx = cx - wheel_w / 2
        wy = mouse_y + 7
        ctx.rectangle(wx, wy, wheel_w, wheel_h)
        ctx.set_source_rgb(0.459, 0.459, 0.459)  # #757575
        ctx.fill()

        surface.write_to_png(path)
        surface.finish()

    def get_icon_for_progress(self, progress):
        """Get an icon path for a given progress (0.0 to 1.0). Uses caching."""
        # Quantize to discrete steps
        step = max(0, min(TRAY_STEPS, round(progress * TRAY_STEPS)))
        if step in self._cache:
            return self._cache[step]

        path = os.path.join(self.icon_dir, f"jiggler-{step:03d}.png")
        self._render_icon(path, step / TRAY_STEPS)
        self._cache[step] = path
        return path

    def cleanup(self):
        shutil.rmtree(self.icon_dir, ignore_errors=True)


class MouseJiggler:
    def __init__(self):
        self.running = False
        self.timer_id = None
        self._step = 0
        self._countdown_remaining = 0
        self._current_interval = 0

        # Settings defaults
        self.interval = 30
        self.distance = 5
        self.pattern = "Circle"
        self.invisible = True
        self.randomize = False

        self.icon_gen = TrayIconGenerator()
        self._build_indicator()
        self._build_window()

    def _build_indicator(self):
        self.indicator = AyatanaAppIndicator3.Indicator.new(
            "mouse-jiggler",
            self.icon_gen.idle_icon,
            AyatanaAppIndicator3.IndicatorCategory.APPLICATION_STATUS,
        )
        self.indicator.set_status(AyatanaAppIndicator3.IndicatorStatus.ACTIVE)
        self.indicator.set_title("Mouse Jiggler")

        menu = Gtk.Menu()

        self.tray_toggle_item = Gtk.MenuItem(label="Start Jiggling")
        self.tray_toggle_item.connect("activate", self._on_tray_toggle)
        menu.append(self.tray_toggle_item)

        self.tray_status_item = Gtk.MenuItem(label="Status: Stopped")
        self.tray_status_item.set_sensitive(False)
        menu.append(self.tray_status_item)

        menu.append(Gtk.SeparatorMenuItem())

        show_item = Gtk.MenuItem(label="Show Window")
        show_item.connect("activate", self._on_show_window)
        menu.append(show_item)

        menu.append(Gtk.SeparatorMenuItem())

        quit_item = Gtk.MenuItem(label="Quit")
        quit_item.connect("activate", self._on_quit)
        menu.append(quit_item)

        menu.show_all()
        self.indicator.set_menu(menu)

    def _build_window(self):
        self.window = Gtk.Window(title="Mouse Jiggler")
        self.window.set_default_size(340, 360)
        self.window.set_resizable(False)
        self.window.set_position(Gtk.WindowPosition.CENTER)
        self.window.set_icon_from_file(ICON_PATH)
        self.window.set_skip_taskbar_hint(True)
        self.window.connect("delete-event", self._on_window_close)

        vbox = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        vbox.set_margin_top(10)
        vbox.set_margin_bottom(10)
        vbox.set_margin_start(12)
        vbox.set_margin_end(12)
        self.window.add(vbox)

        # --- Status ---
        status_frame = Gtk.Frame(label="Status")
        status_box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        status_box.set_margin_top(6)
        status_box.set_margin_bottom(6)
        self.status_label = Gtk.Label()
        self.status_label.set_markup('<span size="large" weight="bold" foreground="red">Stopped</span>')
        status_box.pack_start(self.status_label, True, True, 0)
        status_frame.add(status_box)
        vbox.pack_start(status_frame, False, False, 0)

        # --- Toggle Button ---
        self.toggle_btn = Gtk.Button(label="Start Jiggling")
        self.toggle_btn.connect("clicked", self._on_toggle)
        vbox.pack_start(self.toggle_btn, False, False, 0)

        # --- Settings ---
        settings_frame = Gtk.Frame(label="Settings")
        grid = Gtk.Grid()
        grid.set_row_spacing(6)
        grid.set_column_spacing(10)
        grid.set_margin_top(8)
        grid.set_margin_bottom(8)
        grid.set_margin_start(8)
        grid.set_margin_end(8)
        settings_frame.add(grid)
        vbox.pack_start(settings_frame, False, False, 0)

        # Interval
        grid.attach(Gtk.Label(label="Interval (seconds):", xalign=0), 0, 0, 1, 1)
        self.interval_spin = Gtk.SpinButton.new_with_range(1, 300, 1)
        self.interval_spin.set_value(self.interval)
        grid.attach(self.interval_spin, 1, 0, 1, 1)

        # Distance
        grid.attach(Gtk.Label(label="Move distance (px):", xalign=0), 0, 1, 1, 1)
        self.distance_spin = Gtk.SpinButton.new_with_range(1, 200, 1)
        self.distance_spin.set_value(self.distance)
        grid.attach(self.distance_spin, 1, 1, 1, 1)

        # Pattern
        grid.attach(Gtk.Label(label="Movement pattern:", xalign=0), 0, 2, 1, 1)
        self.pattern_combo = Gtk.ComboBoxText()
        for p in ["Circle", "Zigzag", "Random", "Bounce"]:
            self.pattern_combo.append_text(p)
        self.pattern_combo.set_active(0)
        grid.attach(self.pattern_combo, 1, 2, 1, 1)

        # Invisible
        self.invisible_check = Gtk.CheckButton(label="Invisible (return to original position)")
        self.invisible_check.set_active(self.invisible)
        grid.attach(self.invisible_check, 0, 3, 2, 1)

        # Randomize
        self.randomize_check = Gtk.CheckButton(label="Randomize interval (\u00b150%)")
        self.randomize_check.set_active(self.randomize)
        grid.attach(self.randomize_check, 0, 4, 2, 1)

        # --- Countdown ---
        self.countdown_label = Gtk.Label(label="")
        vbox.pack_start(self.countdown_label, False, False, 4)

        self.window.show_all()

    def _update_tray_icon(self, progress):
        """Update tray icon to reflect countdown progress."""
        icon_path = self.icon_gen.get_icon_for_progress(progress)
        self.indicator.set_icon_full(icon_path, f"Mouse Jiggler - {int(progress * 100)}%")

    def _on_toggle(self, widget):
        if self.running:
            self._stop()
        else:
            self._start()

    def _on_tray_toggle(self, widget):
        if self.running:
            self._stop()
        else:
            self._start()

    def _start(self):
        # Read current settings from UI
        self.interval = int(self.interval_spin.get_value())
        self.distance = int(self.distance_spin.get_value())
        self.pattern = self.pattern_combo.get_active_text()
        self.invisible = self.invisible_check.get_active()
        self.randomize = self.randomize_check.get_active()

        self.running = True
        self._step = 0
        self.toggle_btn.set_label("Stop Jiggling")
        self.tray_toggle_item.set_label("Stop Jiggling")
        self.status_label.set_markup('<span size="large" weight="bold" foreground="green">Running</span>')
        self.tray_status_item.set_label("Status: Running")
        self._set_controls_sensitive(False)
        self._schedule_jiggle()

    def _stop(self):
        self.running = False
        if self.timer_id is not None:
            GLib.source_remove(self.timer_id)
            self.timer_id = None
        self.toggle_btn.set_label("Start Jiggling")
        self.tray_toggle_item.set_label("Start Jiggling")
        self.status_label.set_markup('<span size="large" weight="bold" foreground="red">Stopped</span>')
        self.tray_status_item.set_label("Status: Stopped")
        self.countdown_label.set_text("")
        self._set_controls_sensitive(True)
        self._update_tray_icon(1.0)  # Full ring when stopped

    def _set_controls_sensitive(self, sensitive):
        self.interval_spin.set_sensitive(sensitive)
        self.distance_spin.set_sensitive(sensitive)
        self.pattern_combo.set_sensitive(sensitive)
        self.invisible_check.set_sensitive(sensitive)
        self.randomize_check.set_sensitive(sensitive)

    def _schedule_jiggle(self):
        if not self.running:
            return
        interval = self.interval
        if self.randomize:
            interval = max(1, int(interval * random.uniform(0.5, 1.5)))
        self._current_interval = interval
        self._countdown_remaining = interval
        self._tick_countdown()

    def _tick_countdown(self):
        if not self.running:
            return False
        if self._countdown_remaining <= 0:
            self._do_jiggle()
            self._schedule_jiggle()
            return False
        # Update tray icon with countdown progress (drains from full to empty)
        progress = self._countdown_remaining / self._current_interval
        self._update_tray_icon(progress)
        self.countdown_label.set_text(f"Next jiggle in {self._countdown_remaining}s")
        self._countdown_remaining -= 1
        self.timer_id = GLib.timeout_add(1000, self._tick_countdown)
        return False

    def _do_jiggle(self):
        dist = self.distance
        pattern = self.pattern

        if pattern == "Circle":
            dx = int(dist * math.cos(math.radians(self._step * 45)))
            dy = int(dist * math.sin(math.radians(self._step * 45)))
            self._step = (self._step + 1) % 8
        elif pattern == "Zigzag":
            dx = dist if self._step % 2 == 0 else -dist
            dy = dist if self._step % 2 == 0 else -dist
            self._step = (self._step + 1) % 2
        elif pattern == "Random":
            dx = random.randint(-dist, dist)
            dy = random.randint(-dist, dist)
        elif pattern == "Bounce":
            directions = [(dist, 0), (0, dist), (-dist, 0), (0, -dist)]
            dx, dy = directions[self._step % 4]
            self._step = (self._step + 1) % 4
        else:
            dx, dy = dist, 0

        try:
            subprocess.run(
                ["xdotool", "mousemove_relative", "--", str(dx), str(dy)],
                check=True, capture_output=True,
            )
            if self.invisible:
                subprocess.run(
                    ["xdotool", "mousemove_relative", "--", str(-dx), str(-dy)],
                    check=True, capture_output=True,
                )
        except Exception:
            pass

    def _on_window_close(self, widget, event):
        """Minimize to tray instead of closing."""
        self.window.hide()
        return True  # Prevent destruction

    def _on_show_window(self, widget):
        self.window.present()

    def _on_quit(self, widget):
        self._stop()
        self.icon_gen.cleanup()
        Gtk.main_quit()

    def run(self):
        Gtk.main()


def main():
    app = MouseJiggler()
    app.run()


if __name__ == "__main__":
    main()
