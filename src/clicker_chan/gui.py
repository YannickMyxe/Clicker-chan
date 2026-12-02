"""Modern PySide6 desktop interface for Clicker-Chan."""

from __future__ import annotations

import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from .hotkeys import GlobalHotkeys


APP_STYLESHEET = """
QMainWindow {
    background: #10131d;
    color: #edf0f7;
}

QWidget#centralWidget {
    background: #10131d;
    color: #edf0f7;
}

QLabel {
    background: transparent;
    color: #edf0f7;
}
QFrame#card {
    background: #191f2d;
    border: 1px solid #2b3448;
    border-radius: 16px;
}
QLabel#eyebrow {
    color: #929cb1;
    font-size: 9pt;
    font-weight: 700;
    letter-spacing: 1px;
}
QLabel#appTitle {
    color: #f5f6fb;
    font-size: 18pt;
    font-weight: 800;
}
QLabel#subtitle, QLabel#muted {
    color: #9da8bc;
}
QLabel#statusTitle {
    color: #f5f6fb;
    font-size: 25pt;
    font-weight: 800;
}
QLabel#statusDot {
    color: #8d7aff;
    font-size: 13pt;
}
QLabel#hotkeyBadge {
    background: #242d40;
    color: #b8c2d5;
    border-radius: 9px;
    padding: 7px 10px;
    font-size: 8pt;
    font-weight: 700;
}
QPushButton {
    border: 0;
    border-radius: 10px;
    padding: 10px 14px;
    font-weight: 700;
}
QPushButton#primaryButton {
    background: #7865ed;
    color: white;
    padding: 15px;
    font-size: 11pt;
}
QPushButton#primaryButton:hover {
    background: #8877fa;
}
QPushButton#primaryButton[active="true"] {
    background: #bd5269;
}
QPushButton#primaryButton[active="true"]:hover {
    background: #d26078;
}
QPushButton#primaryButton:disabled {
    background: #3a4050;
    color: #9299a8;
}
QPushButton#modeButton {
    background: #242d40;
    color: #bdc7da;
    border: 1px solid #303b52;
}
QPushButton#modeButton:hover {
    background: #2b3650;
}
QPushButton#modeButton:checked {
    background: #403775;
    color: #ffffff;
    border: 1px solid #8b7bfa;
}
QSlider::groove:horizontal {
    height: 6px;
    background: #30394d;
    border-radius: 3px;
}
QSlider::sub-page:horizontal {
    background: #7865ed;
    border-radius: 3px;
}
QSlider::handle:horizontal {
    background: #ffffff;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}
QSlider::handle:horizontal:hover {
    background: #c9c1ff;
}
"""


def make_card() -> tuple[QFrame, QVBoxLayout]:
    card = QFrame()
    card.setObjectName("card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(18, 17, 18, 17)
    layout.setSpacing(12)
    return card, layout


def make_keycap(text: str) -> QLabel:
    label = QLabel(text)
    label.setAlignment(Qt.AlignmentFlag.AlignCenter)
    label.setStyleSheet(
        "QLabel { background: #2a3347; color: #f5f6fb; "
        "border: 1px solid #39445b; border-radius: 7px; "
        "padding: 5px 9px; font-size: 9pt; font-weight: 700; }"
    )
    return label


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()

        self.setWindowTitle("Clicker-Chan")
        self.setMinimumSize(500, 600)
        self.resize(560, 800)

        # Import only after QApplication has initialized.
        from .engine import AutoClicker

        self.engine = AutoClicker(interval_ms=10, mode="click")
        self.hotkeys = GlobalHotkeys(self)
        self._shown_error: str | None = None

        self._build_ui()
        self._connect_signals()

        self.engine.start()
        self.hotkeys.start()

        self.refresh_timer = QTimer(self)
        self.refresh_timer.setInterval(100)
        self.refresh_timer.timeout.connect(self.refresh_ui)
        self.refresh_timer.start()

        self.refresh_ui()

    def _build_ui(self) -> None:
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        central = QWidget()
        central.setObjectName("centralWidget")

        scroll.setWidget(central)
        self.setCentralWidget(scroll)

        root = QVBoxLayout(central)
        root.setContentsMargins(26, 22, 26, 22)
        root.setSpacing(15)

        # Header
        header = QHBoxLayout()
        logo = QLabel("↗")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)
        logo.setFixedSize(44, 44)
        logo.setStyleSheet(
            "QLabel { background: #7865ed; color: white; "
            "border-radius: 13px; font-size: 23pt; font-weight: 800; }"
        )

        title_stack = QVBoxLayout()
        title_stack.setSpacing(1)
        title = QLabel("CLICKER-CHAN")
        title.setObjectName("appTitle")
        subtitle = QLabel("DESKTOP AUTOMATION")
        subtitle.setObjectName("eyebrow")
        title_stack.addWidget(title)
        title_stack.addWidget(subtitle)

        self.hotkey_badge = QLabel("REGISTERING HOTKEYS")
        self.hotkey_badge.setObjectName("hotkeyBadge")
        self.hotkey_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header.addWidget(logo)
        header.addSpacing(10)
        header.addLayout(title_stack)
        header.addStretch(1)
        header.addWidget(self.hotkey_badge)
        root.addLayout(header)

        # Status and primary action
        status_card, status_layout = make_card()

        status_row = QHBoxLayout()
        status_caption = QLabel("CLICKER STATUS")
        status_caption.setObjectName("eyebrow")
        status_row.addWidget(status_caption)
        status_row.addStretch(1)
        self.status_dot = QLabel("●")
        self.status_dot.setObjectName("statusDot")
        status_row.addWidget(self.status_dot)
        status_layout.addLayout(status_row)

        self.status_title = QLabel("STOPPED")
        self.status_title.setObjectName("statusTitle")
        self.status_description = QLabel("Ready when you are.")
        self.status_description.setObjectName("muted")
        status_layout.addWidget(self.status_title)
        status_layout.addWidget(self.status_description)

        self.primary_button = QPushButton("START CLICKER")
        self.primary_button.setObjectName("primaryButton")
        self.primary_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.primary_button.clicked.connect(self.toggle_clicker)
        status_layout.addSpacing(3)
        status_layout.addWidget(self.primary_button)

        root.addWidget(status_card)

        # Mode selection
        mode_card, mode_layout = make_card()
        mode_heading = QLabel("CLICK BEHAVIOR")
        mode_heading.setObjectName("eyebrow")
        mode_layout.addWidget(mode_heading)

        mode_row = QHBoxLayout()
        mode_row.setSpacing(9)

        self.click_mode_button = QPushButton("Repeated click")
        self.click_mode_button.setObjectName("modeButton")
        self.click_mode_button.setCheckable(True)

        self.hold_mode_button = QPushButton("Hold button")
        self.hold_mode_button.setObjectName("modeButton")
        self.hold_mode_button.setCheckable(True)

        self.mode_group = QButtonGroup(self)
        self.mode_group.setExclusive(True)
        self.mode_group.addButton(self.click_mode_button)
        self.mode_group.addButton(self.hold_mode_button)
        self.click_mode_button.setChecked(True)

        self.click_mode_button.clicked.connect(lambda: self.engine.set_mode("click"))
        self.hold_mode_button.clicked.connect(lambda: self.engine.set_mode("hold"))

        mode_row.addWidget(self.click_mode_button)
        mode_row.addWidget(self.hold_mode_button)
        mode_layout.addLayout(mode_row)

        root.addWidget(mode_card)

        # Click interval
        interval_card, interval_layout = make_card()
        interval_header = QHBoxLayout()

        interval_title = QLabel("CLICK INTERVAL")
        interval_title.setObjectName("eyebrow")

        self.interval_value = QLabel("10 ms")
        self.interval_value.setStyleSheet(
            "color: #c9c1ff; font-size: 14pt; font-weight: 800;"
        )

        interval_header.addWidget(interval_title)
        interval_header.addStretch(1)
        interval_header.addWidget(self.interval_value)
        interval_layout.addLayout(interval_header)

        self.interval_slider = QSlider(Qt.Orientation.Horizontal)
        self.interval_slider.setRange(1, 1000)
        self.interval_slider.setValue(10)
        self.interval_slider.setSingleStep(1)
        self.interval_slider.valueChanged.connect(self.change_interval)
        interval_layout.addWidget(self.interval_slider)

        interval_limits = QHBoxLayout()
        min_label = QLabel("1 ms")
        max_label = QLabel("1000 ms")
        min_label.setObjectName("muted")
        max_label.setObjectName("muted")
        interval_limits.addWidget(min_label)
        interval_limits.addStretch(1)
        interval_limits.addWidget(max_label)
        interval_layout.addLayout(interval_limits)

        self.interval_note = QLabel("Delay between repeated clicks.")
        self.interval_note.setObjectName("muted")
        interval_layout.addWidget(self.interval_note)

        root.addWidget(interval_card)

        # Keyboard shortcuts
        shortcuts_card, shortcuts_layout = make_card()
        shortcuts_title = QLabel("GLOBAL SHORTCUTS")
        shortcuts_title.setObjectName("eyebrow")
        shortcuts_layout.addWidget(shortcuts_title)

        shortcut_rows = (
            ("Start / Stop", "CTRL", "+", "O"),
            ("Switch mode", "CTRL", "+", "M"),
            ("Exit application", "CTRL", "+", "P"),
        )

        for description, modifier, plus, key in shortcut_rows:
            row = QHBoxLayout()
            text = QLabel(description)
            text.setObjectName("muted")
            row.addWidget(text)
            row.addStretch(1)
            row.addWidget(make_keycap(modifier))
            plus_label = QLabel(plus)
            plus_label.setObjectName("muted")
            row.addWidget(plus_label)
            row.addWidget(make_keycap(key))
            shortcuts_layout.addLayout(row)

        root.addWidget(shortcuts_card)

        footer = QLabel(
            "Move the cursor to a screen corner to trigger PyAutoGUI's failsafe."
        )
        footer.setObjectName("muted")
        footer.setAlignment(Qt.AlignmentFlag.AlignCenter)
        footer.setWordWrap(True)
        root.addWidget(footer)

    def _connect_signals(self) -> None:
        self.hotkeys.start_stop.connect(self.toggle_clicker)
        self.hotkeys.switch_mode.connect(self.switch_mode)
        self.hotkeys.exit_requested.connect(self.close)
        self.hotkeys.ready.connect(self.on_hotkeys_ready)
        self.hotkeys.error.connect(self.on_hotkeys_error)

    def toggle_clicker(self) -> None:
        self.engine.toggle()
        self.refresh_ui()

    def switch_mode(self) -> None:
        state = self.engine.snapshot()
        next_mode = "hold" if state["mode"] == "click" else "click"
        self.engine.set_mode(next_mode)
        self.refresh_ui()

    def change_interval(self, value: int) -> None:
        self.engine.set_interval(value)
        self.interval_value.setText(f"{value} ms")

    def on_hotkeys_ready(self) -> None:
        self.hotkey_badge.setText("GLOBAL HOTKEYS ACTIVE")
        self.hotkey_badge.setToolTip(
            "Ctrl+O: start/stop | Ctrl+M: switch mode | Ctrl+P: exit"
        )

    def on_hotkeys_error(self, message: str) -> None:
        self.hotkey_badge.setText("HOTKEYS UNAVAILABLE")
        self.hotkey_badge.setToolTip(message)
        QMessageBox.warning(
            self,
            "Global hotkeys unavailable",
            f"{message}\n\nYou can still use the buttons in the window.",
        )

    def refresh_ui(self) -> None:
        state = self.engine.snapshot()
        running = bool(state["running"])
        paused = bool(state["paused"])
        mode = str(state["mode"])
        interval_ms = int(state["interval_ms"])
        shutdown = bool(state["shutdown"])
        last_error = state["last_error"]

        if running and paused:
            self.status_title.setText("PAUSED")
            self.status_description.setText("Switch to another application to resume.")

        elif running and mode == "hold":
            self.status_title.setText("RUNNING")
            self.status_description.setText("Left mouse button is being held.")

        elif running:
            self.status_title.setText("RUNNING")
            self.status_description.setText(
                f"Repeated clicks with a {interval_ms} ms interval."
            )

        else:
            self.status_title.setText("STOPPED")
            self.status_description.setText("Ready when you are.")

        if paused:
            dot_color = "#e5b85c"
        elif running:
            dot_color = "#4fd39a"
        else:
            dot_color = "#777f91"

        self.status_dot.setStyleSheet(f"color: {dot_color}; font-size: 13pt;")

        if last_error:
            self.status_description.setText(str(last_error))

        elif running and paused:
            self.status_description.setText(
                "Switch to another application to resume."
            )

        elif running and mode == "hold":
            self.status_description.setText(
                "Left mouse button is being held."
            )

        elif running:
            self.status_description.setText(
                f"Repeated clicks with a {interval_ms} ms interval."
            )

        else:
            self.status_description.setText("Ready when you are.")

        self.primary_button.setText("STOP CLICKER" if running else "START CLICKER")
        self.primary_button.setProperty("active", running)
        self.primary_button.style().unpolish(self.primary_button)
        self.primary_button.style().polish(self.primary_button)
        self.primary_button.setEnabled(not shutdown)

        self.click_mode_button.setChecked(mode == "click")
        self.hold_mode_button.setChecked(mode == "hold")

        self.interval_slider.blockSignals(True)
        self.interval_slider.setValue(interval_ms)
        self.interval_slider.blockSignals(False)
        self.interval_value.setText(f"{interval_ms} ms")
        self.interval_slider.setEnabled(mode == "click" and not shutdown)
        self.interval_note.setText(
            "Delay between repeated clicks."
            if mode == "click"
            else "The interval is used only in repeated-click mode."
        )

        if last_error and last_error != self._shown_error:
            self._shown_error = str(last_error)
            QMessageBox.critical(
                self,
                "Clicker engine stopped",
                f"The clicker stopped safely because of an error:\n\n{last_error}",
            )

    def closeEvent(self, event) -> None:
        self.refresh_timer.stop()

        self.engine.stop()
        if self.engine.is_alive():
            self.engine.join(timeout=2)

        if self.hotkeys.isRunning():
            self.hotkeys.requestInterruption()
            self.hotkeys.wait(1500)

        event.accept()


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("Clicker-Chan")
    app.setStyle("Fusion")
    app.setStyleSheet(APP_STYLESHEET)

    window = MainWindow()
    window.show()

    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
