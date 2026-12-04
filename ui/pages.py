"""
Workspace pages for NextBoot 2.0 (Concept A: Obsidian Command Center).
Unifies Boot Targets, Dual-Boot & UEFI Settings, BIOS Flash Assistant,
and ESP & Diagnostics into a single-window sidebar workspace.
"""

import os
from typing import List, Optional

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QLabel,
    QPushButton,
    QCheckBox,
    QScrollArea,
    QFrame,
    QListWidget,
    QListWidgetItem,
    QSpinBox,
    QComboBox,
    QFileDialog,
    QMessageBox,
    QTableWidget,
    QTableWidgetItem,
    QHeaderView,
    QPlainTextEdit,
)

from core.os_detector import OSEntry
from core.bios_manager import BIOSManager
from core.esp_scanner import ESPScanner
from core.universal_bios_updater import UniversalBIOSUpdater, StorageTarget, BIOSImageInfo
from core.platform_info import IS_LINUX
from ui.theme import Theme
from ui.widgets import OSCardWidget, ToggleSwitch, DropZoneWidget, StatusBadge


class BootTargetsPage(QWidget):
    """Primary OS selection and one-time boot dashboard."""

    boot_requested = Signal(object)
    default_requested = Signal(object)
    clear_queue_requested = Signal()
    rescan_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._entries: List[OSEntry] = []
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(14)

        # Top Header Row
        hdr = QHBoxLayout()
        title_col = QVBoxLayout()
        title_col.setSpacing(2)
        title = QLabel("Operating Systems", self)
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc;")
        sub = QLabel("One-click non-destructive next-boot switching without altering your permanent boot order.", self)
        sub.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY};")
        title_col.addWidget(title)
        title_col.addWidget(sub)
        hdr.addLayout(title_col, 1)

        self.chk_hardware = QCheckBox("Show Hardware", self)
        self.chk_hardware.toggled.connect(self._render_cards)
        hdr.addWidget(self.chk_hardware)

        btn_rescan = QPushButton("Rescan", self)
        btn_rescan.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_rescan.clicked.connect(self.rescan_requested.emit)
        hdr.addWidget(btn_rescan)
        root.addLayout(hdr)

        # Inline Active Next-Boot Banner
        self.next_boot_banner = QFrame(self)
        self.next_boot_banner.setObjectName("NextBootBanner")
        nb_layout = QHBoxLayout(self.next_boot_banner)
        nb_layout.setContentsMargins(14, 10, 14, 10)

        self.next_boot_lbl = QLabel("", self.next_boot_banner)
        self.next_boot_lbl.setStyleSheet("font-size: 12px; color: #fde68a; background: transparent; border: none;")
        nb_layout.addWidget(self.next_boot_lbl, 1)

        btn_clear = QPushButton("Clear Queue", self.next_boot_banner)
        btn_clear.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_clear.setStyleSheet(
            "background-color: rgba(245, 158, 11, 0.22); color: #fef3c7; border: 1px solid rgba(245, 158, 11, 0.45);"
            "border-radius: 7px; padding: 5px 10px; font-size: 12px; font-weight: 600;"
        )
        btn_clear.clicked.connect(self.clear_queue_requested.emit)
        nb_layout.addWidget(btn_clear)

        self.next_boot_banner.hide()
        root.addWidget(self.next_boot_banner)

        # Scrollable Cards Container
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        self.cards_container = QWidget(scroll)
        self.cards_layout = QVBoxLayout(self.cards_container)
        self.cards_layout.setContentsMargins(0, 0, 6, 0)
        self.cards_layout.setSpacing(10)
        self.cards_layout.addStretch(1)

        scroll.setWidget(self.cards_container)
        root.addWidget(scroll, 1)

    def set_entries(self, entries: List[OSEntry]):
        self._entries = entries
        queued = [e for e in entries if e.is_next_boot]
        if queued:
            self.next_boot_lbl.setText(f"Scheduled one-time boot: {queued[0].name} ({queued[0].identifier})")
            self.next_boot_banner.show()
        else:
            self.next_boot_banner.hide()
        self._render_cards()

    def _render_cards(self):
        while self.cards_layout.count() > 1:
            item = self.cards_layout.takeAt(0)
            w = item.widget()
            if w:
                w.deleteLater()

        show_hw = self.chk_hardware.isChecked()
        visible = [e for e in self._entries if show_hw or e.os_family != "hardware"]

        if not visible:
            empty = QFrame(self.cards_container)
            empty.setObjectName("Card")
            el = QVBoxLayout(empty)
            el.setContentsMargins(28, 28, 28, 28)
            el.setSpacing(6)
            t = QLabel("No Operating Systems Detected", empty)
            t.setAlignment(Qt.AlignmentFlag.AlignCenter)
            t.setStyleSheet("font-size: 15px; font-weight: 700; background: transparent; border: none;")
            d = QLabel(
                "NextBoot could not read UEFI or bootloader entries.\n"
                "Elevate permissions above or inspect ESP & Diagnostics to locate installed .efi binaries.",
                empty,
            )
            d.setAlignment(Qt.AlignmentFlag.AlignCenter)
            d.setStyleSheet(f"color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
            el.addWidget(t)
            el.addWidget(d)
            self.cards_layout.insertWidget(0, empty)
            return

        for idx, entry in enumerate(visible):
            card = OSCardWidget(entry, self.cards_container)
            card.boot_requested.connect(self.boot_requested.emit)
            card.default_requested.connect(self.default_requested.emit)
            self.cards_layout.insertWidget(idx, card)


class UEFISettingsPage(QWidget):
    """Comprehensive UEFI, BIOS NVRAM, hardware, virtualization, and dual-boot editor."""

    status_message = Signal(str)
    order_updated = Signal()

    def __init__(self, bios_manager: BIOSManager, parent=None):
        super().__init__(parent)
        self.bios_manager = bios_manager
        self._all_entries: List[OSEntry] = []
        self._order_entries: List[OSEntry] = []
        self._option_widgets: dict = {}
        self._option_values: dict = {}
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 14)
        root.setSpacing(10)

        title = QLabel("UEFI & BIOS Settings", self)
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc;")
        sub = QLabel(
            "Edit UEFI NVRAM boot priority, OsIndications firmware flags, hardware/power policies, and virtualization settings. Hover any setting for details.",
            self,
        )
        sub.setWordWrap(True)
        sub.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY};")
        root.addWidget(title)
        root.addWidget(sub)

        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        body = QWidget(scroll)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 4, 8, 12)
        bl.setSpacing(16)

        # 1. Dynamic Categorized Editable Settings
        specs = self.bios_manager.get_option_specs()
        categories: List[str] = []
        for s in specs:
            if s.category not in categories:
                categories.append(s.category)

        for cat in categories:
            cat_specs = [s for s in specs if s.category == cat]
            cat_lbl = QLabel(cat.upper(), body)
            cat_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {Theme.ACCENT_SKY_LIGHT}; letter-spacing: 0.6px;")
            bl.addWidget(cat_lbl)

            grid = QGridLayout()
            grid.setSpacing(10)
            for idx, spec in enumerate(cat_specs):
                card = self._create_option_card(spec, body)
                grid.addWidget(card, idx // 2, idx % 2)
            bl.addLayout(grid)

        # 2. UEFI NVRAM Boot Priority Card
        order_lbl = QLabel("UEFI NVRAM BOOT PRIORITY & TIMEOUT", body)
        order_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {Theme.ACCENT_SKY_LIGHT}; letter-spacing: 0.6px;")
        bl.addWidget(order_lbl)

        order_card = QFrame(body)
        order_card.setObjectName("Card")
        ol = QVBoxLayout(order_card)
        ol.setContentsMargins(16, 14, 16, 14)
        ol.setSpacing(10)

        top_order = QHBoxLayout()
        ot1 = QLabel("Boot Priority Order", order_card)
        ot1.setStyleSheet("font-size: 14px; font-weight: 600; background: transparent; border: none;")
        ot1.setToolTip("Controls the permanent UEFI NVRAM BootOrder used during normal cold boots.")
        top_order.addWidget(ot1, 1)

        self.chk_include_hw = QCheckBox("Include Hardware Devices", order_card)
        self.chk_include_hw.setToolTip("Show PXE network, USB, and optical drive entries in the priority list.")
        self.chk_include_hw.toggled.connect(self._rebuild_order_list)
        top_order.addWidget(self.chk_include_hw)

        tlbl = QLabel("Menu Timeout (s):", order_card)
        tlbl.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        top_order.addWidget(tlbl)

        self.spin_timeout = QSpinBox(order_card)
        self.spin_timeout.setRange(0, 120)
        self.spin_timeout.setFixedWidth(72)
        self.spin_timeout.setToolTip("Seconds the UEFI/Boot Manager waits before booting the default OS (0 = instant boot).")
        top_order.addWidget(self.spin_timeout)

        btn_apply_timeout = QPushButton("Apply Timeout", order_card)
        btn_apply_timeout.setToolTip("Writes the selected countdown timeout (0-120s) to UEFI NVRAM / BCD.")
        btn_apply_timeout.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_apply_timeout.clicked.connect(self._on_apply_timeout)
        top_order.addWidget(btn_apply_timeout)
        ol.addLayout(top_order)

        body_order = QHBoxLayout()
        self.list_order = QListWidget(order_card)
        self.list_order.setMinimumHeight(175)
        self.list_order.setToolTip("Select an OS entry and click Move Up or Move Down, then Save Boot Order.")
        body_order.addWidget(self.list_order, 1)

        ctrl_col = QVBoxLayout()
        ctrl_col.setSpacing(8)
        btn_up = QPushButton("Move Up", order_card)
        btn_up.setToolTip("Increase boot priority of the selected entry.")
        btn_up.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_up.clicked.connect(self._move_up)
        btn_down = QPushButton("Move Down", order_card)
        btn_down.setToolTip("Decrease boot priority of the selected entry.")
        btn_down.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_down.clicked.connect(self._move_down)
        btn_save = QPushButton("Save Boot Order", order_card)
        btn_save.setProperty("variant", "primary")
        btn_save.setToolTip("Commits the permanent boot order to UEFI NVRAM.")
        btn_save.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_save.clicked.connect(self._save_order)

        ctrl_col.addWidget(btn_up)
        ctrl_col.addWidget(btn_down)
        ctrl_col.addStretch(1)
        ctrl_col.addWidget(btn_save)
        body_order.addLayout(ctrl_col)

        ol.addLayout(body_order)
        bl.addWidget(order_card)
        bl.addStretch(1)

        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    def _create_option_card(self, spec, parent: QWidget) -> QFrame:
        """Creates a consistent card with hover tooltip and interactive control for a FirmwareOptionSpec."""
        card = QFrame(parent)
        card.setObjectName("Card")
        tooltip_html = f"<b>{spec.label}</b><br/>{spec.description}"
        card.setToolTip(tooltip_html)

        layout = QHBoxLayout(card)
        layout.setContentsMargins(14, 12, 14, 12)
        layout.setSpacing(12)

        txt_col = QVBoxLayout()
        txt_col.setSpacing(3)

        title_row = QHBoxLayout()
        title_row.setSpacing(6)
        lbl_name = QLabel(spec.label, card)
        lbl_name.setStyleSheet("font-size: 13px; font-weight: 600; color: #f8fafc; background: transparent; border: none;")
        lbl_name.setToolTip(tooltip_html)
        title_row.addWidget(lbl_name)

        hint_badge = QLabel("?", card)
        hint_badge.setAlignment(Qt.AlignmentFlag.AlignCenter)
        hint_badge.setFixedSize(16, 16)
        hint_badge.setToolTip(tooltip_html)
        hint_badge.setStyleSheet(
            f"background-color: #1e293b; color: {Theme.ACCENT_SKY_LIGHT}; border: 1px solid #334155;"
            "border-radius: 8px; font-size: 10px; font-weight: 700;"
        )
        title_row.addWidget(hint_badge)
        title_row.addStretch(1)
        txt_col.addLayout(title_row)

        lbl_desc = QLabel(spec.description, card)
        lbl_desc.setWordWrap(True)
        lbl_desc.setStyleSheet(f"font-size: 11px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        lbl_desc.setToolTip(tooltip_html)
        txt_col.addWidget(lbl_desc)
        layout.addLayout(txt_col, 1)

        if spec.kind == "bool":
            ctrl = ToggleSwitch(bool(spec.default_value), card)
            ctrl.setToolTip(tooltip_html)
            ctrl.clicked.connect(lambda checked, k=spec.key: self._on_option_changed(k, checked))
        else:
            ctrl = QComboBox(card)
            ctrl.setMinimumWidth(138)
            ctrl.setToolTip(tooltip_html)
            for choice in spec.choices:
                ctrl.addItem(choice)
            ctrl.currentTextChanged.connect(lambda val, k=spec.key: self._on_option_changed(k, val))

        self._option_widgets[spec.key] = (spec, ctrl)
        layout.addWidget(ctrl, 0, Qt.AlignmentFlag.AlignVCenter)
        return card

    def refresh_state(self, entries: List[OSEntry], diag: dict):
        self._all_entries = list(entries)
        self._rebuild_order_list()
        self.spin_timeout.setValue(int(diag.get("timeout", 30)))

        current_vals = self.bios_manager.get_advanced_options()
        self._option_values = dict(current_vals)

        for key, (spec, widget) in self._option_widgets.items():
            val = current_vals.get(key, spec.default_value)
            widget.blockSignals(True)
            if spec.kind == "bool":
                widget.setChecked(bool(val))
            else:
                idx = widget.findText(str(val))
                if idx >= 0:
                    widget.setCurrentIndex(idx)
            widget.blockSignals(False)

    def _on_option_changed(self, key: str, value):
        ok, msg = self.bios_manager.set_advanced_option(key, value)
        if ok:
            self._option_values[key] = value
            self.status_message.emit(msg)
        else:
            # Revert widget visually on failure
            spec, widget = self._option_widgets[key]
            prev = self._option_values.get(key, spec.default_value)
            widget.blockSignals(True)
            if spec.kind == "bool":
                widget.setChecked(bool(prev))
            else:
                idx = widget.findText(str(prev))
                if idx >= 0:
                    widget.setCurrentIndex(idx)
            widget.blockSignals(False)
            QMessageBox.critical(self, "Setting Failed", msg)

    def _rebuild_order_list(self):
        show_hw = self.chk_include_hw.isChecked()
        self._order_entries = [e for e in self._all_entries if show_hw or e.os_family != "hardware"]
        self._populate_list()

    def _populate_list(self):
        self.list_order.clear()
        for idx, entry in enumerate(self._order_entries, 1):
            tag = " [Primary]" if idx == 1 else ""
            item = QListWidgetItem(f"#{idx}   {entry.name}{tag}   ({entry.identifier})")
            self.list_order.addItem(item)

    def _move_up(self):
        row = self.list_order.currentRow()
        if row <= 0:
            return
        self._order_entries[row - 1], self._order_entries[row] = self._order_entries[row], self._order_entries[row - 1]
        self._populate_list()
        self.list_order.setCurrentRow(row - 1)

    def _move_down(self):
        row = self.list_order.currentRow()
        if row < 0 or row >= len(self._order_entries) - 1:
            return
        self._order_entries[row + 1], self._order_entries[row] = self._order_entries[row], self._order_entries[row + 1]
        self._populate_list()
        self.list_order.setCurrentRow(row + 1)

    def _save_order(self):
        if not self._order_entries:
            return
        ids = [e.identifier for e in self._order_entries]
        ok, msg = self.bios_manager.set_uefi_boot_order(ids)
        if ok:
            self.status_message.emit(msg)
            QMessageBox.information(self, "Boot Order Updated", msg)
            self.order_updated.emit()
        else:
            QMessageBox.critical(self, "Update Failed", msg)

    def _on_apply_timeout(self):
        ok, msg = self.bios_manager.set_boot_timeout(self.spin_timeout.value())
        if ok:
            self.status_message.emit(msg)
            QMessageBox.information(self, "Timeout Updated", msg)
        else:
            QMessageBox.critical(self, "Error", msg)


class BIOSFlashPage(QWidget):
    """Universal multi-brand BIOS verification, FAT32 Flashback staging, and flasher reboot."""

    status_message = Signal(str)

    def __init__(self, updater: UniversalBIOSUpdater, parent=None):
        super().__init__(parent)
        self.updater = updater
        self.vendor_prof = self.updater.get_vendor_profile()
        self.storage_targets: List[StorageTarget] = []
        self.selected_file: Optional[str] = None
        self.image_info: Optional[BIOSImageInfo] = None
        self._build_ui()
        self._load_targets()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        # Header + Vendor Badge
        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        title = QLabel("Universal BIOS Flash Assistant", self)
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc;")
        sub = QLabel(
            f"Multi-vendor firmware verification & FAT32 Flashback staging ({self.vendor_prof.flashing_utility}).",
            self,
        )
        sub.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY};")
        tcol.addWidget(title)
        tcol.addWidget(sub)
        hdr.addLayout(tcol, 1)

        vendor_pill = QLabel(f" {self.vendor_prof.display_name} ", self)
        vendor_pill.setStyleSheet(
            f"background-color: {self.vendor_prof.badge_color}; color: #ffffff;"
            "border-radius: 10px; padding: 4px 10px; font-size: 12px; font-weight: 700;"
        )
        hdr.addWidget(vendor_pill)
        root.addLayout(hdr)

        # Scrollable content
        scroll = QScrollArea(self)
        scroll.setWidgetResizable(True)
        body = QWidget(scroll)
        bl = QVBoxLayout(body)
        bl.setContentsMargins(0, 0, 6, 0)
        bl.setSpacing(12)

        # DropZone
        self.dropzone = DropZoneWidget(body)
        self.dropzone.file_dropped.connect(self._load_firmware_file)
        self.dropzone.clicked.connect(self._browse_firmware_file)
        bl.addWidget(self.dropzone)

        # Binary Analysis Detail Card (hidden initially)
        self.analysis_card = QFrame(body)
        self.analysis_card.setObjectName("Card")
        al = QVBoxLayout(self.analysis_card)
        al.setContentsMargins(16, 12, 16, 12)
        al.setSpacing(4)
        self.lbl_fw_title = QLabel("", self.analysis_card)
        self.lbl_fw_title.setStyleSheet("font-size: 13px; font-weight: 700; background: transparent; border: none;")
        self.lbl_fw_meta = QLabel("", self.analysis_card)
        self.lbl_fw_meta.setWordWrap(True)
        self.lbl_fw_meta.setStyleSheet(f"font-family: {Theme.FONT_MONO}; font-size: 11px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        al.addWidget(self.lbl_fw_title)
        al.addWidget(self.lbl_fw_meta)
        self.analysis_card.hide()
        bl.addWidget(self.analysis_card)

        # Staging Card
        stage_card = QFrame(body)
        stage_card.setObjectName("Card")
        sl = QVBoxLayout(stage_card)
        sl.setContentsMargins(16, 14, 16, 14)
        sl.setSpacing(10)

        st_hdr = QLabel("Target Storage & Flashback Staging", stage_card)
        st_hdr.setStyleSheet("font-size: 14px; font-weight: 600; background: transparent; border: none;")
        sl.addWidget(st_hdr)

        drive_row = QHBoxLayout()
        self.combo_drives = QComboBox(stage_card)
        drive_row.addWidget(self.combo_drives, 1)
        btn_ref = QPushButton("Refresh Drives", stage_card)
        btn_ref.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_ref.clicked.connect(self._load_targets)
        drive_row.addWidget(btn_ref)
        sl.addLayout(drive_row)

        self.chk_flashback = QCheckBox(
            f"Auto-create standardized Flashback file ({self.vendor_prof.flashback_filename or 'BIOS.ROM'}) on drive root",
            stage_card,
        )
        self.chk_flashback.setChecked(bool(self.vendor_prof.flashback_filename))
        if not self.vendor_prof.flashback_filename:
            self.chk_flashback.setEnabled(False)
        sl.addWidget(self.chk_flashback)

        act_row = QHBoxLayout()
        btn_stage = QPushButton("Stage Firmware to Drive", stage_card)
        btn_stage.setProperty("variant", "primary")
        btn_stage.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_stage.clicked.connect(self._on_stage_clicked)

        btn_flash_reboot = QPushButton("Reboot to BIOS Flasher", stage_card)
        btn_flash_reboot.setProperty("variant", "success")
        btn_flash_reboot.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_flash_reboot.clicked.connect(self._on_reboot_flasher)

        act_row.addWidget(btn_stage)
        act_row.addWidget(btn_flash_reboot)
        act_row.addStretch(1)
        sl.addLayout(act_row)

        self.lbl_stage_result = QLabel("", stage_card)
        self.lbl_stage_result.setWordWrap(True)
        self.lbl_stage_result.setStyleSheet(f"font-size: 12px; color: {Theme.ACCENT_EMERALD_LIGHT}; background: transparent; border: none;")
        sl.addWidget(self.lbl_stage_result)

        bl.addWidget(stage_card)

        # Walkthrough Instructions Card
        guide_card = QFrame(body)
        guide_card.setObjectName("Card")
        gl = QVBoxLayout(guide_card)
        gl.setContentsMargins(16, 12, 16, 12)
        gl.setSpacing(4)

        g_title = QLabel(f"{self.vendor_prof.display_name} Walkthrough  •  {self.vendor_prof.shortcut_hint}", guide_card)
        g_title.setStyleSheet(f"font-size: 13px; font-weight: 600; color: {Theme.ACCENT_SKY_LIGHT}; background: transparent; border: none;")
        gl.addWidget(g_title)

        for step in self.vendor_prof.instructions:
            lbl = QLabel(f"•  {step}", guide_card)
            lbl.setWordWrap(True)
            color = "#fca5a5" if "CAUTION" in step else Theme.TEXT_SECONDARY
            lbl.setStyleSheet(f"font-size: 12px; color: {color}; background: transparent; border: none;")
            gl.addWidget(lbl)

        bl.addWidget(guide_card)
        bl.addStretch(1)
        scroll.setWidget(body)
        root.addWidget(scroll, 1)

    def _load_targets(self):
        self.storage_targets = self.updater.get_storage_targets()
        self.combo_drives.clear()
        for t in self.storage_targets:
            self.combo_drives.addItem(t.display_text)

    def _browse_firmware_file(self):
        path, _ = QFileDialog.getOpenFileName(
            self,
            "Select Motherboard BIOS Firmware Image",
            os.path.expanduser("~"),
            "BIOS Firmware (*.bin *.rom *.cap *.F* *.bio *.exe *.iso);;All Files (*)",
        )
        if path:
            self._load_firmware_file(path)

    def _load_firmware_file(self, path: str):
        try:
            info = self.updater.analyze_firmware_file(path)
            self.selected_file = path
            self.image_info = info

            size_note = "Standard SPI Size" if info.is_valid_spi_size else "Non-standard size"
            if info.matches_detected_board:
                tone = "ok"
                status = f"Board '{self.vendor_prof.raw_product}' verified inside image • {size_note}"
            elif info.warnings:
                tone = "warn"
                status = info.warnings[0]
            else:
                tone = "neutral"
                status = f"{info.format_type} • {size_note}"

            self.dropzone.set_summary(f"{info.file_name} ({info.file_size_mb:.2f} MB)", status, tone=tone)
            self.lbl_fw_title.setText(f"{info.format_type}  •  {info.file_size:,} bytes")
            self.lbl_fw_meta.setText(
                f"SHA-256  : {info.sha256}\n"
                f"Matched  : {', '.join(info.matched_strings) if info.matched_strings else 'Unconfirmed (verify board revision manually)'}\n"
                f"Flashback: {info.recommended_staged_name or info.file_name}"
            )
            self.analysis_card.show()
            self.status_message.emit(f"Analyzed BIOS image: {info.file_name}")
        except Exception as e:
            QMessageBox.critical(self, "Analysis Error", f"Failed to inspect firmware file:\n{e}")

    def _on_stage_clicked(self):
        if not self.selected_file:
            QMessageBox.warning(self, "No Firmware Selected", "Please drop or select a BIOS firmware image first.")
            return
        idx = self.combo_drives.currentIndex()
        if idx < 0 or idx >= len(self.storage_targets):
            QMessageBox.warning(self, "No Target Drive", "No storage destination detected.")
            return

        target = self.storage_targets[idx]
        if not target.is_fat32:
            ans = QMessageBox.question(
                self,
                "Non-FAT32 Filesystem",
                f"Destination '{target.root}' uses {target.fs}.\n"
                "Most motherboards require FAT32 for Q-Flash / EZ Flash / M-Flash.\n\nProceed anyway?",
            )
            if ans != QMessageBox.StandardButton.Yes:
                return

        ok, msg, created = self.updater.stage_firmware(
            self.selected_file,
            target.root,
            create_flashback_copy=self.chk_flashback.isChecked(),
        )
        if ok:
            names = ", ".join(os.path.basename(p) for p in created)
            self.lbl_stage_result.setStyleSheet(f"font-size: 12px; color: {Theme.ACCENT_EMERALD_LIGHT}; background: transparent; border: none;")
            self.lbl_stage_result.setText(f"Staged successfully to {target.root}: {names} (SHA-256 verified)")
            self.status_message.emit(f"Firmware staged to {target.root}")
            QMessageBox.information(self, "Firmware Staged", msg)
        else:
            self.lbl_stage_result.setStyleSheet("font-size: 12px; color: #f87171; background: transparent; border: none;")
            self.lbl_stage_result.setText(f"Staging failed: {msg}")
            QMessageBox.critical(self, "Staging Failed", msg)

    def _on_reboot_flasher(self):
        ans = QMessageBox.question(
            self,
            "Reboot to Motherboard Flasher",
            f"Restart your computer directly into {self.vendor_prof.display_name} UEFI BIOS Setup?\n\n"
            f"Shortcut: {self.vendor_prof.shortcut_hint}",
        )
        if ans != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.updater.reboot_to_firmware_flasher(delay_seconds=0)
        if ok:
            if self.updater.simulate:
                QMessageBox.information(self, "Simulation Mode", msg)
        else:
            QMessageBox.critical(self, "Reboot Failed", msg)


class DiagnosticsPage(QWidget):
    """ESP binary inspector and raw firmware command diagnostics."""

    status_message = Signal(str)

    def __init__(self, esp_scanner: ESPScanner, parent=None):
        super().__init__(parent)
        self.esp_scanner = esp_scanner
        self._build_ui()

    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 20, 24, 16)
        root.setSpacing(12)

        hdr = QHBoxLayout()
        tcol = QVBoxLayout()
        tcol.setSpacing(2)
        title = QLabel("ESP & Firmware Diagnostics", self)
        title.setStyleSheet("font-size: 18px; font-weight: 700; color: #f8fafc;")
        sub = QLabel("Inspect .efi bootloaders directly on the EFI System Partition and view raw firmware output.", self)
        sub.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY};")
        tcol.addWidget(title)
        tcol.addWidget(sub)
        hdr.addLayout(tcol, 1)

        btn_scan = QPushButton("Scan EFI Partition", self)
        btn_scan.setProperty("variant", "primary")
        btn_scan.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_scan.clicked.connect(self.run_esp_scan)
        hdr.addWidget(btn_scan)
        root.addLayout(hdr)

        # ESP Table
        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(["Detected OS / Loader", "Folder", "Binary", "ESP Path"])
        self.table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeMode.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setEditTriggers(QTableWidget.EditTrigger.NoEditTriggers)
        self.table.setMinimumHeight(170)
        root.addWidget(self.table)

        # Raw Output & Action Log
        lbl_log = QLabel("Action Log & Raw Boot Firmware Dump", self)
        lbl_log.setStyleSheet("font-size: 13px; font-weight: 600;")
        root.addWidget(lbl_log)

        self.log_view = QPlainTextEdit(self)
        self.log_view.setReadOnly(True)
        root.addWidget(self.log_view, 1)

    def run_esp_scan(self):
        loaders = self.esp_scanner.scan_esp()
        self.table.setRowCount(0)
        for row_idx, loader in enumerate(loaders):
            self.table.insertRow(row_idx)
            self.table.setItem(row_idx, 0, QTableWidgetItem(loader.suggested_name))
            self.table.setItem(row_idx, 1, QTableWidgetItem(loader.distro_folder))
            self.table.setItem(row_idx, 2, QTableWidgetItem(loader.efi_name))
            self.table.setItem(row_idx, 3, QTableWidgetItem(loader.file_path))

        if loaders:
            self.status_message.emit(f"ESP scan found {len(loaders)} .efi bootloader(s).")
        else:
            self.status_message.emit("ESP scan finished (0 loaders found or elevated permissions needed).")

    def update_logs(self, action_logs: List[str], raw_dump: str):
        sections = []
        if action_logs:
            sections.append("=== NextBoot Action Log ===\n" + "\n".join(action_logs))
        if raw_dump:
            sections.append("=== Raw Firmware Boot Table ===\n" + raw_dump)
        self.log_view.setPlainText("\n\n".join(sections) if sections else "No diagnostics output yet.")
