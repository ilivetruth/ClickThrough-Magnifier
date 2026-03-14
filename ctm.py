"""
ClickThrough Magnifier (CTM)

A resizable, movable screen magnifier overlay for applications with small or
non-scalable UI elements (e.g., animation toolbars). Unlike most magnifier
tools, CTM properly accounts for system DPI scaling so the magnified region
stays aligned even at screen edges. Click-through mode allows mouse input to
pass through the window to the underlying screen.

Dependencies:
    AutoHotkey v2 (https://www.autohotkey.com/v2/)
    mss      – fast screen capture
    Pillow   – image processing
    PyQt5    – GUI window and overlay
    keyboard – global hotkey support

Run using uv (recommended, installs temporary dependencies automatically):
    uv run --with mss --with Pillow --with PyQt5 --with keyboard magnify.py

Run using standard Python:
    pip install mss Pillow PyQt5 keyboard
    python magnify.py

Created by Earl B
https://ilivetruth.com
"""

import sys
import os
import time
import threading
import subprocess
import tempfile
import ctypes
import json

try:
    import mss
    from PIL import Image
    from PyQt5 import QtWidgets, QtGui, QtCore
except ImportError:
    sys.exit("Run with: uv run --with mss --with Pillow --with PyQt5 --with keyboard magnify.py")

try:
    import keyboard
    _KEYBOARD_AVAILABLE = True
except ImportError:
    _KEYBOARD_AVAILABLE = False
    print("[hotkey] 'keyboard' package not found — add --with keyboard to enable hotkeys")

user32 = ctypes.windll.user32
WDA_EXCLUDEFROMCAPTURE = 0x00000011


# When frozen by PyInstaller, __file__ is inside a temp dir — use sys.executable instead
if getattr(sys, "frozen", False):
    _base_dir = os.path.dirname(sys.executable)
else:
    _base_dir = os.path.dirname(os.path.abspath(__file__))
SETTINGS_FILE = os.path.join(_base_dir, "CTM_settings.json")
print(f"[settings] file path: {SETTINGS_FILE}")

def load_settings():
    try:
        with open(SETTINGS_FILE, "r") as f:
            return json.load(f)
    except Exception:
        return {}

def save_settings(data):
    try:
        with open(SETTINGS_FILE, "w") as f:
            json.dump(data, f, indent=2)
        print(f"[settings] saved to {SETTINGS_FILE}")
    except Exception as e:
        print(f"[settings] save FAILED: {e}")


def exclude_from_capture(hwnd):
    return bool(user32.SetWindowDisplayAffinity(hwnd, WDA_EXCLUDEFROMCAPTURE))


def find_ahk():
    candidates = [
        r"C:\Program Files\AutoHotkey\v2\AutoHotkey64.exe",
        r"C:\Program Files\AutoHotkey\v2\AutoHotkey32.exe",
        r"C:\Program Files\AutoHotkey\v2\AutoHotkey.exe",
        r"C:\Program Files\AutoHotkey\AutoHotkey64.exe",
        r"C:\Program Files\AutoHotkey\AutoHotkey.exe",
        r"C:\Program Files (x86)\AutoHotkey\v2\AutoHotkey.exe",
    ]
    for path in candidates:
        if os.path.exists(path):
            return path
    try:
        result = subprocess.run(["where", "autohotkey"], capture_output=True, text=True)
        if result.returncode == 0:
            return result.stdout.strip().splitlines()[0]
    except Exception:
        pass
    return None


AHK_EXE = find_ahk()
print(f"[ahk] {'found: ' + AHK_EXE if AHK_EXE else 'NOT FOUND — install AHK v2'}")


def send_click_ahk(sx, sy, right=False):
    if not AHK_EXE:
        print("[ahk] no AutoHotkey found")
        return
    button = "Right" if right else "Left"
    script = f"""; AHK v2
CoordMode("Mouse", "Screen")
Click("{sx} {sy} {button}")
ExitApp()
"""
    with tempfile.NamedTemporaryFile(mode='w', suffix='.ahk',
                                     delete=False, encoding='utf-8') as f:
        f.write(script)
        tmp = f.name
    try:
        proc = subprocess.Popen([AHK_EXE, tmp])
        proc.wait(timeout=3)
        print(f"[ahk] sent {button} click to ({sx},{sy})")
    except Exception as e:
        print(f"[ahk] error: {e}")
    finally:
        try:
            os.unlink(tmp)
        except Exception:
            pass



class HotkeyEdit(QtWidgets.QLineEdit):
    """A line edit that captures key combos and emits hotkey_changed."""
    hotkey_changed = QtCore.pyqtSignal()

    def __init__(self, default=""):
        super().__init__()
        self.hotkey = default
        self.setText(default)
        self.setReadOnly(True)
        self.setPlaceholderText("Click and press keys...")
        self.setToolTip("Click here then press your desired key combination")

    def focusInEvent(self, event):
        self.setText("Press keys...")
        super().focusInEvent(event)

    def focusOutEvent(self, event):
        if self.text() == "Press keys...":
            self.setText(self.hotkey)
        super().focusOutEvent(event)

    def keyPressEvent(self, event):
        key = event.key()
        if key in (QtCore.Qt.Key_Control, QtCore.Qt.Key_Shift,
                   QtCore.Qt.Key_Alt, QtCore.Qt.Key_Meta):
            return  # wait for non-modifier

        parts = []
        mods = event.modifiers()
        if mods & QtCore.Qt.ControlModifier: parts.append("ctrl")
        if mods & QtCore.Qt.AltModifier:     parts.append("alt")
        if mods & QtCore.Qt.ShiftModifier:   parts.append("shift")
        if mods & QtCore.Qt.MetaModifier:    parts.append("windows")

        key_name = QtGui.QKeySequence(key).toString().lower()
        if key_name and key_name not in ("ctrl","alt","shift","meta"):
            parts.append(key_name)

        if parts:
            self.hotkey = "+".join(parts)
            self.setText(self.hotkey)
            self.clearFocus()
            self.hotkey_changed.emit()


class SettingsPanel(QtWidgets.QWidget):
    def __init__(self, magnifier):
        super().__init__()
        self.mag = magnifier
        self.setWindowTitle("CTM - ClickThrough Magnifier Settings")
        self.setWindowFlags(QtCore.Qt.WindowStaysOnTopHint | QtCore.Qt.Window)
        self.setMinimumWidth(560)

        root = QtWidgets.QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(8)

        # ── Two-column main area ───────────────────────────────────────────
        cols = QtWidgets.QHBoxLayout()
        cols.setSpacing(16)

        def col():
            w = QtWidgets.QWidget()
            v = QtWidgets.QVBoxLayout(w)
            v.setContentsMargins(0,0,0,0)
            v.setSpacing(6)
            return w, v

        left_w,  left  = col()
        right_w, right = col()
        cols.addWidget(left_w,  1)
        cols.addWidget(right_w, 1)
        root.addLayout(cols)

        def section(layout, title):
            lbl = QtWidgets.QLabel(f"<b>{title}</b>")
            lbl.setStyleSheet("margin-top: 4px; font-size: 13px;")
            layout.addWidget(lbl)
            f = QtWidgets.QFrame()
            f.setFrameShape(QtWidgets.QFrame.HLine)
            f.setStyleSheet("color: #aaa;")
            layout.addWidget(f)

        def form_row(layout, label, widget):
            row = QtWidgets.QHBoxLayout()
            lbl = QtWidgets.QLabel(label)
            lbl.setStyleSheet("font-size: 12px;")
            lbl.setFixedWidth(120)
            row.addWidget(lbl)
            row.addWidget(widget)
            layout.addLayout(row)

        # ── LEFT: Magnification ────────────────────────────────────────────
        section(left, "Magnification")

        self.zoom_spin = QtWidgets.QDoubleSpinBox()
        self.zoom_spin.setRange(1.0, 16.0)
        self.zoom_spin.setSingleStep(0.25)
        self.zoom_spin.setValue(magnifier.zoom)
        self.zoom_spin.valueChanged.connect(self._apply)
        self.zoom_spin.valueChanged.connect(lambda: save_settings(self._snapshot()))
        form_row(left, "Zoom:", self.zoom_spin)

        self.off_x = QtWidgets.QSpinBox()
        self.off_x.setRange(-500, 500)
        self.off_x.setValue(magnifier.offset_x)
        self.off_x.valueChanged.connect(self._apply)
        self.off_x.valueChanged.connect(lambda: save_settings(self._snapshot()))
        form_row(left, "Offset X (px):", self.off_x)

        self.off_y = QtWidgets.QSpinBox()
        self.off_y.setRange(-500, 500)
        self.off_y.setValue(magnifier.offset_y)
        self.off_y.valueChanged.connect(self._apply)
        self.off_y.valueChanged.connect(lambda: save_settings(self._snapshot()))
        form_row(left, "Offset Y (px):", self.off_y)

        # ── LEFT: Click-Through ────────────────────────────────────────────
        section(left, "Click-Through")

        self.click_through = QtWidgets.QCheckBox("Enable click-through mode")

        self.click_through.setChecked(False)
        self.click_through.stateChanged.connect(self._apply)
        left.addWidget(self.click_through)

        ahk_ok = bool(AHK_EXE)
        ahk_label = QtWidgets.QLabel(f"AHK v2: {'✓ found' if ahk_ok else '✗ not found — install from autohotkey.com'}")
        ahk_label.setStyleSheet(f"color: {'green' if ahk_ok else 'red'}; font-size: 12px;")
        ahk_label.setWordWrap(True)
        left.addWidget(ahk_label)

        # ── LEFT: Click Timing (collapsible) ──────────────────────────────
        self.timing_toggle = QtWidgets.QCheckBox("▶  Advanced: Click Timing")
        self.timing_toggle.setStyleSheet("font-weight: bold;")
        self.timing_toggle.setChecked(False)
        self.timing_toggle.stateChanged.connect(self._toggle_timing)
        left.addWidget(self.timing_toggle)

        self.timing_box = QtWidgets.QWidget()
        tbl = QtWidgets.QVBoxLayout(self.timing_box)
        tbl.setContentsMargins(12, 0, 0, 0)
        tbl.setSpacing(4)

        timing_note = QtWidgets.QLabel(
            "How long the window moves off-screen during a click.\n"
            "Lower = faster, Higher = more reliable."
        )
        timing_note.setStyleSheet("font-size: 12px;")
        timing_note.setWordWrap(True)
        tbl.addWidget(timing_note)

        self.t_before = QtWidgets.QDoubleSpinBox()
        self.t_before.setRange(0.0, 1.0)
        self.t_before.setSingleStep(0.01)
        self.t_before.setDecimals(3)
        self.t_before.setValue(magnifier.t_before_click)
        self.t_before.setToolTip("Pause after moving off-screen, before the click fires")
        self.t_before.valueChanged.connect(self._apply)
        form_row(tbl, "Before click:", self.t_before)

        self.t_after = QtWidgets.QDoubleSpinBox()
        self.t_after.setRange(0.0, 1.0)
        self.t_after.setSingleStep(0.01)
        self.t_after.setDecimals(3)
        self.t_after.setValue(magnifier.t_after_click)
        self.t_after.setToolTip("Pause after the click, before moving back on-screen")
        self.t_after.valueChanged.connect(self._apply)
        form_row(tbl, "After click:", self.t_after)

        self.t_restore = QtWidgets.QDoubleSpinBox()
        self.t_restore.setRange(0.0, 1.0)
        self.t_restore.setSingleStep(0.01)
        self.t_restore.setDecimals(3)
        self.t_restore.setValue(magnifier.t_restore)
        self.t_restore.setToolTip("Pause after returning on-screen, before capture resumes")
        self.t_restore.valueChanged.connect(self._apply)
        form_row(tbl, "Restore delay:", self.t_restore)

        self.timing_box.setVisible(False)
        left.addWidget(self.timing_box)

        left.addStretch()

        # ── RIGHT: Overlay Buttons ─────────────────────────────────────────
        section(right, "Overlay Buttons")

        icon_row = QtWidgets.QHBoxLayout()
        icon_row.addWidget(QtWidgets.QLabel("<span style='font-size:12px'>Icon size:</span>"))
        self.icon_size = QtWidgets.QComboBox()
        self.icon_size.addItems(["12 px", "18 px", "24 px"])
        self.icon_size.setCurrentIndex(1)
        self.icon_size.currentIndexChanged.connect(self._apply)
        icon_row.addWidget(self.icon_size)
        icon_row.addStretch()
        right.addLayout(icon_row)

        self.show_btn = QtWidgets.QCheckBox("Show settings button (≡)")

        self.show_btn.setChecked(True)
        self.show_btn.stateChanged.connect(self._apply)
        right.addWidget(self.show_btn)

        self.show_hide_btn_chk = QtWidgets.QCheckBox("Show hide button (–)")

        self.show_hide_btn_chk.setChecked(True)
        self.show_hide_btn_chk.stateChanged.connect(self._apply)
        right.addWidget(self.show_hide_btn_chk)

        # ── RIGHT: Hotkeys ─────────────────────────────────────────────────
        section(right, "Hotkeys")

        hotkey_note = QtWidgets.QLabel(
            "Click a field and press your key combo.\n"
            "Avoid Ctrl+Win+M (reserved by Windows).\n"
            "Try: Ctrl+1, Ctrl+2, Alt+F1, Alt+F2"
        )
        hotkey_note.setStyleSheet("font-size: 12px;")
        hotkey_note.setWordWrap(True)
        right.addWidget(hotkey_note)

        self.hk_clickthrough = HotkeyEdit("ctrl+1")
        self.hk_clickthrough.hotkey_changed.connect(self._reregister_hotkeys)
        form_row(right, "Click-through:", self.hk_clickthrough)

        self.hk_visibility = HotkeyEdit("ctrl+2")
        self.hk_visibility.hotkey_changed.connect(self._reregister_hotkeys)
        form_row(right, "Hide/show:", self.hk_visibility)

        right.addStretch()

        # ── Bottom bar ─────────────────────────────────────────────────────
        sep = QtWidgets.QFrame()
        sep.setFrameShape(QtWidgets.QFrame.HLine)
        sep.setStyleSheet("color: #aaa;")
        root.addWidget(sep)

        bottom = QtWidgets.QHBoxLayout()

        reset_btn = QtWidgets.QPushButton("Reset to Defaults")
        reset_btn.clicked.connect(self._reset_defaults)
        bottom.addWidget(reset_btn)

        show_mag_btn = QtWidgets.QPushButton("Show Magnifier")
        show_mag_btn.clicked.connect(self._show_magnifier)
        bottom.addWidget(show_mag_btn)

        bottom.addStretch()

        minimize_btn = QtWidgets.QPushButton("Minimize to Tray")
        minimize_btn.clicked.connect(self.hide)
        bottom.addWidget(minimize_btn)

        quit_btn = QtWidgets.QPushButton("Quit")
        quit_btn.clicked.connect(magnifier.do_quit)
        bottom.addWidget(quit_btn)

        root.addLayout(bottom)

        # ── About ──────────────────────────────────────────────────────────
        about = QtWidgets.QLabel(
            "<div style='text-align:center; padding: 2px 0;'>"
            "<b>ClickThrough Magnifier (CTM)</b> &nbsp; v1.00 &nbsp;|&nbsp; "
            "Created by <b>Earl B</b> &nbsp;|&nbsp; "
            "<a href='https://ilivetruth.com'>ilivetruth.com</a>"
            "</div>"
        )
        about.setAlignment(QtCore.Qt.AlignCenter)
        about.setOpenExternalLinks(True)
        about.setStyleSheet("font-size: 12px; padding: 2px;")
        root.addWidget(about)

    def _toggle_timing(self, state):
        visible = bool(state)
        self.timing_box.setVisible(visible)
        self.timing_toggle.setText(
            ("▼" if visible else "▶") + "  Advanced: Click Timing"
        )
        self.adjustSize()

    def _reset_defaults(self):
        self.zoom_spin.setValue(2.0)
        self.off_x.setValue(0)
        self.off_y.setValue(0)
        self.t_before.setValue(0.05)
        self.t_after.setValue(0.05)
        self.t_restore.setValue(0.10)
        self.icon_size.setCurrentIndex(1)
        self.show_btn.setChecked(True)
        self.show_hide_btn_chk.setChecked(True)
        self.hk_clickthrough.hotkey = "ctrl+1"
        self.hk_clickthrough.setText("ctrl+1")
        self.hk_visibility.hotkey = "ctrl+2"
        self.hk_visibility.setText("ctrl+2")
        self._reregister_hotkeys()
        self.mag.resize(400, 120)
        self.mag.move(600, 400)
        save_settings({})

    def _show_magnifier(self):
        if not self.mag._visible:
            self.mag._toggle_visibility()

    def _snapshot(self):
        return {
            "zoom":      self.mag.zoom,
            "offset_x":  self.mag.offset_x,
            "offset_y":  self.mag.offset_y,
            "overlay_w": self.mag.width(),
            "overlay_h": self.mag.height(),
            "win_x":     self.mag.x(),
            "win_y":     self.mag.y(),
        }

    def closeEvent(self, event):
        self.hide()
        event.ignore()

    def toggle_click_through(self):
        self.click_through.setChecked(not self.click_through.isChecked())

    def _reregister_hotkeys(self):
        self.mag._register_hotkeys(
            self.hk_clickthrough.hotkey,
            self.hk_visibility.hotkey,
        )

    def _apply(self):
        self.mag.zoom              = self.zoom_spin.value()
        self.mag.offset_x          = self.off_x.value()
        self.mag.offset_y          = self.off_y.value()
        self.mag.show_settings_btn = self.show_btn.isChecked()
        self.mag.show_hide_btn     = self.show_hide_btn_chk.isChecked()
        self.mag.t_before_click    = self.t_before.value()
        self.mag.t_after_click     = self.t_after.value()
        self.mag.t_restore         = self.t_restore.value()
        sizes = [12, 18, 24]
        self.mag.btn_size          = sizes[self.icon_size.currentIndex()]
        ct = self.click_through.isChecked()
        self.mag.set_click_through_mode(ct)
        self.mag.update()


class MagnifierWindow(QtWidgets.QWidget):
    frame_ready       = QtCore.pyqtSignal(QtGui.QPixmap)
    do_show_sig       = QtCore.pyqtSignal()
    toggle_ct_sig     = QtCore.pyqtSignal()  # toggle click-through from hotkey thread
    toggle_vis_sig    = QtCore.pyqtSignal()  # toggle visibility from hotkey thread

    def __init__(self):
        super().__init__()
        # Load persisted settings
        _s = load_settings()
        self.overlay_w       = _s.get("overlay_w", 400)
        self.overlay_h       = _s.get("overlay_h", 120)
        self.zoom            = _s.get("zoom", 2.0)
        self.offset_x        = _s.get("offset_x", 0)
        self.offset_y        = _s.get("offset_y", 0)
        self._click_through  = False
        self._pixmap         = None
        self._drag_pos       = None
        self._resizing       = False
        self._res_start_pos  = None
        self._res_start_size = None
        self._running        = True
        self._hidden         = False
        self.show_settings_btn = True
        self.show_hide_btn     = True
        self._visible          = True
        self.btn_size          = 18
        # Click-through timing (seconds)
        self.t_before_click    = 0.05  # pause after moving off-screen, before click
        self.t_after_click     = 0.05  # pause after click, before moving back
        self.t_restore         = 0.10  # pause after moving back, before unblocking capture

        self.setWindowFlags(
            QtCore.Qt.FramelessWindowHint |
            QtCore.Qt.WindowStaysOnTopHint |
            QtCore.Qt.Tool
        )
        self.setAttribute(QtCore.Qt.WA_OpaquePaintEvent, True)
        self.resize(self.overlay_w, self.overlay_h)
        _pos = load_settings()
        self.move(_pos.get("win_x", 600), _pos.get("win_y", 400))
        self.show()

        self._hwnd = int(self.winId())
        exclude_from_capture(self._hwnd)

        self.frame_ready.connect(self._on_frame)
        self.do_show_sig.connect(self._do_show)

        self.settings = SettingsPanel(self)
        self.settings.show()

        # Connect toggle signal (safe cross-thread UI update)
        self.toggle_ct_sig.connect(self.settings.toggle_click_through)
        self.toggle_vis_sig.connect(self._toggle_visibility)

        # System tray icon
        self._setup_tray()

        # Register hotkeys using defaults from settings panel
        self._register_hotkeys("ctrl+1", "ctrl+2")

        self._thread = threading.Thread(target=self._capture_loop, daemon=True)
        self._thread.start()

    def set_click_through_mode(self, enabled):
        self._click_through = enabled
        self.update()


    def _make_icon(self, color_hex="#00AAFF"):
        """Generate a simple colored square as the app icon."""
        img = QtGui.QImage(32, 32, QtGui.QImage.Format_ARGB32)
        img.fill(QtGui.QColor(0, 0, 0, 0))
        p = QtGui.QPainter(img)
        p.setBrush(QtGui.QColor(color_hex))
        p.setPen(QtCore.Qt.NoPen)
        p.drawRoundedRect(2, 2, 28, 28, 6, 6)
        p.setPen(QtGui.QColor("white"))
        p.setFont(QtGui.QFont("Arial", 14, QtGui.QFont.Bold))
        p.drawText(img.rect(), QtCore.Qt.AlignCenter, "M")
        p.end()
        return QtGui.QIcon(QtGui.QPixmap.fromImage(img))

    def _setup_tray(self):
        """Set up system tray icon with context menu."""
        self._tray = QtWidgets.QSystemTrayIcon(self._make_icon(), parent=self)
        self._tray.setToolTip("ClickThrough Magnifier")

        menu = QtWidgets.QMenu()
        self._tray_show_action = menu.addAction("Hide Magnifier")
        self._tray_show_action.triggered.connect(self._toggle_visibility)
        menu.addSeparator()
        ct_action = menu.addAction("Toggle Click-Through  (Ctrl+Shift+C)")
        ct_action.triggered.connect(self.settings.toggle_click_through)
        menu.addSeparator()
        settings_action = menu.addAction("Settings")
        settings_action.triggered.connect(self._open_settings)
        menu.addSeparator()
        quit_action = menu.addAction("Quit")
        quit_action.triggered.connect(self.do_quit)

        self._tray.setContextMenu(menu)
        self._tray.activated.connect(self._tray_activated)
        self._tray.show()

    def _tray_activated(self, reason):
        if reason == QtWidgets.QSystemTrayIcon.DoubleClick:
            self._toggle_visibility()
        elif reason == QtWidgets.QSystemTrayIcon.Trigger:  # single click
            self._toggle_visibility()

    @QtCore.pyqtSlot()
    def _toggle_visibility(self):
        if self._visible:
            self._visible = False
            # Use opacity=0 — window stays alive so WDA_EXCLUDEFROMCAPTURE is never reset
            self.setWindowOpacity(0.0)
            self._tray_show_action.setText("Show Magnifier")
            self._tray.setIcon(self._make_icon("#555555"))
        else:
            self._visible = True
            self.setWindowOpacity(1.0)
            self.raise_()
            self._tray_show_action.setText("Hide Magnifier")
            self._tray.setIcon(self._make_icon("#00AAFF"))

    def _map_to_screen(self, click_x, click_y):
        ww    = self.width()
        wh    = self.height()
        src_w = ww / self.zoom
        src_h = wh / self.zoom
        cap_x = self.x() + (ww - src_w) / 2 + self.offset_x
        cap_y = self.y() + (wh - src_h) / 2 + self.offset_y
        sx    = int(cap_x + (click_x / ww) * src_w)
        sy    = int(cap_y + (click_y / wh) * src_h)
        print(f"[map] click=({click_x},{click_y}) -> screen=({sx},{sy})")
        return sx, sy

    @QtCore.pyqtSlot()
    def _do_show(self):
        self.raise_()

    def _click_thread(self, sx, sy, right):
        """Move window off-screen, click, move back — avoids all WDA/DWM issues."""
        SWP_NOACTIVATE = 0x0010
        SWP_NOZORDER   = 0x0004
        SWP_NOSIZE     = 0x0001
        flags = SWP_NOACTIVATE | SWP_NOZORDER | SWP_NOSIZE

        wx, wy = self.x(), self.y()
        ww, wh = self.width(), self.height()

        self._hidden = True
        self._logged_skip = False
        print(f'[click] moving off-screen from ({wx},{wy})')

        # Move far off-screen so it's not in the way of the click
        user32.SetWindowPos(self._hwnd, 0, -9999, -9999, 0, 0, flags)
        time.sleep(self.t_before_click)

        send_click_ahk(sx, sy, right)
        time.sleep(self.t_after_click)

        # Move back to exact original position
        user32.SetWindowPos(self._hwnd, 0, wx, wy, 0, 0, flags)
        self.do_show_sig.emit()
        time.sleep(self.t_restore)
        self._hidden = False
        self._logged_black = False
        print(f'[restore] back at ({wx},{wy})')

    def _register_hotkeys(self, hk_ct, hk_vis):
        if not _KEYBOARD_AVAILABLE:
            return
        try:
            keyboard.unhook_all_hotkeys()
        except Exception:
            pass
        try:
            keyboard.add_hotkey(hk_ct,  lambda: self.toggle_ct_sig.emit())
            keyboard.add_hotkey(hk_vis, lambda: self.toggle_vis_sig.emit())
            print(f"[hotkey] click-through={hk_ct}  hide/show={hk_vis}")
        except Exception as e:
            print(f"[hotkey] failed: {e}")

    def do_quit(self):
        save_settings({
            "zoom":      self.zoom,
            "offset_x":  self.offset_x,
            "offset_y":  self.offset_y,
            "overlay_w": self.width(),
            "overlay_h": self.height(),
            "win_x":     self.x(),
            "win_y":     self.y(),
        })
        self._running = False
        self._thread.join(timeout=1.0)
        QtWidgets.QApplication.quit()

    def _capture_loop(self):
        sct = mss.mss()
        monitor = sct.monitors[1]
        while self._running:
            try:
                raw    = sct.grab(monitor)
                screen = Image.frombytes("RGB", (raw.width, raw.height),
                                         raw.bgra, "raw", "BGRX")
                wx = self.x(); wy = self.y()
                ww = self.width(); wh = self.height()
                src_w = max(1, int(ww / self.zoom))
                src_h = max(1, int(wh / self.zoom))
                left  = wx + (ww - src_w) // 2 + self.offset_x
                top   = wy + (wh - src_h) // 2 + self.offset_y
                sw, sh = screen.size
                left = max(0, min(left, sw - src_w))
                top  = max(0, min(top,  sh - src_h))
                region = screen.crop((left, top, left + src_w, top + src_h))
                region = region.resize((ww, wh), Image.NEAREST)
                data   = region.tobytes("raw", "RGB")
                qimg   = QtGui.QImage(data, ww, wh, ww * 3, QtGui.QImage.Format_RGB888)
                if not self._hidden:
                    # Check if the captured region is black (DWM recomposite lag)
                    # Sample a few pixels to detect all-black frames
                    # Sample center pixel brightness to detect black frames
                    cx, cy = region.width // 2, region.height // 2
                    r, g, b = region.getpixel((cx, cy))
                    brightness = r + g + b
                    if brightness < 10:
                        # Black frame — DWM hasn't recomposited yet, skip it
                        if not getattr(self, '_logged_black', False):
                            print(f'[capture] skipping black frame post-restore')
                            self._logged_black = True
                    else:
                        self._logged_black = False
                        self.frame_ready.emit(QtGui.QPixmap.fromImage(qimg.copy()))
                else:
                    if not getattr(self, '_logged_skip', False):
                        print(f'[capture] skipping frame while hidden')
                        self._logged_skip = True
            except Exception as e:
                if self._running:
                    print(f"capture error: {e}")
            time.sleep(0.033)

    @QtCore.pyqtSlot(QtGui.QPixmap)
    def _on_frame(self, pixmap):
        self._pixmap = pixmap
        self.update()

    def paintEvent(self, event):
        painter = QtGui.QPainter(self)
        if self._pixmap:
            painter.drawPixmap(0, 0, self._pixmap)
        else:
            painter.fillRect(self.rect(), QtGui.QColor(0, 0, 0))
        color = QtGui.QColor(0, 255, 100) if self._click_through else QtGui.QColor(0, 170, 255)
        painter.setPen(QtGui.QPen(color, 2))
        painter.drawRect(1, 1, self.width()-2, self.height()-2)

        if not self._click_through:
            # Resize handle — bottom right
            painter.fillRect(self.width()-self.btn_size, self.height()-self.btn_size, self.btn_size, self.btn_size, color)
            # Settings button — bottom left (≡ icon)
            if self.show_settings_btn:
                painter.fillRect(0, self.height()-self.btn_size, self.btn_size, self.btn_size, QtGui.QColor(60, 60, 60, 180))
                painter.setPen(QtGui.QColor(200, 200, 200))
                for i in range(3):
                    y = self.height() - self.btn_size + 4 + i * (self.btn_size // 5)
                    painter.drawLine(3, y, self.btn_size - 3, y)
            # Hide button — top right (– icon)
            if self.show_hide_btn:
                painter.fillRect(self.width()-self.btn_size, 0, self.btn_size, self.btn_size, QtGui.QColor(60, 60, 60, 180))
                painter.setPen(QtGui.QColor(200, 200, 200))
                painter.drawLine(self.width()-self.btn_size+3, self.btn_size//2, self.width()-3, self.btn_size//2)

    def mouseDoubleClickEvent(self, event):
        if event.button() == QtCore.Qt.LeftButton:
            # Double-click anywhere opens settings
            self._open_settings()

    def _open_settings(self):
        self.settings.show()
        self.settings.raise_()

    def mousePressEvent(self, event):
        if self._click_through:
            sx, sy = self._map_to_screen(event.pos().x(), event.pos().y())
            right  = event.button() == QtCore.Qt.RightButton
            threading.Thread(
                target=self._click_thread, args=(sx, sy, right), daemon=True
            ).start()
            return
        if event.button() == QtCore.Qt.LeftButton:
            # Hide button — top right
            if self.show_hide_btn:
                hide_btn = QtCore.QRect(self.width()-self.btn_size, 0, self.btn_size, self.btn_size)
                if hide_btn.contains(event.pos()):
                    self._toggle_visibility()
                    return
            # Settings button — bottom left
            if self.show_settings_btn:
                settings_btn = QtCore.QRect(0, self.height()-self.btn_size, self.btn_size, self.btn_size)
                if settings_btn.contains(event.pos()):
                    self._open_settings()
                    return
            handle = QtCore.QRect(self.width()-self.btn_size, self.height()-self.btn_size, self.btn_size, self.btn_size)
            if handle.contains(event.pos()):
                self._resizing       = True
                self._res_start_pos  = event.globalPos()
                self._res_start_size = (self.width(), self.height())
            else:
                self._drag_pos = event.globalPos() - self.frameGeometry().topLeft()

    def mouseMoveEvent(self, event):
        if self._click_through:
            return
        if self._resizing and self._res_start_pos:
            d = event.globalPos() - self._res_start_pos
            self.resize(max(100, self._res_start_size[0] + d.x()),
                        max(30,  self._res_start_size[1] + d.y()))
        elif self._drag_pos:
            self.move(event.globalPos() - self._drag_pos)

    def mouseReleaseEvent(self, event):
        if self._click_through:
            return
        self._drag_pos = None
        self._resizing = False

    def wheelEvent(self, event):
        if self._click_through:
            return
        delta = event.angleDelta().y()
        self.zoom = round(min(16.0, max(1.0, self.zoom + (0.25 if delta > 0 else -0.25))), 2)
        if self.settings:
            self.settings.zoom_spin.setValue(self.zoom)

    def keyPressEvent(self, event):
        if event.key() == QtCore.Qt.Key_Escape:
            self.do_quit()

    def closeEvent(self, event):
        self.do_quit()
        event.accept()


if __name__ == "__main__":
    print("ClickThrough Magnifier")
    print("Run with: uv run --with mss --with Pillow --with PyQt5 magnify.py\n")
    app = QtWidgets.QApplication(sys.argv)
    win = MagnifierWindow()
    code = app.exec_()
    os._exit(code)