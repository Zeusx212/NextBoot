"""
Reusable modern widgets for NextBoot 2.0 (PySide6).
Includes smooth pill ToggleSwitch, StatusBadge, OSCardWidget, and drag-and-drop DropZoneWidget.
"""

import os
from PySide6.QtCore import Qt, Signal, Property, QPropertyAnimation, QEasingCurve, QRectF
from PySide6.QtGui import QPainter, QColor, QDragEnterEvent, QDropEvent, QMouseEvent
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QVBoxLayout,
    QLabel,
    QPushButton,
    QSizePolicy,
    QWidget,
)

from core.os_detector import OSEntry
from ui.theme import Theme
from ui.icons import IconRenderer


class ToggleSwitch(QAbstractButton):
    """Smooth pill toggle switch replacing traditional checkboxes."""

    def __init__(self, checked: bool = False, parent: QWidget = None):
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setFixedSize(42, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        self._thumb_pos = 1.0 if checked else 0.0
        self._anim = QPropertyAnimation(self, b"thumbPos", self)
        self._anim.setDuration(140)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._animate_to_state)

    def get_thumb_pos(self) -> float:
        return self._thumb_pos

    def set_thumb_pos(self, pos: float):
        self._thumb_pos = pos
        self.update()

    thumbPos = Property(float, get_thumb_pos, set_thumb_pos)

    def _animate_to_state(self, checked: bool):
        self._anim.stop()
        self._anim.setStartValue(self._thumb_pos)
        self._anim.setEndValue(1.0 if checked else 0.0)
        self._anim.start()

    def setChecked(self, checked: bool):
        super().setChecked(checked)
        self._thumb_pos = 1.0 if checked else 0.0
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()
        if not self.isEnabled():
            track_color = QColor("#1f2533")
        elif self.isChecked():
            track_color = QColor(Theme.ACCENT_EMERALD_HOVER)
        else:
            track_color = QColor("#334155")

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(track_color)
        painter.drawRoundedRect(QRectF(0, 0, w, h), h / 2.0, h / 2.0)

        margin = 3.0
        diameter = h - margin * 2
        x = margin + self._thumb_pos * (w - diameter - margin * 2)
        painter.setBrush(QColor("#ffffff") if self.isEnabled() else QColor("#64748b"))
        painter.drawEllipse(QRectF(x, margin, diameter, diameter))


class StatusBadge(QLabel):
    """Compact pill badge for status indicators."""

    STYLES = {
        "running": ("rgba(16, 185, 129, 0.16)", "#34d399", "rgba(16, 185, 129, 0.35)"),
        "default": ("rgba(56, 189, 248, 0.16)", "#38bdf8", "rgba(56, 189, 248, 0.35)"),
        "next": ("rgba(245, 158, 11, 0.18)", "#fbbf24", "rgba(245, 158, 11, 0.45)"),
        "hardware": ("rgba(139, 92, 246, 0.16)", "#c084fc", "rgba(139, 92, 246, 0.35)"),
        "warn": ("rgba(245, 158, 11, 0.16)", "#fbbf24", "rgba(245, 158, 11, 0.4)"),
        "neutral": ("rgba(148, 163, 184, 0.14)", "#cbd5e1", "rgba(148, 163, 184, 0.25)"),
    }

    def __init__(self, text: str, tone: str = "neutral", parent: QWidget = None):
        super().__init__(text, parent)
        bg, fg, border = self.STYLES.get(tone, self.STYLES["neutral"])
        self.setStyleSheet(
            f"background-color: {bg}; color: {fg}; border: 1px solid {border};"
            "border-radius: 10px; padding: 2px 9px; font-size: 11px; font-weight: 600;"
        )


class OSCardWidget(QFrame):
    """Interactive card representing a detected OS or firmware boot target."""

    boot_requested = Signal(object)
    default_requested = Signal(object)

    def __init__(self, entry: OSEntry, parent: QWidget = None):
        super().__init__(parent)
        self.entry = entry
        self.setObjectName("OSCard")

        border_color = Theme.BORDER_DEFAULT
        if entry.is_next_boot:
            border_color = Theme.BORDER_WARNING
        elif entry.is_current:
            border_color = "rgba(16, 185, 129, 0.45)"

        self.setStyleSheet(
            f"""
            QFrame#OSCard {{
                background-color: {Theme.BG_CARD};
                border: 1px solid {border_color};
                border-radius: 12px;
            }}
            QFrame#OSCard:hover {{
                background-color: {Theme.BG_CARD_HOVER};
                border-color: {Theme.BORDER_ACTIVE if not entry.is_next_boot else Theme.BORDER_WARNING};
            }}
            """
        )

        root = QHBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(14)

        # Left Brand SVG Icon
        icon_lbl = QLabel(self)
        icon_lbl.setPixmap(IconRenderer.get_os_pixmap(entry.os_family, 44))
        icon_lbl.setFixedSize(44, 44)
        icon_lbl.setStyleSheet("background: transparent; border: none;")
        root.addWidget(icon_lbl, 0, Qt.AlignmentFlag.AlignTop)

        # Center Info Column
        info_col = QVBoxLayout()
        info_col.setSpacing(4)

        title_row = QHBoxLayout()
        title_row.setSpacing(8)
        name_lbl = QLabel(entry.name, self)
        name_lbl.setStyleSheet("font-size: 14px; font-weight: 700; color: #f8fafc; background: transparent; border: none;")
        title_row.addWidget(name_lbl)

        if entry.is_current:
            title_row.addWidget(StatusBadge("Running", "running", self))
        if entry.is_next_boot:
            title_row.addWidget(StatusBadge("Next Boot", "next", self))
        if entry.is_default:
            title_row.addWidget(StatusBadge("Default", "default", self))
        if entry.os_family == "hardware":
            title_row.addWidget(StatusBadge("Hardware", "hardware", self))

        title_row.addStretch(1)
        info_col.addLayout(title_row)

        path_text = entry.path if entry.path else (entry.device or "UEFI Firmware Device")
        meta_lbl = QLabel(f"{path_text}   •   {entry.identifier}", self)
        meta_lbl.setStyleSheet(
            f"font-family: {Theme.FONT_MONO}; font-size: 11px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;"
        )
        meta_lbl.setWordWrap(True)
        info_col.addWidget(meta_lbl)

        root.addLayout(info_col, 1)

        # Right Action Buttons
        btn_col = QHBoxLayout()
        btn_col.setSpacing(8)

        if not entry.is_default and entry.os_family != "hardware":
            btn_def = QPushButton("Set Default", self)
            btn_def.setCursor(Qt.CursorShape.PointingHandCursor)
            btn_def.clicked.connect(lambda: self.default_requested.emit(self.entry))
            btn_col.addWidget(btn_def)

        boot_text = "Restart" if entry.is_current else "Boot Now"
        btn_boot = QPushButton(boot_text, self)
        btn_boot.setCursor(Qt.CursorShape.PointingHandCursor)
        if not entry.is_current:
            btn_boot.setProperty("variant", "primary")
        btn_boot.clicked.connect(lambda: self.boot_requested.emit(self.entry))
        btn_col.addWidget(btn_boot)

        root.addLayout(btn_col)


class DropZoneWidget(QFrame):
    """Drag-and-drop + clickable zone for selecting BIOS firmware image files."""

    file_dropped = Signal(str)
    clicked = Signal()

    def __init__(self, parent: QWidget = None):
        super().__init__(parent)
        self.setObjectName("DropZone")
        self.setAcceptDrops(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMinimumHeight(112)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)

        layout = QVBoxLayout(self)
        layout.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.setSpacing(6)

        self.title_lbl = QLabel("Drop motherboard BIOS image here or click to browse", self)
        self.title_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.title_lbl.setStyleSheet("font-size: 13px; font-weight: 600; color: #f8fafc; background: transparent; border: none;")

        self.sub_lbl = QLabel("Supports .bin, .rom, .cap, .F* (Gigabyte), .bio, .exe — verifies SPI flash size & SHA-256", self)
        self.sub_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")

        layout.addWidget(self.title_lbl)
        layout.addWidget(self.sub_lbl)

    def set_summary(self, title: str, subtitle: str, tone: str = "neutral"):
        color_map = {
            "ok": Theme.ACCENT_EMERALD_LIGHT,
            "warn": Theme.ACCENT_AMBER_LIGHT,
            "neutral": Theme.TEXT_SECONDARY,
        }
        self.title_lbl.setText(title)
        self.sub_lbl.setText(subtitle)
        self.sub_lbl.setStyleSheet(f"font-size: 12px; color: {color_map.get(tone, Theme.TEXT_SECONDARY)}; background: transparent; border: none;")

    def _set_drag_over(self, active: bool):
        self.setProperty("dragOver", "true" if active else "false")
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event: QDragEnterEvent):
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if urls and os.path.isfile(urls[0].toLocalFile()):
                self._set_drag_over(True)
                event.acceptProposedAction()
                return
        event.ignore()

    def dragLeaveEvent(self, event):
        self._set_drag_over(False)
        super().dragLeaveEvent(event)

    def dropEvent(self, event: QDropEvent):
        self._set_drag_over(False)
        urls = event.mimeData().urls()
        if urls:
            path = urls[0].toLocalFile()
            if os.path.isfile(path):
                self.file_dropped.emit(path)
                event.acceptProposedAction()
                return
        event.ignore()

    def mousePressEvent(self, event: QMouseEvent):
        if event.button() == Qt.MouseButton.LeftButton:
            self.clicked.emit()
        super().mousePressEvent(event)
