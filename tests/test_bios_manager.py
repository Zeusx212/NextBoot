"""
Unit tests for BIOSManager
"""

import os
import sys
import unittest

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from core.bios_manager import BIOSManager

class TestBIOSManager(unittest.TestCase):

    def setUp(self):
        self.mgr = BIOSManager(simulate=True)

    def test_firmware_diagnostics_structure(self):
        diag = self.mgr.get_firmware_diagnostics()
        self.assertIn("manufacturer", diag)
        self.assertIn("product", diag)
        self.assertIn("bios_version", diag)
        self.assertIn("fast_startup", diag)
        self.assertIn("rtc_utc", diag)
        self.assertIn("timeout", diag)

    def test_timeout_simulation(self):
        success, msg = self.mgr.set_boot_timeout(15)
        self.assertTrue(success)
        self.assertIn("15 second(s)", msg)

    def test_fast_startup_simulation(self):
        success, msg = self.mgr.set_fast_startup(False)
        self.assertTrue(success)
        self.assertIn("disabled", msg.lower())

    def test_rtc_utc_simulation(self):
        success, msg = self.mgr.set_rtc_utc(True)
        self.assertTrue(success)
        self.assertIn("utc", msg.lower())

    def test_boot_order_simulation(self):
        guids = ["{fa6c9a30-84c1-11ee-8bb4-806e6f6e6963}", "{current}"]
        success, msg = self.mgr.set_uefi_boot_order(guids)
        self.assertTrue(success)

    def test_advanced_options_specs_and_simulation(self):
        win_specs = self.mgr.get_option_specs(for_linux=False)
        self.assertGreaterEqual(len(win_specs), 15)
        for spec in win_specs:
            self.assertTrue(len(spec.label.strip()) > 0)
            self.assertTrue(len(spec.description.strip()) > 10)

        lin_specs = self.mgr.get_option_specs(for_linux=True)
        lin_keys = {s.key for s in lin_specs}
        self.assertIn("rtc_utc", lin_keys)
        self.assertIn("boot_to_fw_next", lin_keys)
        self.assertNotIn("hypervisorlaunchtype", lin_keys)

        # Toggle enum, bool, delete_on_values, hibernate, and OsIndications in simulation
        ok_hyp, _ = self.mgr.set_advanced_option("hypervisorlaunchtype", "Off")
        self.assertTrue(ok_hyp)
        ok_def, _ = self.mgr.set_advanced_option("useplatformclock", "Default")
        self.assertTrue(ok_def)
        ok_fw, _ = self.mgr.set_advanced_option("boot_to_fw_next", True)
        self.assertTrue(ok_fw)
        ok_hib, _ = self.mgr.set_advanced_option("hibernate_enabled", False)
        self.assertTrue(ok_hib)

        opts = self.mgr.get_advanced_options()
        self.assertEqual(opts["hypervisorlaunchtype"], "Off")
        self.assertTrue(opts["boot_to_fw_next"])
        self.assertFalse(opts["hibernate_enabled"])

    def test_ui_settings_page_tooltips(self):
        os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
        from PySide6.QtWidgets import QApplication
        from ui.pages import UEFISettingsPage

        app = QApplication.instance() or QApplication([])
        page = UEFISettingsPage(self.mgr)
        self.assertEqual(len(page._option_widgets), len(self.mgr.get_option_specs()))
        for key, (spec, widget) in page._option_widgets.items():
            self.assertIn(spec.description, widget.toolTip())

if __name__ == "__main__":
    unittest.main()
