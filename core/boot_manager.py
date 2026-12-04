"""
Boot Manager module for NextBoot.
Controls one-time boot sequence, permanent default OS selection, and system restarts
across Windows (bcdedit / shutdown) and Linux (efibootmgr / bootctl / systemctl).
"""

import re
from typing import Tuple, List, Optional
from core.os_detector import OSEntry
from core.platform_info import IS_LINUX, run_system_command


class BootManager:
    """Manages BCD / UEFI NVRAM bootsequence configuration and system reboot triggers."""

    def __init__(self, simulate: bool = False, platform_override: Optional[str] = None):
        self.simulate = simulate
        self.platform_override = platform_override  # Optional 'windows' or 'linux' for testing
        self.log_history: List[str] = []

    @property
    def _is_linux(self) -> bool:
        if self.platform_override:
            return self.platform_override.lower() == "linux"
        return IS_LINUX

    def _log(self, msg: str):
        self.log_history.append(msg)
        print(f"[BootManager] {msg}")

    def _execute(self, cmd: List[str]) -> Tuple[bool, str]:
        """Runs a system command with logging and simulation support."""
        self._log(f"Executing: {' '.join(cmd)}")
        if self.simulate:
            self._log("[SIMULATION] Command would be executed in real mode.")
            return True, "[SIMULATION] Command executed successfully."

        rc, out, err = run_system_command(cmd)
        output = (out + " " + err).strip()
        if rc == 0:
            self._log(f"Success: {output}")
            return True, output
        self._log(f"Failed (code {rc}): {output}")
        return False, output

    @staticmethod
    def _extract_linux_bootnum(identifier: str) -> Optional[str]:
        """Extracts 4-digit hex BootNum from 'Boot0002' or '0002'."""
        m = re.match(r"^(?:Boot)?([0-9A-Fa-f]{4})$", identifier.strip())
        return m.group(1).upper() if m else None

    def set_one_time_boot(self, entry: OSEntry) -> Tuple[bool, str]:
        """
        Configures the system to boot into the specified OS once on next restart.
        Handles Windows BCD entries and Linux efibootmgr / bootctl entries.
        """
        ident = entry.identifier
        if not ident:
            return False, "Target entry does not have a valid identifier."

        if self._is_linux:
            if ident.startswith("bootctl:"):
                bc_id = ident.split(":", 1)[1]
                success, out = self._execute(["bootctl", "set-oneshot", bc_id])
                if success:
                    return True, f"Scheduled one-time systemd-boot entry for '{entry.name}'."
                return False, f"Failed to schedule systemd-boot oneshot: {out}"

            bootnum = self._extract_linux_bootnum(ident)
            if not bootnum:
                return False, f"Invalid Linux UEFI boot identifier: '{ident}'."

            success, out = self._execute(["efibootmgr", "-n", bootnum])
            if success:
                return True, f"Successfully scheduled BootNext={bootnum} for '{entry.name}'."
            return False, f"Failed to set BootNext via efibootmgr: {out}"

        # Windows BCD flows
        if entry.entry_type == "firmware_app":
            success, out = self._execute(["bcdedit", "/set", "{fwbootmgr}", "bootsequence", ident])
            if success:
                return True, f"Successfully scheduled one-time boot for '{entry.name}' in UEFI Firmware Boot Manager."

            success2, out2 = self._execute(["bcdedit", "/bootsequence", ident])
            if success2:
                return True, f"Successfully scheduled one-time boot for '{entry.name}'."
            return False, f"Failed to set UEFI bootsequence: {out}\nFallback error: {out2}"

        if entry.entry_type == "osloader":
            success, out = self._execute(["bcdedit", "/bootsequence", ident])
            if success:
                return True, f"Successfully scheduled one-time boot for '{entry.name}' in Windows Boot Manager."
            return False, f"Failed to set Windows Boot Loader bootsequence: {out}"

        success_fw, out_fw = self._execute(["bcdedit", "/set", "{fwbootmgr}", "bootsequence", ident])
        if success_fw:
            return True, f"Successfully scheduled one-time boot for '{entry.name}'."

        success_d, out_d = self._execute(["bcdedit", "/bootsequence", ident])
        if success_d:
            return True, f"Successfully scheduled one-time boot for '{entry.name}'."

        return False, f"Failed to set bootsequence: {out_fw} / {out_d}"

    def clear_one_time_boot(self) -> Tuple[bool, str]:
        """Clears any pending one-time boot sequence."""
        if self._is_linux:
            success, out = self._execute(["efibootmgr", "-N"])
            if success:
                return True, "Cleared Linux UEFI BootNext entry. Next reboot follows standard BootOrder."
            return False, f"Could not clear BootNext: {out}"

        res1, out1 = self._execute(["bcdedit", "/deletevalue", "{fwbootmgr}", "bootsequence"])
        res2, _ = self._execute(["bcdedit", "/deletevalue", "{bootmgr}", "bootsequence"])
        if res1 or res2:
            return True, "One-time boot sequence has been cleared. Next reboot will follow standard boot order."
        return False, f"Could not clear boot sequence (it may already be empty): {out1}"

    def set_default_boot(self, entry: OSEntry) -> Tuple[bool, str]:
        """Sets the specified OS as the permanent default boot entry."""
        ident = entry.identifier
        if not ident:
            return False, "Target entry does not have a valid identifier."

        if self._is_linux:
            if ident.startswith("bootctl:"):
                bc_id = ident.split(":", 1)[1]
                s, o = self._execute(["bootctl", "set-default", bc_id])
                return (True, f"'{entry.name}' set as systemd-boot default.") if s else (False, o)

            bootnum = self._extract_linux_bootnum(ident)
            if not bootnum:
                return False, f"Invalid Linux UEFI boot identifier: '{ident}'."

            # Query current BootOrder so we prepend bootnum cleanly
            current_order: List[str] = []
            if not self.simulate:
                rc, out, _ = run_system_command(["efibootmgr"])
                if rc == 0:
                    for line in out.splitlines():
                        if line.startswith("BootOrder:"):
                            current_order = [
                                x.strip().upper()
                                for x in line.split(":", 1)[1].split(",")
                                if x.strip()
                            ]
                            break

            new_order = [bootnum] + [b for b in current_order if b != bootnum]
            success, out = self._execute(["efibootmgr", "-o", ",".join(new_order)])
            if success:
                return True, f"'{entry.name}' ({bootnum}) is now first in UEFI BootOrder."
            return False, f"Failed to update BootOrder: {out}"

        # Windows BCD flows
        if entry.entry_type == "firmware_app":
            s1, o1 = self._execute(["bcdedit", "/set", "{fwbootmgr}", "default", ident])
            s2, _ = self._execute(["bcdedit", "/set", "{fwbootmgr}", "displayorder", ident, "/addfirst"])
            if s1 or s2:
                return True, f"'{entry.name}' is now set as the permanent default boot entry in UEFI."
            return False, f"Failed to set default: {o1}"

        if entry.entry_type == "osloader":
            s, o = self._execute(["bcdedit", "/default", ident])
            if s:
                return True, f"'{entry.name}' is now set as the default Windows OS."
            return False, f"Failed to set default OS: {o}"

        return self._execute(["bcdedit", "/default", ident])

    def reboot(self, delay_seconds: int = 0) -> Tuple[bool, str]:
        """Initiates a system restart."""
        if self._is_linux:
            if delay_seconds <= 0:
                return self._execute(["systemctl", "reboot"])
            # systemd / shutdown handles minute granularity; use shutdown -r +1 or sleep-free schedule if >=60s
            mins = max(1, (int(delay_seconds) + 59) // 60) if delay_seconds >= 60 else 0
            if mins > 0:
                return self._execute(["shutdown", "-r", f"+{mins}"])
            return self._execute(["systemctl", "reboot"])

        return self._execute(["shutdown", "/r", "/t", str(max(0, delay_seconds)), "/f"])

    def abort_reboot(self) -> Tuple[bool, str]:
        """Aborts a pending timed restart."""
        if self._is_linux:
            return self._execute(["shutdown", "-c"])
        return self._execute(["shutdown", "/a"])

    def reboot_to_uefi_firmware(self) -> Tuple[bool, str]:
        """Reboots directly into motherboard UEFI BIOS setup interface."""
        if self._is_linux:
            return self._execute(["systemctl", "reboot", "--firmware-setup"])

        success, out = self._execute(["shutdown", "/r", "/fw", "/t", "0", "/f"])
        if not success:
            return self._execute(["shutdown", "/r", "/fw", "/t", "1"])
        return success, out

    def reboot_to_recovery_menu(self) -> Tuple[bool, str]:
        """Reboots into Windows Recovery Menu or Linux Boot Loader Menu."""
        if self._is_linux:
            return self._execute(["systemctl", "reboot", "--boot-loader-menu=10"])
        return self._execute(["shutdown", "/r", "/o", "/t", "0", "/f"])
