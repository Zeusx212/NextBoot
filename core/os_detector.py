"""
OS Detector module for NextBoot.
Discovers installed operating systems and boot targets across Windows (BCD / UEFI NVRAM)
and Linux (efibootmgr / systemd-boot / UEFI sysfs).
"""

import os
import re
import json
import subprocess
from typing import List, Dict, Any, Optional, Tuple
from core.platform_info import IS_WINDOWS, IS_LINUX, run_system_command

class OSEntry:
    """Represents a detected operating system or boot target."""
    def __init__(self,
                 identifier: str,
                 name: str,
                 entry_type: str, # 'firmware_app', 'osloader', 'bootmgr', 'hardware', 'esp_file'
                 path: str = "",
                 device: str = "",
                 os_family: str = "generic",
                 is_current: bool = False,
                 is_default: bool = False,
                 is_next_boot: bool = False,
                 raw_data: Optional[Dict[str, Any]] = None):
        self.identifier = identifier
        self.name = name
        self.entry_type = entry_type
        self.path = path
        self.device = device
        self.os_family = os_family  # windows, ubuntu, fedora, arch, debian, mint, etc.
        self.is_current = is_current
        self.is_default = is_default
        self.is_next_boot = is_next_boot
        self.raw_data = raw_data or {}

    def to_dict(self) -> Dict[str, Any]:
        return {
            "identifier": self.identifier,
            "name": self.name,
            "entry_type": self.entry_type,
            "path": self.path,
            "device": self.device,
            "os_family": self.os_family,
            "is_current": self.is_current,
            "is_default": self.is_default,
            "is_next_boot": self.is_next_boot,
        }

    def __repr__(self) -> str:
        flags = []
        if self.is_current: flags.append("CURRENT")
        if self.is_default: flags.append("DEFAULT")
        if self.is_next_boot: flags.append("NEXT_BOOT")
        flag_str = f" [{', '.join(flags)}]" if flags else ""
        return f"<OSEntry {self.name} ({self.os_family}) {self.identifier}{flag_str}>"


class OSDetector:
    """Discovers and parses all installed OS boot entries on Windows."""

    # Distro / OS classification rules (matching against description & path)
    DISTRO_RULES = [
        ("ubuntu", [r"ubuntu", r"shimx64\.efi.*ubuntu", r"grubx64\.efi.*ubuntu"]),
        ("fedora", [r"fedora", r"shimx64\.efi.*fedora"]),
        ("debian", [r"debian"]),
        ("arch", [r"arch\s*linux", r"arch", r"endeavour", r"garuda"]),
        ("mint", [r"linux\s*mint", r"mint"]),
        ("pop_os", [r"pop!_os", r"pop_os", r"system76"]),
        ("manjaro", [r"manjaro"]),
        ("opensuse", [r"opensuse", r"suse"]),
        ("kali", [r"kali"]),
        ("zorin", [r"zorin"]),
        ("elementary", [r"elementary"]),
        ("steamos", [r"steamos", r"holoiso", r"bazzite", r"chimera"]),
        ("redhat", [r"red\s*hat", r"rhel", r"centos", r"almalinux", r"rocky"]),
        ("macos", [r"opencore", r"clover", r"macos", r"mac\s*os", r"hackintosh"]),
        ("freebsd", [r"freebsd", r"openbsd", r"netbsd"]),
        ("android", [r"android", r"bliss", r"primeos", r"chromeos"]),
        ("grub", [r"grub", r"refind", r"systemd-boot", r"linux"]),
        ("windows", [r"windows", r"winload", r"bootmgfw"]),
    ]

    HARDWARE_PATTERNS = [
        r"realtek", r"intel.*boot", r"pcie\s*gbe", r"ipv4", r"ipv6",
        r"network\s*boot", r"pxe", r"cd/dvd", r"hard\s*drive", r"usb",
        r"removable", r"setup", r"diagnostic", r"memdiag"
    ]

    def __init__(self):
        self.last_error = None
        self.firmware_bootsequence = None
        self.bootmgr_bootsequence = None
        self.firmware_default = None
        self.bootmgr_default = None
        self.is_uefi = self._detect_uefi()

    def _detect_uefi(self) -> bool:
        """Checks if current system booted in UEFI mode."""
        if IS_LINUX:
            return os.path.isdir("/sys/firmware/efi")
        try:
            system_root = os.environ.get("SystemRoot", r"C:\Windows")
            panther_setup = os.path.join(system_root, "Panther", "setupact.log")
            if os.path.exists(panther_setup):
                with open(panther_setup, "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if "Callback_BootEnvironmentDetect: Detected boot environment: EFI" in line:
                            return True
                        if "Callback_BootEnvironmentDetect: Detected boot environment: BIOS" in line:
                            return False
        except Exception:
            pass
        return True  # Default assume modern UEFI

    def classify_os_family(self, full_text: str) -> Tuple[str, bool]:
        """Classifies an OS family and whether the target is a hardware/network device."""
        low = full_text.lower()
        for hw_pat in self.HARDWARE_PATTERNS:
            if re.search(hw_pat, low):
                return "hardware", True

        for family, patterns in self.DISTRO_RULES:
            for p in patterns:
                if re.search(p, low):
                    return family, False

        return "other", False

    def run_bcdedit(self, args: List[str]) -> str:
        """Executes bcdedit on Windows and returns stdout."""
        if not IS_WINDOWS:
            return ""
        rc, out, err = run_system_command(["bcdedit"] + args)
        if rc != 0:
            msg = err.strip() or out.strip()
            self.last_error = f"bcdedit error (code {rc}): {msg}"
            return ""
        return out

    def parse_raw_bcd_blocks(self, text: str) -> List[Dict[str, Any]]:
        """Parses bcdedit tabular output into structured dictionaries."""
        entries = []
        current_entry = {}
        current_header = ""
        current_key = None

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue

            # Separator lines like "-------------------"
            if re.match(r'^-{3,}$', stripped):
                continue

            # Match standard "key               value"
            kv_match = re.match(r'^([a-zA-Z0-9_\-\.\(\)\s]+?)\s{2,}(.+)$', line)
            continuation_match = re.match(r'^\s{10,}(.+)$', line)

            if kv_match:
                key = kv_match.group(1).strip().lower()
                val = kv_match.group(2).strip()

                if key == 'identifier':
                    if current_entry.get('identifier'):
                        entries.append(current_entry)
                        current_entry = {}
                    current_entry['header'] = current_header
                    current_entry['identifier'] = val
                    current_key = 'identifier'
                else:
                    current_entry[key] = val
                    current_key = key
            elif continuation_match and current_key:
                val = continuation_match.group(1).strip()
                existing = current_entry.get(current_key, '')
                if isinstance(existing, list):
                    existing.append(val)
                elif existing:
                    current_entry[current_key] = [existing, val]
                else:
                    current_entry[current_key] = val
            else:
                current_header = stripped
                current_key = None

        if current_entry.get('identifier'):
            entries.append(current_entry)

        return entries

    def classify_entry(self, entry_dict: Dict[str, Any]) -> OSEntry:
        """Classifies a parsed BCD entry into a typed OSEntry."""
        ident = entry_dict.get("identifier", "").strip()
        header = entry_dict.get("header", "").lower()
        desc = entry_dict.get("description", "").strip()
        path = entry_dict.get("path", "").strip()
        device = entry_dict.get("device", "") or entry_dict.get("osdevice", "")

        # If description is missing, synthesize from header/ident
        if not desc:
            if ident.lower() == "{fwbootmgr}":
                desc = "Firmware Boot Manager"
            elif ident.lower() == "{bootmgr}":
                desc = "Windows Boot Manager"
            elif ident.lower() == "{current}":
                desc = "Current Windows Installation"
            else:
                desc = f"Boot Entry {ident[:8]}"

        # Determine entry category
        if "firmware boot manager" in header or ident.lower() == "{fwbootmgr}":
            entry_type = "firmware_mgr"
        elif "windows boot manager" in header or ident.lower() == "{bootmgr}":
            entry_type = "bootmgr"
        elif "firmware application" in header:
            entry_type = "firmware_app"
        elif "windows boot loader" in header or "osloader" in header:
            entry_type = "osloader"
        else:
            entry_type = "unknown"

        # Check if hardware / network device and OS family
        full_text = f"{desc} {path} {header}"
        detected_family, is_hw = self.classify_os_family(full_text)

        if is_hw and entry_type == "firmware_app":
            entry_type = "hardware"

        if entry_type == "hardware":
            os_family = "hardware"
        elif entry_type in ("bootmgr", "firmware_mgr"):
            os_family = "bootmgr"
        else:
            os_family = detected_family

        # Check flags: current, default, next boot
        is_current = (ident.lower() == "{current}")
        is_default = False
        is_next_boot = False

        if self.firmware_bootsequence:
            seq = self.firmware_bootsequence
            if isinstance(seq, list) and ident.lower() in [s.lower() for s in seq]:
                is_next_boot = True
            elif isinstance(seq, str) and ident.lower() == seq.lower():
                is_next_boot = True

        if self.bootmgr_bootsequence:
            seq = self.bootmgr_bootsequence
            if isinstance(seq, list) and ident.lower() in [s.lower() for s in seq]:
                is_next_boot = True
            elif isinstance(seq, str) and ident.lower() == seq.lower():
                is_next_boot = True

        if self.firmware_default and ident.lower() == str(self.firmware_default).lower():
            is_default = True
        if self.bootmgr_default and ident.lower() == str(self.bootmgr_default).lower():
            is_default = True

        return OSEntry(
            identifier=ident,
            name=desc,
            entry_type=entry_type,
            path=path,
            device=device,
            os_family=os_family,
            is_current=is_current,
            is_default=is_default,
            is_next_boot=is_next_boot,
            raw_data=entry_dict
        )

    def parse_efibootmgr_output(self, text: str) -> List[OSEntry]:
        """
        Parses Linux `efibootmgr -v` output into standardized OSEntry items.
        """
        boot_current = None
        boot_next = None
        boot_order: List[str] = []
        entries: List[OSEntry] = []

        for raw_line in text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            if line.startswith("BootCurrent:"):
                boot_current = line.split(":", 1)[1].strip().upper()
            elif line.startswith("BootNext:"):
                boot_next = line.split(":", 1)[1].strip().upper()
            elif line.startswith("BootOrder:"):
                order_part = line.split(":", 1)[1].strip()
                boot_order = [x.strip().upper() for x in order_part.split(",") if x.strip()]
            else:
                m = re.match(r"^Boot([0-9A-Fa-f]{4})(\*?)\s+(.+)$", line)
                if not m:
                    continue
                boot_num = m.group(1).upper()
                rest = m.group(3).strip()

                # Split description and device path (tab or multiple spaces before PCI/HD/VenHw/FvFile)
                parts = re.split(r"\t+|\s{2,}(?=(?:HD|PciRoot|VenHw|USB|CDROM|File|Fv|Acpi)\()", rest, maxsplit=1)
                desc = parts[0].strip()
                dev_spec = parts[1].strip() if len(parts) > 1 else ""

                # Extract EFI file path if present
                path_match = re.search(r"/File\(([^)]+)\)", dev_spec, re.IGNORECASE)
                efi_path = path_match.group(1).replace("\\", "/") if path_match else ""
                device_str = dev_spec.split("/File(")[0].strip() if dev_spec else ""

                os_family, is_hw = self.classify_os_family(f"{desc} {efi_path} {dev_spec}")
                entry_type = "hardware" if is_hw else "firmware_app"

                entries.append(OSEntry(
                    identifier=f"Boot{boot_num}",
                    name=desc or f"UEFI Entry {boot_num}",
                    entry_type=entry_type,
                    path=efi_path,
                    device=device_str,
                    os_family=os_family,
                    is_current=(boot_current == boot_num),
                    is_default=(bool(boot_order) and boot_order[0] == boot_num),
                    is_next_boot=(boot_next == boot_num),
                    raw_data={"boot_num": boot_num, "raw_line": line}
                ))

        return entries

    def parse_bootctl_json(self, json_text: str) -> List[OSEntry]:
        """Parses `bootctl list --json=short` entries on systemd-boot Linux setups."""
        entries: List[OSEntry] = []
        try:
            items = json.loads(json_text)
            if not isinstance(items, list):
                return entries
            for item in items:
                entry_id = item.get("id", "")
                title = item.get("showTitle") or item.get("title") or entry_id
                loader = item.get("efi") or item.get("linux") or ""
                os_family, is_hw = self.classify_os_family(f"{title} {loader} {entry_id}")
                entries.append(OSEntry(
                    identifier=f"bootctl:{entry_id}",
                    name=title,
                    entry_type="hardware" if is_hw else "osloader",
                    path=loader,
                    device=item.get("root") or "",
                    os_family=os_family,
                    is_current=bool(item.get("isReported")),
                    is_default=bool(item.get("isDefault")),
                    is_next_boot=bool(item.get("isSelected")),
                    raw_data=item
                ))
        except Exception:
            pass
        return entries

    def get_raw_firmware_dump(self) -> str:
        """Returns raw firmware boot table output for diagnostics."""
        if IS_LINUX:
            rc, out, err = run_system_command(["efibootmgr", "-v"])
            if rc == 0 and out.strip():
                return out
            rc2, out2, err2 = run_system_command(["bootctl", "list"])
            if rc2 == 0 and out2.strip():
                return out2
            return (err or err2 or "Unable to read efibootmgr / bootctl output.").strip()
        return (
            self.run_bcdedit(["/enum", "firmware"]) + "\n" +
            self.run_bcdedit(["/enum", "osloader"])
        ).strip()

    def _sort_entries(self, entries: List[OSEntry]) -> List[OSEntry]:
        """Sorts detected entries: Current OS -> Other OSes -> Hardware devices."""
        def sort_key(item: OSEntry):
            if item.is_current:
                return (0, item.name)
            if item.entry_type in ("firmware_app", "osloader") and item.os_family != "hardware":
                return (1, item.name)
            return (2, item.name)

        entries.sort(key=sort_key)
        return entries

    def _detect_linux(self, simulate_if_unprivileged: bool = False) -> List[OSEntry]:
        """Discovers UEFI / systemd-boot entries on Linux."""
        entries: List[OSEntry] = []
        rc, out, err = run_system_command(["efibootmgr", "-v"])
        if rc == 0 and out.strip():
            entries = self.parse_efibootmgr_output(out)
        else:
            self.last_error = err.strip() or "efibootmgr unavailable"

        # Supplement or fallback to systemd-boot if efibootmgr returned nothing
        if not entries:
            rc_bc, out_bc, _ = run_system_command(["bootctl", "list", "--json=short"])
            if rc_bc == 0 and out_bc.strip():
                entries = self.parse_bootctl_json(out_bc)

        if not entries:
            if simulate_if_unprivileged:
                return self.get_demo_entries()
            return []

        return self._sort_entries(entries)

    def detect_all(self, simulate_if_unprivileged: bool = False) -> List[OSEntry]:
        """
        Discovers all boot entries for the active OS platform (Windows BCD or Linux UEFI).
        Returns a sorted, categorized list of OSEntries.
        """
        self.last_error = None

        if IS_LINUX:
            return self._detect_linux(simulate_if_unprivileged=simulate_if_unprivileged)

        firmware_text = self.run_bcdedit(["/enum", "firmware"])
        osloader_text = self.run_bcdedit(["/enum", "osloader"])

        raw_blocks = []
        if firmware_text:
            raw_blocks.extend(self.parse_raw_bcd_blocks(firmware_text))
        if osloader_text:
            raw_blocks.extend(self.parse_raw_bcd_blocks(osloader_text))

        # Check if we were denied access or have zero entries
        if not raw_blocks:
            if simulate_if_unprivileged:
                return self.get_demo_entries()
            return []

        # Find manager entries to extract global bootsequence and default
        self.firmware_bootsequence = None
        self.bootmgr_bootsequence = None
        self.firmware_default = None
        self.bootmgr_default = None

        for b in raw_blocks:
            ident = b.get("identifier", "").lower()
            if ident == "{fwbootmgr}":
                self.firmware_bootsequence = b.get("bootsequence")
                self.firmware_default = b.get("default")
            elif ident == "{bootmgr}":
                self.bootmgr_bootsequence = b.get("bootsequence")
                self.bootmgr_default = b.get("default")

        # Deduplicate blocks by identifier
        seen_ids = set()
        unique_blocks = []
        for b in raw_blocks:
            ident = b.get("identifier", "").lower()
            if ident and ident not in seen_ids:
                seen_ids.add(ident)
                unique_blocks.append(b)

        # Classify entries
        entries = []
        for b in unique_blocks:
            entry = self.classify_entry(b)
            # Skip the root manager containers themselves from the OS selection list
            if entry.entry_type in ("firmware_mgr", "bootmgr"):
                continue
            entries.append(entry)

        # If current Windows was not marked, find {current} or primary Windows loader
        has_current = any(e.is_current for e in entries)
        if not has_current:
            for e in entries:
                if e.entry_type == "osloader" and e.os_family == "windows":
                    e.is_current = True
                    break

        return self._sort_entries(entries)

    @staticmethod
    def get_demo_entries() -> List[OSEntry]:
        """Provides realistic mock entries when previewing in unprivileged test mode."""
        return [
            OSEntry(
                identifier="{current}",
                name="Windows 11 Pro",
                entry_type="osloader",
                path=r"\Windows\system32\winload.efi",
                device="partition=C:",
                os_family="windows",
                is_current=True,
                is_default=True,
                is_next_boot=False
            ),
            OSEntry(
                identifier="{7a56c42a-a92c-11ee-8261-806e6f6e6963}",
                name="Ubuntu 24.04 LTS",
                entry_type="firmware_app",
                path=r"\EFI\UBUNTU\SHIMX64.EFI",
                device=r"partition=\Device\HarddiskVolume1",
                os_family="ubuntu",
                is_current=False,
                is_default=False,
                is_next_boot=False
            ),
            OSEntry(
                identifier="{7a56c42b-a92c-11ee-8261-806e6f6e6963}",
                name="Fedora Workstation 40",
                entry_type="firmware_app",
                path=r"\EFI\FEDORA\SHIMX64.EFI",
                device=r"partition=\Device\HarddiskVolume1",
                os_family="fedora",
                is_current=False,
                is_default=False,
                is_next_boot=False
            ),
            OSEntry(
                identifier="{7a56c42c-a92c-11ee-8261-806e6f6e6963}",
                name="Arch Linux (GRUB)",
                entry_type="firmware_app",
                path=r"\EFI\ARCH\GRUBX64.EFI",
                device=r"partition=\Device\HarddiskVolume1",
                os_family="arch",
                is_current=False,
                is_default=False,
                is_next_boot=False
            ),
            OSEntry(
                identifier="{7a56c42d-a92c-11ee-8261-806e6f6e6963}",
                name="UEFI: IP4 Realtek PCIe GBE Family Controller",
                entry_type="hardware",
                path="",
                device="",
                os_family="hardware",
                is_current=False,
                is_default=False,
                is_next_boot=False
            ),
        ]
