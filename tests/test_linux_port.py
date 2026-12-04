"""
Unit tests for Linux backend port and PySide6 UI instantiation (Concept A).
"""

import os
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.os_detector import OSDetector, OSEntry
from core.boot_manager import BootManager
from core.bios_manager import BIOSManager
from core.esp_scanner import ESPScanner


SAMPLE_EFIBOOTMGR_OUTPUT = """
BootCurrent: 0002
Timeout: 5 seconds
BootNext: 0000
BootOrder: 0002,0000,0004,0005
Boot0000* Windows Boot Manager\tHD(1,GPT,11111111-2222-3333-4444-555555555555,0x800,0x32000)/File(\\EFI\\Microsoft\\Boot\\bootmgfw.efi)
Boot0002* Ubuntu\tHD(1,GPT,11111111-2222-3333-4444-555555555555,0x800,0x32000)/File(\\EFI\\ubuntu\\shimx64.efi)
Boot0004* Fedora\tHD(1,GPT,11111111-2222-3333-4444-555555555555,0x800,0x32000)/File(\\EFI\\fedora\\shimx64.efi)
Boot0005* UEFI: IP4 Realtek PCIe GBE Family Controller\tPciRoot(0x0)/Pci(0x1c,0x0)/MAC(001122334455,1)
"""

SAMPLE_BOOTCTL_JSON = """
[
  {
    "id": "ubuntu-6.8.0.conf",
    "title": "Ubuntu 24.04 LTS",
    "showTitle": "Ubuntu 24.04 LTS (6.8.0)",
    "efi": "/EFI/ubuntu/shimx64.efi",
    "isDefault": true,
    "isSelected": false,
    "isReported": true
  },
  {
    "id": "auto-windows",
    "title": "Windows Boot Manager",
    "efi": "/EFI/Microsoft/Boot/bootmgfw.efi",
    "isDefault": false,
    "isSelected": true,
    "isReported": false
  }
]
"""


class TestLinuxPort(unittest.TestCase):

    def test_efibootmgr_parsing(self):
        detector = OSDetector()
        entries = detector.parse_efibootmgr_output(SAMPLE_EFIBOOTMGR_OUTPUT)
        self.assertEqual(len(entries), 4)

        win = next(e for e in entries if e.identifier == "Boot0000")
        self.assertEqual(win.os_family, "windows")
        self.assertTrue(win.is_next_boot)
        self.assertFalse(win.is_current)
        self.assertIn("bootmgfw.efi", win.path)

        ubuntu = next(e for e in entries if e.identifier == "Boot0002")
        self.assertEqual(ubuntu.os_family, "ubuntu")
        self.assertTrue(ubuntu.is_current)
        self.assertTrue(ubuntu.is_default)

        fedora = next(e for e in entries if e.identifier == "Boot0004")
        self.assertEqual(fedora.os_family, "fedora")

        hw = next(e for e in entries if e.identifier == "Boot0005")
        self.assertEqual(hw.os_family, "hardware")
        self.assertEqual(hw.entry_type, "hardware")

    def test_bootctl_json_parsing(self):
        detector = OSDetector()
        entries = detector.parse_bootctl_json(SAMPLE_BOOTCTL_JSON)
        self.assertEqual(len(entries), 2)
        self.assertEqual(entries[0].identifier, "bootctl:ubuntu-6.8.0.conf")
        self.assertEqual(entries[0].os_family, "ubuntu")
        self.assertTrue(entries[0].is_current)
        self.assertTrue(entries[1].is_next_boot)

    def test_linux_boot_manager_commands(self):
        bm = BootManager(simulate=True, platform_override="linux")
        entry = OSEntry(
            identifier="Boot0002",
            name="Ubuntu",
            entry_type="firmware_app",
            os_family="ubuntu",
        )
        ok, msg = bm.set_one_time_boot(entry)
        self.assertTrue(ok)
        self.assertIn("BootNext=0002", msg)
        self.assertTrue(any("efibootmgr -n 0002" in line for line in bm.log_history))

        ok_clr, _ = bm.clear_one_time_boot()
        self.assertTrue(ok_clr)
        self.assertTrue(any("efibootmgr -N" in line for line in bm.log_history))

        ok_def, _ = bm.set_default_boot(entry)
        self.assertTrue(ok_def)
        self.assertTrue(any("efibootmgr -o 0002" in line for line in bm.log_history))

        ok_fw, _ = bm.reboot_to_uefi_firmware()
        self.assertTrue(ok_fw)
        self.assertTrue(any("systemctl reboot --firmware-setup" in line for line in bm.log_history))

    def test_linux_bios_manager_simulation(self):
        bios_mgr = BIOSManager(simulate=True, platform_override="linux")
        ok_t, msg_t = bios_mgr.set_boot_timeout(8)
        self.assertTrue(ok_t)
        self.assertIn("8 second(s)", msg_t)

        ok_fs, msg_fs = bios_mgr.set_fast_startup(False)
        self.assertTrue(ok_fs)
        self.assertIn("Windows-specific", msg_fs)

        ok_rtc, _ = bios_mgr.set_rtc_utc(True)
        self.assertTrue(ok_rtc)

        ok_ord, _ = bios_mgr.set_uefi_boot_order(["Boot0002", "Boot0000"])
        self.assertTrue(ok_ord)

    def test_esp_directory_scan_helper(self):
        import tempfile
        import shutil

        tmp = tempfile.mkdtemp()
        try:
            efi = os.path.join(tmp, "EFI")
            os.makedirs(os.path.join(efi, "ubuntu"))
            os.makedirs(os.path.join(efi, "Microsoft"))
            with open(os.path.join(efi, "ubuntu", "shimx64.efi"), "wb") as f:
                f.write(b"MZ")
            with open(os.path.join(efi, "Microsoft", "bootmgfw.efi"), "wb") as f:
                f.write(b"MZ")

            scanner = ESPScanner()
            loaders = scanner._scan_efi_dir(efi, sep="/")
            self.assertEqual(len(loaders), 2)
            self.assertEqual(loaders[0].os_family, "windows")
            self.assertEqual(loaders[1].os_family, "ubuntu")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_pyside6_ui_instantiation(self):
        """Verifies Concept A PySide6 AppWindow constructs cleanly in offscreen mode."""
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ui.app_window import AppWindow

        app = QApplication.instance() or QApplication([])
        win = AppWindow(simulate_mode=True)
        self.assertEqual(win.stack.count(), 4)
        self.assertGreaterEqual(len(win.entries), 3)
        win.close()


if __name__ == "__main__":
    unittest.main()
