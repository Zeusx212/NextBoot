"""
Confirmation and countdown reboot modal for NextBoot 2.0 (PySide6).
Supports immediate reboot, 10-second countdown with abort, and apply-for-later queuing.
"""

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QProgressBar,
    QMessageBox,
    QFrame,
)

from core.os_detector import OSEntry
from core.boot_manager import BootManager
from ui.theme import Theme
from ui.icons import IconRenderer


class RebootDialog(QDialog):
    """Modal dialog confirming one-time OS switch and restart options."""

    def __init__(self, entry: OSEntry, boot_manager: BootManager, parent=None):
        super().__init__(parent)
        self.entry = entry
        self.boot_manager = boot_manager
        self.seconds_left = 10
        self.countdown_timer = QTimer(self)
        self.countdown_timer.setInterval(1000)
        self.countdown_timer.timeout.connect(self._tick)

        self.setWindowTitle(f"Switch to {entry.name}")
        self.setMinimumWidth(470)
        self.setModal(True)

        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 22, 24, 20)
        root.setSpacing(14)

        # Header Card
        hdr = QFrame(self)
        hdr.setObjectName("Card")
        hdr_layout = QHBoxLayout(hdr)
        hdr_layout.setContentsMargins(14, 14, 14, 14)
        hdr_layout.setSpacing(14)

        icon_lbl = QLabel(hdr)
        icon_lbl.setPixmap(IconRenderer.get_os_pixmap(self.entry.os_family, 44))
        icon_lbl.setFixedSize(44, 44)
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        hdr_layout.addWidget(icon_lbl)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(3)
        title = QLabel(f"Boot into {self.entry.name}", hdr)
        title.setStyleSheet("font-size: 15px; font-weight: 700; color: #f8fafc; background: transparent; border: none;")
        sub = QLabel("Non-destructive one-time boot: permanent boot priority remains unchanged.", hdr)
        sub.setWordWrap(True)
        sub.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        txt_col.addWidget(title)
        txt_col.addWidget(sub)
        hdr_layout.addLayout(txt_col, 1)

        root.addWidget(hdr)

        # Target Details
        details = QLabel(
            f"Identifier: {self.entry.identifier}\n"
            f"Loader Path: {self.entry.path or 'Default Firmware Target'}",
            self,
        )
        details.setStyleSheet(
            f"font-family: {Theme.FONT_MONO}; font-size: 11px; color: {Theme.TEXT_SECONDARY}; padding: 4px 2px;"
        )
        details.setWordWrap(True)
        root.addWidget(details)

        # Countdown Progress Area (Hidden until 10s mode triggered)
        self.countdown_box = QFrame(self)
        self.countdown_box.setObjectName("CardInner")
        c_layout = QVBoxLayout(self.countdown_box)
        c_layout.setContentsMargins(12, 10, 12, 10)
        c_layout.setSpacing(6)

        self.countdown_lbl = QLabel("Restarting in 10 seconds...", self.countdown_box)
        self.countdown_lbl.setStyleSheet(f"font-weight: 600; color: {Theme.ACCENT_AMBER_LIGHT}; background: transparent; border: none;")
        self.progress = QProgressBar(self.countdown_box)
        self.progress.setRange(0, 10)
        self.progress.setValue(10)
        self.progress.setTextVisible(False)

        c_layout.addWidget(self.countdown_lbl)
        c_layout.addWidget(self.progress)
        self.countdown_box.hide()
        root.addWidget(self.countdown_box)

        # Action Buttons
        btn_row = QHBoxLayout()
        btn_row.setSpacing(8)

        self.btn_now = QPushButton("Restart Now", self)
        self.btn_now.setProperty("variant", "primary")
        self.btn_now.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_now.clicked.connect(self._on_restart_now)

        self.btn_timer = QPushButton("10s Countdown", self)
        self.btn_timer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_timer.clicked.connect(self._on_start_countdown)

        self.btn_later = QPushButton("Queue for Later", self)
        self.btn_later.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_later.clicked.connect(self._on_queue_later)

        self.btn_cancel = QPushButton("Cancel", self)
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self._on_cancel)

        btn_row.addWidget(self.btn_now)
        btn_row.addWidget(self.btn_timer)
        btn_row.addWidget(self.btn_later)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_cancel)
        root.addLayout(btn_row)

    def _schedule_boot(self) -> bool:
        ok, msg = self.boot_manager.set_one_time_boot(self.entry)
        if not ok:
            QMessageBox.critical(self, "Boot Sequence Error", msg)
            return False
        return True

    def _on_restart_now(self):
        if not self._schedule_boot():
            return
        ok, msg = self.boot_manager.reboot(delay_seconds=0)
        if not ok:
            QMessageBox.critical(self, "Restart Error", msg)
            return
        if self.boot_manager.simulate:
            QMessageBox.information(self, "Simulation Mode", f"Simulated immediate restart into {self.entry.name}.\n\n{msg}")
        self.accept()

    def _on_start_countdown(self):
        if not self._schedule_boot():
            return
        self.seconds_left = 10
        self.countdown_box.show()
        self.btn_now.setEnabled(False)
        self.btn_timer.setEnabled(False)
        self.btn_later.setEnabled(False)
        self.btn_cancel.setText("Abort Restart")
        self.btn_cancel.setProperty("variant", "danger")
        self.btn_cancel.style().unpolish(self.btn_cancel)
        self.btn_cancel.style().polish(self.btn_cancel)
        self.countdown_timer.start()

    def _tick(self):
        self.seconds_left -= 1
        self.progress.setValue(max(0, self.seconds_left))
        self.countdown_lbl.setText(f"Restarting into {self.entry.name} in {self.seconds_left}s...")
        if self.seconds_left <= 0:
            self.countdown_timer.stop()
            ok, msg = self.boot_manager.reboot(delay_seconds=0)
            if not ok:
                QMessageBox.critical(self, "Restart Error", msg)
                self.reject()
                return
            if self.boot_manager.simulate:
                QMessageBox.information(self, "Simulation Mode", f"Countdown complete — simulated reboot into {self.entry.name}.")
            self.accept()

    def _on_queue_later(self):
        if not self._schedule_boot():
            return
        QMessageBox.information(
            self,
            "One-Time Boot Queued",
            f"'{self.entry.name}' is scheduled for your next restart.\nYour system will boot into it automatically next time you reboot.",
        )
        self.accept()

    def _on_cancel(self):
        if self.countdown_timer.isActive():
            self.countdown_timer.stop()
            self.boot_manager.clear_one_time_boot()
        self.reject()
