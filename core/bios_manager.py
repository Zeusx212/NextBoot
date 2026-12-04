"""
BIOS & Firmware Manager module for NextBoot.
Provides UEFI boot order editing, timeout configuration, motherboard diagnostics,
UEFI NVRAM OsIndications (boot-to-firmware flag), hardware/power/virtualization policies,
and dual-boot tweaks across Windows and Linux.
"""

import os
import re
import struct
import ctypes
from dataclasses import dataclass, field
from typing import Dict, List, Tuple, Any, Optional

from core.platform_info import (
    IS_WINDOWS,
    IS_LINUX,
    run_system_command,
    detect_linux_dmi_info,
    detect_linux_secure_boot,
    read_sysfs_file,
)

if IS_WINDOWS:
    import winreg
    from ctypes import wintypes


EFI_GLOBAL_VARIABLE_GUID = "{8BE4DF61-93CA-11D2-AA0D-00E098032B8C}"
EFI_OS_INDICATIONS_BOOT_TO_FW_UI = 0x0000000000000001


@dataclass(frozen=True)
class FirmwareOptionSpec:
    """Declarative specification for an editable UEFI / BIOS / Boot setting."""
    key: str
    category: str
    label: str
    description: str
    kind: str  # 'bool' or 'enum'
    default_value: Any
    choices: Tuple[str, ...] = ()
    bcd_target: str = "{current}"
    bcd_key: str = ""
    delete_on_values: Tuple[str, ...] = ()
    linux_supported: bool = False
    windows_supported: bool = True


FIRMWARE_OPTION_SPECS: List[FirmwareOptionSpec] = [
    # --- Category 1: UEFI & Dual-Boot Health ---
    FirmwareOptionSpec(
        key="rtc_utc",
        category="UEFI & Dual-Boot Health",
        label="Hardware RTC Clock in UTC",
        description="Stores UTC in motherboard CMOS clock so Windows and Linux clocks stay synchronized.",
        kind="bool",
        default_value=False,
        linux_supported=True,
    ),
    FirmwareOptionSpec(
        key="disable_fast_startup",
        category="UEFI & Dual-Boot Health",
        label="Disable Windows Fast Startup",
        description="Disables hybrid hibernation (HiberbootEnabled=0) to prevent NTFS partition locks in Linux.",
        kind="bool",
        default_value=True,
        linux_supported=False,
    ),
    FirmwareOptionSpec(
        key="boot_to_fw_next",
        category="UEFI & Dual-Boot Health",
        label="Enter UEFI BIOS Setup on Next Reboot",
        description="Sets EFI OsIndications bit 0 so your next manual restart boots straight into BIOS Setup.",
        kind="bool",
        default_value=False,
        linux_supported=True,
    ),
    FirmwareOptionSpec(
        key="displaybootmenu",
        category="UEFI & Dual-Boot Health",
        label="Always Show Boot Manager Menu",
        description="Forces the UEFI/Windows boot menu to appear on every startup instead of auto-skipping.",
        kind="bool",
        default_value=False,
        bcd_target="{bootmgr}",
        bcd_key="displaybootmenu",
        linux_supported=False,
    ),
    FirmwareOptionSpec(
        key="bootmenupolicy",
        category="UEFI & Dual-Boot Health",
        label="Boot Menu Interface Style",
        description="Standard shows the modern graphical menu; Legacy enables classic F8 advanced text boot.",
        kind="enum",
        default_value="Standard",
        choices=("Standard", "Legacy"),
        bcd_target="{current}",
        bcd_key="bootmenupolicy",
    ),

    # --- Category 2: Hardware, Power & Timing ---
    FirmwareOptionSpec(
        key="hibernate_enabled",
        category="Hardware, Power & Timing",
        label="System Hibernation (ACPI S4)",
        description="Enables or disables hiberfil.sys and ACPI S4 hibernation power state support.",
        kind="bool",
        default_value=True,
        linux_supported=False,
    ),
    FirmwareOptionSpec(
        key="usefirmwarepcisettings",
        category="Hardware, Power & Timing",
        label="Use BIOS-Configured PCI Resources",
        description="Instructs the OS to respect UEFI/BIOS PCI BAR & IRQ allocation instead of rebalancing.",
        kind="enum",
        default_value="Default",
        choices=("Default", "Yes", "No"),
        bcd_target="{current}",
        bcd_key="usefirmwarepcisettings",
        delete_on_values=("Default",),
    ),
    FirmwareOptionSpec(
        key="useplatformclock",
        category="Hardware, Power & Timing",
        label="Hardware Platform Clock (HPET)",
        description="Forces the OS timer to use the motherboard's hardware HPET counter (Default lets OS choose TSC).",
        kind="enum",
        default_value="Default",
        choices=("Default", "Yes", "No"),
        bcd_target="{current}",
        bcd_key="useplatformclock",
        delete_on_values=("Default",),
    ),
    FirmwareOptionSpec(
        key="x2apicpolicy",
        category="Hardware, Power & Timing",
        label="Extended x2APIC Interrupt Mode",
        description="Controls chipset/CPU x2APIC mode for high-core-count processors.",
        kind="enum",
        default_value="Default",
        choices=("Default", "Enable", "Disable"),
        bcd_target="{current}",
        bcd_key="x2apicpolicy",
        delete_on_values=("Default",),
    ),
    FirmwareOptionSpec(
        key="tpmbootentropy",
        category="Hardware, Power & Timing",
        label="TPM Hardware Boot Entropy",
        description="Seeds OS cryptographic RNG directly from the motherboard's TPM 2.0 chip during boot.",
        kind="enum",
        default_value="Default",
        choices=("Default", "ForceEnable", "ForceDisable"),
        bcd_target="{current}",
        bcd_key="tpmbootentropy",
        delete_on_values=("Default",),
    ),

    # --- Category 3: Virtualization & Security ---
    FirmwareOptionSpec(
        key="hypervisorlaunchtype",
        category="Virtualization & Security",
        label="Hypervisor Launch Type (Hyper-V)",
        description="Auto enables Windows Hypervisor (WSL2/VBS); Off frees raw VT-x/AMD-V for VMware/VirtualBox.",
        kind="enum",
        default_value="Auto",
        choices=("Auto", "Off"),
        bcd_target="{current}",
        bcd_key="hypervisorlaunchtype",
    ),
    FirmwareOptionSpec(
        key="hypervisoriommupolicy",
        category="Virtualization & Security",
        label="Hypervisor Hardware IOMMU Policy",
        description="Controls AMD-Vi / Intel VT-d DMA remapping enforcement by the hypervisor.",
        kind="enum",
        default_value="Default",
        choices=("Default", "Enable", "Disable"),
        bcd_target="{current}",
        bcd_key="hypervisoriommupolicy",
        delete_on_values=("Default",),
    ),
    FirmwareOptionSpec(
        key="vsmlaunchtype",
        category="Virtualization & Security",
        label="Virtual Secure Mode (VSM / HVCI Base)",
        description="Controls hardware-backed Virtualization-Based Security isolation at early boot.",
        kind="enum",
        default_value="Auto",
        choices=("Auto", "Off"),
        bcd_target="{current}",
        bcd_key="vsmlaunchtype",
    ),
    FirmwareOptionSpec(
        key="nx",
        category="Virtualization & Security",
        label="Hardware DEP / NX Protection Policy",
        description="Configures CPU No-Execute (XD/NX) memory page protection enforcement.",
        kind="enum",
        default_value="OptIn",
        choices=("OptIn", "OptOut", "AlwaysOn", "AlwaysOff"),
        bcd_target="{current}",
        bcd_key="nx",
    ),

    # --- Category 4: Boot Display & Recovery ---
    FirmwareOptionSpec(
        key="highestmode",
        category="Boot Display & Recovery",
        label="Native Resolution Firmware Splash",
        description="Forces the UEFI bootloader & splash screen to render at the monitor's highest resolution.",
        kind="bool",
        default_value=False,
        bcd_target="{bootmgr}",
        bcd_key="highestmode",
    ),
    FirmwareOptionSpec(
        key="bootuxdisabled",
        category="Boot Display & Recovery",
        label="Disable Boot Splash Graphics",
        description="Turns off the animated boot logo for minimal/headless startup.",
        kind="bool",
        default_value=False,
        bcd_target="{current}",
        bcd_key="bootuxdisabled",
    ),
    FirmwareOptionSpec(
        key="sos",
        category="Boot Display & Recovery",
        label="Verbose Boot Driver List (SOS)",
        description="Displays loaded kernel drivers and firmware initialization messages on screen during boot.",
        kind="bool",
        default_value=False,
        bcd_target="{current}",
        bcd_key="sos",
    ),
    FirmwareOptionSpec(
        key="bootstatuspolicy",
        category="Boot Display & Recovery",
        label="Boot Failure & Recovery Policy",
        description="Controls whether unexpected shutdowns or dual-boot restarts trigger Automatic Repair screens.",
        kind="enum",
        default_value="DisplayAllFailures",
        choices=("DisplayAllFailures", "IgnoreAllFailures", "IgnoreShutdownFailures"),
        bcd_target="{current}",
        bcd_key="bootstatuspolicy",
    ),
    FirmwareOptionSpec(
        key="safeboot",
        category="Boot Display & Recovery",
        label="Next-Boot Safe Mode",
        description="Boots Windows into Safe Mode (Minimal or Network) on restart. Set to Off for normal boot.",
        kind="enum",
        default_value="Off",
        choices=("Off", "Minimal", "Network"),
        bcd_target="{current}",
        bcd_key="safeboot",
        delete_on_values=("Off",),
    ),
]


class BIOSManager:
    """Controls motherboard firmware diagnostics, boot order, and editable BIOS/UEFI options."""

    def __init__(self, simulate: bool = False, platform_override: Optional[str] = None):
        self.simulate = simulate
        self.platform_override = platform_override
        self._sim_overrides: Dict[str, Any] = {}

    @property
    def _is_linux(self) -> bool:
        if self.platform_override:
            return self.platform_override.lower() == "linux"
        return IS_LINUX

    def _execute(self, cmd: List[str]) -> Tuple[bool, str]:
        """Runs a system command with error capture."""
        if self.simulate:
            return True, f"[SIMULATION] Command would execute: {' '.join(cmd)}"

        rc, out, err = run_system_command(cmd)
        output = (out + " " + err).strip()
        return (rc == 0), output

    @staticmethod
    def get_option_specs(for_linux: Optional[bool] = None) -> List[FirmwareOptionSpec]:
        """Returns declarative editable option specifications filtered for the active platform."""
        is_lin = IS_LINUX if for_linux is None else for_linux
        if is_lin:
            return [s for s in FIRMWARE_OPTION_SPECS if s.linux_supported]
        return [s for s in FIRMWARE_OPTION_SPECS if s.windows_supported]

    def get_firmware_diagnostics(self) -> Dict[str, Any]:
        """Reads motherboard, BIOS version, Secure Boot, and core dual-boot status."""
        info: Dict[str, Any] = {
            "platform": "Linux" if self._is_linux else "Windows",
            "manufacturer": "Unknown",
            "product": "Unknown Motherboard",
            "bios_version": "Unknown",
            "bios_date": "Unknown",
            "secure_boot": None,
            "fast_startup": False,
            "fast_startup_supported": not self._is_linux,
            "rtc_utc": True if self._is_linux else False,
            "hibernate_enabled": True,
            "timeout": 30,
        }

        if self._is_linux:
            dmi = detect_linux_dmi_info()
            info.update(dmi)
            info["secure_boot"] = detect_linux_secure_boot()
            info["rtc_utc"] = self._get_linux_rtc_utc()
            info["timeout"] = self.get_boot_timeout()
            return info

        if IS_WINDOWS:
            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\BIOS") as key:
                    for reg_name, field_name in (
                        ("BaseBoardManufacturer", "manufacturer"),
                        ("BaseBoardProduct", "product"),
                        ("BIOSVersion", "bios_version"),
                        ("BIOSReleaseDate", "bios_date"),
                    ):
                        try:
                            info[field_name] = winreg.QueryValueEx(key, reg_name)[0]
                        except Exception:
                            pass
            except Exception:
                pass

            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\SecureBoot\State") as key:
                    info["secure_boot"] = (winreg.QueryValueEx(key, "UEFISecureBootEnabled")[0] == 1)
            except Exception:
                info["secure_boot"] = None

            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Session Manager\Power") as key:
                    info["fast_startup"] = (winreg.QueryValueEx(key, "HiberbootEnabled")[0] == 1)
            except Exception:
                info["fast_startup"] = False

            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation") as key:
                    info["rtc_utc"] = (winreg.QueryValueEx(key, "RealTimeIsUniversal")[0] == 1)
            except Exception:
                info["rtc_utc"] = False

            try:
                with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"SYSTEM\CurrentControlSet\Control\Power") as key:
                    try:
                        info["hibernate_enabled"] = (winreg.QueryValueEx(key, "HibernateEnabled")[0] == 1)
                    except Exception:
                        info["hibernate_enabled"] = (winreg.QueryValueEx(key, "HibernateEnabledDefault")[0] == 1)
            except Exception:
                pass

        info["timeout"] = self.get_boot_timeout()
        return info

    def _read_bcd_kv(self, target: str) -> Dict[str, str]:
        """Queries a BCD entry and returns lowercased key -> raw value mapping."""
        if not IS_WINDOWS or self._is_linux or self.simulate:
            return {}
        rc, out, _ = run_system_command(["bcdedit", "/enum", target])
        if rc != 0 or not out:
            return {}
        kv: Dict[str, str] = {}
        for line in out.splitlines():
            m = re.match(r"^([a-zA-Z0-9_\-]+)\s{2,}(.+)$", line.strip())
            if m:
                kv[m.group(1).strip().lower()] = m.group(2).strip()
        return kv

    @staticmethod
    def _enable_win_system_env_privilege() -> bool:
        """Enables SeSystemEnvironmentPrivilege needed for UEFI NVRAM variable access on Windows."""
        if not IS_WINDOWS:
            return False
        try:
            class LUID(ctypes.Structure):
                _fields_ = [("LowPart", wintypes.DWORD), ("HighPart", wintypes.LONG)]

            class LUID_AND_ATTRIBUTES(ctypes.Structure):
                _fields_ = [("Luid", LUID), ("Attributes", wintypes.DWORD)]

            class TOKEN_PRIVILEGES(ctypes.Structure):
                _fields_ = [("PrivilegeCount", wintypes.DWORD), ("Privileges", LUID_AND_ATTRIBUTES * 1)]

            advapi32 = ctypes.windll.advapi32
            kernel32 = ctypes.windll.kernel32
            h_token = wintypes.HANDLE()
            # TOKEN_ADJUST_PRIVILEGES (0x20) | TOKEN_QUERY (0x08)
            if not advapi32.OpenProcessToken(kernel32.GetCurrentProcess(), 0x28, ctypes.byref(h_token)):
                return False
            try:
                luid = LUID()
                if not advapi32.LookupPrivilegeValueW(None, "SeSystemEnvironmentPrivilege", ctypes.byref(luid)):
                    return False
                tp = TOKEN_PRIVILEGES()
                tp.PrivilegeCount = 1
                tp.Privileges[0].Luid = luid
                tp.Privileges[0].Attributes = 0x2  # SE_PRIVILEGE_ENABLED
                advapi32.AdjustTokenPrivileges(h_token, False, ctypes.byref(tp), 0, None, None)
                return kernel32.GetLastError() == 0
            finally:
                kernel32.CloseHandle(h_token)
        except Exception:
            return False

    def get_boot_to_firmware_next(self) -> bool:
        """Reads UEFI OsIndications bit 0 (enter BIOS setup on next boot)."""
        if self.simulate:
            return bool(self._sim_overrides.get("boot_to_fw_next", False))

        if self._is_linux:
            efivars_dir = "/sys/firmware/efi/efivars"
            if os.path.isdir(efivars_dir):
                try:
                    for fname in os.listdir(efivars_dir):
                        if fname.startswith("OsIndications-"):
                            with open(os.path.join(efivars_dir, fname), "rb") as f:
                                data = f.read()
                            if len(data) >= 12:
                                val = struct.unpack("<Q", data[4:12])[0]
                                return bool(val & EFI_OS_INDICATIONS_BOOT_TO_FW_UI)
                except Exception:
                    pass
            return False

        if IS_WINDOWS and self._enable_win_system_env_privilege():
            try:
                buf = ctypes.create_string_buffer(8)
                size = ctypes.windll.kernel32.GetFirmwareEnvironmentVariableW(
                    "OsIndications",
                    EFI_GLOBAL_VARIABLE_GUID,
                    buf,
                    8,
                )
                if size == 8:
                    val = struct.unpack("<Q", buf.raw)[0]
                    return bool(val & EFI_OS_INDICATIONS_BOOT_TO_FW_UI)
            except Exception:
                pass
        return False

    def set_boot_to_firmware_next(self, enable: bool) -> Tuple[bool, str]:
        """Queues or clears UEFI OsIndications bit 0 so next manual reboot enters BIOS Setup."""
        if self.simulate:
            self._sim_overrides["boot_to_fw_next"] = enable
            state = "enabled" if enable else "cleared"
            return True, f"[SIMULATION] Next-boot UEFI BIOS Setup flag {state}."

        if self._is_linux:
            val_str = "true" if enable else "false"
            ok, out = self._execute(["bootctl", "reboot-to-firmware", val_str])
            if ok:
                return True, f"Next-boot UEFI BIOS Setup flag {'enabled' if enable else 'cleared'} via bootctl."
            return False, f"Failed to set OsIndications via bootctl: {out}"

        if IS_WINDOWS:
            if not self._enable_win_system_env_privilege():
                return False, "Administrator privileges with System Environment access are required."
            try:
                new_val = EFI_OS_INDICATIONS_BOOT_TO_FW_UI if enable else 0
                payload = struct.pack("<Q", new_val)
                ok = ctypes.windll.kernel32.SetFirmwareEnvironmentVariableW(
                    "OsIndications",
                    EFI_GLOBAL_VARIABLE_GUID,
                    payload,
                    len(payload),
                )
                if ok:
                    return True, f"Next-boot UEFI BIOS Setup flag {'enabled' if enable else 'cleared'}."
                err = ctypes.GetLastError()
                return False, f"SetFirmwareEnvironmentVariableW failed (Win32 error {err})."
            except Exception as e:
                return False, str(e)

        return False, "Unsupported platform."

    def set_hibernate_enabled(self, enable: bool) -> Tuple[bool, str]:
        """Enables or disables system hibernation (ACPI S4 / hiberfil.sys) on Windows."""
        if self._is_linux:
            return False, "Windows hibernation control is not applicable on Linux."
        state = "on" if enable else "off"
        if self.simulate:
            self._sim_overrides["hibernate_enabled"] = enable
            return True, f"[SIMULATION] Hibernation turned {state}."
        ok, out = self._execute(["powercfg", "/hibernate", state])
        if ok:
            return True, f"System hibernation turned {state}."
        return False, f"Failed to toggle hibernation: {out}"

    def get_advanced_options(self) -> Dict[str, Any]:
        """Reads current values of all supported editable BIOS/UEFI/Boot options."""
        diag = self.get_firmware_diagnostics()
        values: Dict[str, Any] = {}

        current_kv = self._read_bcd_kv("{current}")
        bootmgr_kv = self._read_bcd_kv("{bootmgr}")

        for spec in self.get_option_specs(for_linux=self._is_linux):
            if self.simulate and spec.key in self._sim_overrides:
                values[spec.key] = self._sim_overrides[spec.key]
                continue

            if spec.key == "rtc_utc":
                values[spec.key] = bool(diag.get("rtc_utc", False))
            elif spec.key == "disable_fast_startup":
                values[spec.key] = not bool(diag.get("fast_startup", False))
            elif spec.key == "hibernate_enabled":
                values[spec.key] = bool(diag.get("hibernate_enabled", True))
            elif spec.key == "boot_to_fw_next":
                values[spec.key] = self.get_boot_to_firmware_next()
            elif spec.bcd_key:
                source_kv = bootmgr_kv if spec.bcd_target == "{bootmgr}" else current_kv
                raw_val = source_kv.get(spec.bcd_key.lower())
                if raw_val is None:
                    values[spec.key] = spec.default_value
                elif spec.kind == "bool":
                    values[spec.key] = raw_val.lower() in ("yes", "true", "on", "1")
                else:
                    matched = next((c for c in spec.choices if c.lower() == raw_val.lower()), raw_val)
                    values[spec.key] = matched
            else:
                values[spec.key] = spec.default_value

        return values

    def set_advanced_option(self, key: str, value: Any) -> Tuple[bool, str]:
        """Applies a single editable BIOS/UEFI/Boot option safely."""
        if key == "rtc_utc":
            if self.simulate:
                self._sim_overrides[key] = bool(value)
            return self.set_rtc_utc(bool(value))
        if key == "disable_fast_startup":
            if self.simulate:
                self._sim_overrides[key] = bool(value)
            return self.set_fast_startup(not bool(value))
        if key == "hibernate_enabled":
            return self.set_hibernate_enabled(bool(value))
        if key == "boot_to_fw_next":
            return self.set_boot_to_firmware_next(bool(value))

        spec = next((s for s in FIRMWARE_OPTION_SPECS if s.key == key), None)
        if not spec or not spec.bcd_key:
            return False, f"Unknown firmware option: {key}"

        if self._is_linux and not spec.linux_supported:
            return False, f"Option '{spec.label}' is only supported on Windows BCD."

        if self.simulate:
            self._sim_overrides[key] = value

        if spec.kind == "bool":
            bcd_val = "Yes" if bool(value) else "No"
            ok, out = self._execute(["bcdedit", "/set", spec.bcd_target, spec.bcd_key, bcd_val])
            return (True, f"Updated '{spec.label}' to {bcd_val}.") if ok else (False, f"Failed: {out}")

        str_val = str(value)
        if str_val in spec.delete_on_values:
            if self.simulate:
                return True, f"[SIMULATION] Reset '{spec.label}' to firmware default ({str_val})."
            ok, out = self._execute(["bcdedit", "/deletevalue", spec.bcd_target, spec.bcd_key])
            # Ignore 'element not found' when already at default
            if ok or "not found" in out.lower():
                return True, f"Set '{spec.label}' to {str_val}."
            return False, f"Failed: {out}"

        ok, out = self._execute(["bcdedit", "/set", spec.bcd_target, spec.bcd_key, str_val])
        return (True, f"Updated '{spec.label}' to {str_val}.") if ok else (False, f"Failed: {out}")

    @staticmethod
    def _get_linux_rtc_utc() -> bool:
        """Checks whether Linux hardware RTC is configured in UTC (recommended)."""
        rc, out, _ = run_system_command(["timedatectl", "show", "-p", "LocalRTC", "--value"])
        if rc == 0 and out.strip():
            return out.strip().lower() in ("no", "false", "0")

        adj = read_sysfs_file("/etc/adjtime")
        if adj:
            lines = adj.splitlines()
            if len(lines) >= 3:
                return lines[2].strip().upper() != "LOCAL"
        return True

    def get_boot_timeout(self) -> int:
        """Retrieves current boot menu timeout in seconds."""
        if self.simulate:
            return 10

        if self._is_linux:
            rc, out, _ = run_system_command(["efibootmgr"])
            if rc == 0:
                for line in out.splitlines():
                    m = re.match(r"^Timeout:\s*(\d+)\s*seconds?", line.strip(), re.IGNORECASE)
                    if m:
                        return int(m.group(1))
            return 5

        if IS_WINDOWS:
            rc, out, _ = run_system_command(["bcdedit", "/enum", "{bootmgr}"])
            if rc == 0:
                for line in out.splitlines():
                    if "timeout" in line.lower():
                        parts = line.strip().split()
                        if len(parts) >= 2 and parts[-1].isdigit():
                            return int(parts[-1])
        return 30

    def set_boot_timeout(self, seconds: int) -> Tuple[bool, str]:
        """Sets the boot menu timeout in seconds."""
        sec = max(0, min(120, int(seconds)))

        if self._is_linux:
            ok, out = self._execute(["efibootmgr", "-t", str(sec)])
            if ok:
                return True, f"UEFI boot timeout set to {sec} second(s)."
            return False, f"Failed to set UEFI boot timeout: {out}"

        res1, out1 = self._execute(["bcdedit", "/timeout", str(sec)])
        res2, _ = self._execute(["bcdedit", "/set", "{fwbootmgr}", "timeout", str(sec)])
        if res1 or res2:
            return True, f"Boot timeout successfully set to {sec} second(s)."
        return False, f"Failed to set boot timeout: {out1}"

    def set_fast_startup(self, enable: bool) -> Tuple[bool, str]:
        """Enables or disables Windows Fast Startup."""
        if self._is_linux:
            return True, "Fast Startup is a Windows-specific hibernation lock setting (already inactive on Linux)."

        val = 1 if enable else 0
        action = "enabled" if enable else "disabled (Recommended for dual-boot)"
        if self.simulate:
            return True, f"[SIMULATION] Windows Fast Startup {action}."

        if not IS_WINDOWS:
            return False, "Windows registry unavailable on this platform."

        try:
            key_path = r"SYSTEM\CurrentControlSet\Control\Session Manager\Power"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "HiberbootEnabled", 0, winreg.REG_DWORD, val)
            return True, f"Windows Fast Startup has been {action}."
        except PermissionError:
            return False, "Access denied. Administrator privileges are required to toggle Fast Startup."
        except Exception as e:
            return False, f"Error configuring Fast Startup: {e}"

    def set_rtc_utc(self, enable: bool) -> Tuple[bool, str]:
        """Enables or disables hardware RTC clock in UTC."""
        action = "configured to UTC (Fixes dual-boot time drift)" if enable else "restored to Local Time"
        if self.simulate:
            return True, f"[SIMULATION] Hardware RTC clock {action}."

        if self._is_linux:
            local_flag = "0" if enable else "1"
            ok, out = self._execute(["timedatectl", "set-local-rtc", local_flag, "--adjust-system-clock"])
            if ok:
                return True, f"Linux RTC clock {action}."
            return False, f"Failed to configure RTC clock via timedatectl: {out}"

        if not IS_WINDOWS:
            return False, "Windows registry unavailable on this platform."

        val = 1 if enable else 0
        try:
            key_path = r"SYSTEM\CurrentControlSet\Control\TimeZoneInformation"
            with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, key_path, 0, winreg.KEY_SET_VALUE) as key:
                winreg.SetValueEx(key, "RealTimeIsUniversal", 0, winreg.REG_DWORD, val)
            return True, f"Hardware RTC clock has been {action}."
        except PermissionError:
            return False, "Access denied. Administrator privileges are required to modify clock synchronization."
        except Exception as e:
            return False, f"Error configuring RTC Clock: {e}"

    def set_uefi_boot_order(self, ordered_identifiers: List[str]) -> Tuple[bool, str]:
        """Updates the motherboard UEFI NVRAM boot order permanently."""
        if not ordered_identifiers:
            return False, "Identifier list cannot be empty."

        if self._is_linux:
            nums = []
            for ident in ordered_identifiers:
                m = re.match(r"^(?:Boot)?([0-9A-Fa-f]{4})$", ident.strip())
                if m:
                    nums.append(m.group(1).upper())
            if not nums:
                return False, "No valid efibootmgr BootXXXX identifiers found to reorder."
            ok, out = self._execute(["efibootmgr", "-o", ",".join(nums)])
            if ok:
                return True, "Motherboard UEFI BootOrder updated successfully."
            return False, f"Failed to update UEFI BootOrder: {out}"

        cmd = ["bcdedit", "/set", "{fwbootmgr}", "displayorder"] + ordered_identifiers
        success, out = self._execute(cmd)
        if success:
            self._execute(["bcdedit", "/set", "{fwbootmgr}", "default", ordered_identifiers[0]])
            return True, "Motherboard UEFI boot order updated successfully."

        cmd2 = ["bcdedit", "/displayorder"] + ordered_identifiers
        s2, o2 = self._execute(cmd2)
        if s2:
            return True, "Boot Manager display order updated successfully."

        return False, f"Failed to update boot order: {out} / {o2}"
