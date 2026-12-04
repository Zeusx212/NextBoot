"""
Main Application Window for NextBoot 2.0 (PySide6 — Concept A: Obsidian Command Center).
Provides unified sidebar navigation across Boot Targets, Dual-Boot & UEFI Settings,
Universal BIOS Flash Assistant, and ESP & Diagnostics on Windows and Linux.
"""

import sys
from typing import List

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QMainWindow,
    QWidget,
    QVBoxLayout,
    QHBoxLayout,
    QFrame,
    QLabel,
    QPushButton,
    QStackedWidget,
    QMessageBox,
)

from core.os_detector import OSDetector, OSEntry
from core.boot_manager import BootManager
from core.bios_manager import BIOSManager
from core.esp_scanner import ESPScanner
from core.universal_bios_updater import UniversalBIOSUpdater
from core.elevation import is_admin, elevate_process
from core.platform_info import IS_LINUX, get_host_os_name
from ui.theme import Theme
from ui.icons import IconRenderer
from ui.modals import RebootDialog
from ui.pages import BootTargetsPage, UEFISettingsPage, BIOSFlashPage, DiagnosticsPage


class AppWindow(QMainWindow):
    """Main Concept A Command Center window for NextBoot 2.0."""

    def __init__(self, simulate_mode: bool = False):
        super().__init__()
        self.simulate_mode = simulate_mode
        self.is_elevated = is_admin()

        self.setWindowTitle("NextBoot — Cross-Platform Multi-OS Boot Manager")
        self.setWindowIcon(IconRenderer.get_app_icon())
        self.resize(1040, 680)
        self.setMinimumSize(860, 560)
        self.setStyleSheet(Theme.stylesheet())

        # Core engines
        self.detector = OSDetector()
        self.boot_manager = BootManager(simulate=self.simulate_mode)
        self.bios_manager = BIOSManager(simulate=self.simulate_mode)
        self.esp_scanner = ESPScanner()
        self.bios_updater = UniversalBIOSUpdater(simulate=self.simulate_mode)

        self.entries: List[OSEntry] = []
        self.nav_buttons: List[QPushButton] = []

        self._build_ui()
        self.refresh_all()

    def _build_ui(self):
        central = QWidget(self)
        self.setCentralWidget(central)
        outer = QVBoxLayout(central)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        # Optional Non-Privileged Warning Banner
        if not self.is_elevated and not self.simulate_mode:
            outer.addWidget(self._build_elevation_banner())

        # Main Split: Left Sidebar + Right Stacked Workspace
        split = QHBoxLayout()
        split.setContentsMargins(0, 0, 0, 0)
        split.setSpacing(0)

        split.addWidget(self._build_sidebar())

        self.stack = QStackedWidget(central)
        self.page_boot = BootTargetsPage(self.stack)
        self.page_uefi = UEFISettingsPage(self.bios_manager, self.stack)
        self.page_flash = BIOSFlashPage(self.bios_updater, self.stack)
        self.page_diag = DiagnosticsPage(self.esp_scanner, self.stack)

        self.stack.addWidget(self.page_boot)
        self.stack.addWidget(self.page_uefi)
        self.stack.addWidget(self.page_flash)
        self.stack.addWidget(self.page_diag)
        split.addWidget(self.stack, 1)

        outer.addLayout(split, 1)
        outer.addWidget(self._build_bottom_bar())

        # Wire page signals
        self.page_boot.boot_requested.connect(self._on_boot_clicked)
        self.page_boot.default_requested.connect(self._on_default_clicked)
        self.page_boot.clear_queue_requested.connect(self._on_clear_queued)
        self.page_boot.rescan_requested.connect(self.refresh_all)

        self.page_uefi.status_message.connect(self._set_status)
        self.page_uefi.order_updated.connect(self.refresh_all)
        self.page_flash.status_message.connect(self._set_status)
        self.page_diag.status_message.connect(self._set_status)

        self._switch_page(0)

    def _build_elevation_banner(self) -> QFrame:
        banner = QFrame(self)
        banner.setObjectName("TopWarnBanner")
        bl = QHBoxLayout(banner)
        bl.setContentsMargins(18, 8, 18, 8)

        priv_name = "Root (Polkit)" if IS_LINUX else "Administrator (UAC)"
        lbl = QLabel(
            f"Running in read-only preview mode. {priv_name} privileges are required to modify UEFI boot entries.",
            banner,
        )
        lbl.setStyleSheet("color: #fef3c7; font-size: 12px; background: transparent; border: none;")
        bl.addWidget(lbl, 1)

        btn = QPushButton("Elevate Now", banner)
        btn.setProperty("variant", "primary")
        btn.setCursor(Qt.CursorShape.PointingHandCursor)
        btn.clicked.connect(self._on_elevate_clicked)
        bl.addWidget(btn)
        return banner

    def _build_sidebar(self) -> QFrame:
        sidebar = QFrame(self)
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(252)

        sl = QVBoxLayout(sidebar)
        sl.setContentsMargins(14, 18, 14, 14)
        sl.setSpacing(6)

        # Brand Header
        brand_row = QHBoxLayout()
        brand_row.setSpacing(10)
        logo = QLabel(sidebar)
        logo.setPixmap(IconRenderer.get_app_pixmap(32))
        logo.setFixedSize(32, 32)
        brand_row.addWidget(logo)

        brand_txt = QVBoxLayout()
        brand_txt.setSpacing(1)
        bname = QLabel("NextBoot", sidebar)
        bname.setStyleSheet("font-size: 16px; font-weight: 700; color: #f8fafc;")
        host_short = "Linux" if IS_LINUX else "Windows"
        priv_short = "Simulation" if self.simulate_mode else ("Elevated" if self.is_elevated else "Read-Only")
        bmeta = QLabel(f"{host_short}  •  {priv_short}", sidebar)
        bmeta.setStyleSheet(f"font-size: 11px; color: {Theme.ACCENT_SKY_LIGHT};")
        brand_txt.addWidget(bname)
        brand_txt.addWidget(bmeta)
        brand_row.addLayout(brand_txt, 1)
        sl.addLayout(brand_row)

        sl.addSpacing(12)

        sec_lbl = QLabel("WORKSPACE", sidebar)
        sec_lbl.setStyleSheet(f"font-size: 11px; font-weight: 700; color: {Theme.TEXT_MUTED}; padding-left: 8px;")
        sl.addWidget(sec_lbl)

        nav_items = [
            "Boot Targets",
            "UEFI & BIOS Settings",
            "BIOS Flash Assistant",
            "ESP & Diagnostics",
        ]
        for idx, text in enumerate(nav_items):
            btn = QPushButton(text, sidebar)
            btn.setProperty("variant", "nav")
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            btn.clicked.connect(lambda _=False, i=idx: self._switch_page(i))
            sl.addWidget(btn)
            self.nav_buttons.append(btn)

        sl.addStretch(1)

        # Bottom Hardware Card
        hw_card = QFrame(sidebar)
        hw_card.setObjectName("HardwareCard")
        hl = QVBoxLayout(hw_card)
        hl.setContentsMargins(12, 10, 12, 10)
        hl.setSpacing(5)

        self.lbl_hw_board = QLabel("Board: Detecting...", hw_card)
        self.lbl_hw_board.setStyleSheet("font-size: 12px; font-weight: 600; color: #e2e8f0; background: transparent; border: none;")
        self.lbl_hw_board.setWordWrap(True)

        self.lbl_hw_bios = QLabel("BIOS: —", hw_card)
        self.lbl_hw_bios.setStyleSheet(f"font-family: {Theme.FONT_MONO}; font-size: 11px; color: {Theme.ACCENT_SKY_LIGHT}; background: transparent; border: none;")

        self.lbl_hw_sb = QLabel("Secure Boot: —", hw_card)
        self.lbl_hw_sb.setStyleSheet(f"font-size: 11px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")

        hl.addWidget(self.lbl_hw_board)
        hl.addWidget(self.lbl_hw_bios)
        hl.addWidget(self.lbl_hw_sb)
        sl.addWidget(hw_card)

        # Quick Firmware Reboot Buttons
        reboot_lbl = QLabel("FIRMWARE REBOOT", sidebar)
        reboot_lbl.setStyleSheet(f"font-size: 10px; font-weight: 700; color: {Theme.TEXT_MUTED}; padding-left: 4px; margin-top: 4px;")
        sl.addWidget(reboot_lbl)

        quick_row = QHBoxLayout()
        quick_row.setSpacing(6)

        btn_bios = QPushButton("Reboot to BIOS", sidebar)
        btn_bios.setToolTip("Restart PC directly into motherboard UEFI BIOS Setup")
        btn_bios.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_bios.clicked.connect(self._on_reboot_to_bios)

        btn_rec = QPushButton("Boot Menu" if IS_LINUX else "Recovery", sidebar)
        btn_rec.setToolTip("Restart into Recovery / Boot Loader Menu")
        btn_rec.setCursor(Qt.CursorShape.PointingHandCursor)
        btn_rec.clicked.connect(self._on_reboot_to_recovery)

        quick_row.addWidget(btn_bios)
        quick_row.addWidget(btn_rec)
        sl.addLayout(quick_row)

        return sidebar

    def _build_bottom_bar(self) -> QFrame:
        bar = QFrame(self)
        bar.setObjectName("BottomStatusBar")
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(18, 7, 18, 7)

        self.lbl_status = QLabel("Ready.", bar)
        self.lbl_status.setStyleSheet(f"font-size: 12px; color: {Theme.TEXT_SECONDARY}; background: transparent; border: none;")
        bl.addWidget(self.lbl_status, 1)

        ver_lbl = QLabel(f"{get_host_os_name()}  •  Non-Destructive One-Time Boot  •  v2.0.0", bar)
        ver_lbl.setStyleSheet(f"font-size: 11px; color: {Theme.TEXT_MUTED}; background: transparent; border: none;")
        bl.addWidget(ver_lbl)
        return bar

    def _switch_page(self, index: int):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setProperty("active", "true" if i == index else "false")
            btn.style().unpolish(btn)
            btn.style().polish(btn)

    def _set_status(self, message: str):
        self.lbl_status.setText(message)

    def refresh_all(self):
        self._set_status("Scanning firmware boot entries & motherboard diagnostics...")
        self.entries = self.detector.detect_all(simulate_if_unprivileged=True)
        diag = self.bios_manager.get_firmware_diagnostics()

        # Update pages
        self.page_boot.set_entries(self.entries)
        self.page_uefi.refresh_state(self.entries, diag)
        raw_dump = self.detector.get_raw_firmware_dump()
        self.page_diag.update_logs(self.boot_manager.log_history, raw_dump)

        # Update sidebar hardware card
        board = diag.get("product") or "Unknown Motherboard"
        self.lbl_hw_board.setText(board)
        mode_tag = "UEFI" if self.detector.is_uefi else "BIOS"
        self.lbl_hw_bios.setText(f"BIOS: {diag.get('bios_version', 'N/A')} ({mode_tag})")

        sb = diag.get("secure_boot")
        if sb is True:
            self.lbl_hw_sb.setText("Secure Boot: Enabled")
            self.lbl_hw_sb.setStyleSheet(f"font-size: 11px; color: {Theme.ACCENT_EMERALD_LIGHT}; background: transparent; border: none;")
        elif sb is False:
            self.lbl_hw_sb.setText("Secure Boot: Disabled")
            self.lbl_hw_sb.setStyleSheet(f"font-size: 11px; color: {Theme.ACCENT_AMBER_LIGHT}; background: transparent; border: none;")
        else:
            self.lbl_hw_sb.setText("Secure Boot: Unknown")
            self.lbl_hw_sb.setStyleSheet(f"font-size: 11px; color: {Theme.TEXT_MUTED}; background: transparent; border: none;")

        os_count = sum(1 for e in self.entries if e.os_family != "hardware")
        self.nav_buttons[0].setText(f"Boot Targets ({os_count})")
        self._set_status(f"Scan complete. Found {os_count} operating system(s).")

    def _on_boot_clicked(self, entry: OSEntry):
        dlg = RebootDialog(entry, self.boot_manager, self)
        if dlg.exec():
            self.refresh_all()

    def _on_default_clicked(self, entry: OSEntry):
        ans = QMessageBox.question(
            self,
            "Confirm Default OS",
            f"Set '{entry.name}' as the permanent default boot target?\n\n"
            "This updates UEFI boot priority so normal restarts boot into this OS.",
        )
        if ans == QMessageBox.StandardButton.Yes:
            ok, msg = self.boot_manager.set_default_boot(entry)
            if ok:
                QMessageBox.information(self, "Default OS Updated", msg)
                self.refresh_all()
            else:
                QMessageBox.critical(self, "Error", msg)

    def _on_clear_queued(self):
        ok, msg = self.boot_manager.clear_one_time_boot()
        if ok:
            self._set_status(msg)
            self.refresh_all()
        else:
            QMessageBox.warning(self, "Notice", msg)

    def _on_reboot_to_bios(self):
        ans = QMessageBox.question(
            self,
            "Reboot to UEFI BIOS Setup",
            "Restart your computer directly into the motherboard UEFI BIOS Setup screen now?",
        )
        if ans == QMessageBox.StandardButton.Yes:
            ok, msg = self.boot_manager.reboot_to_uefi_firmware()
            if ok and self.simulate_mode:
                QMessageBox.information(self, "Simulation Mode", msg)
            elif not ok:
                QMessageBox.critical(self, "Error", msg)

    def _on_reboot_to_recovery(self):
        label = "Boot Loader Menu" if IS_LINUX else "Windows Advanced Recovery Menu"
        ans = QMessageBox.question(self, f"Reboot to {label}", f"Restart into {label} now?")
        if ans == QMessageBox.StandardButton.Yes:
            ok, msg = self.boot_manager.reboot_to_recovery_menu()
            if ok and self.simulate_mode:
                QMessageBox.information(self, "Simulation Mode", msg)
            elif not ok:
                QMessageBox.critical(self, "Error", msg)

    def _on_elevate_clicked(self):
        if elevate_process():
            self.close()
            sys.exit(0)
        else:
            QMessageBox.critical(
                self,
                "Elevation Failed",
                "Could not elevate privileges (UAC / Polkit was declined or unavailable).",
            )
