"""
EFI System Partition (ESP) Scanner for NextBoot.
Inspects the EFI partition on Windows (mountvol) or Linux (/boot/efi, /efi, /proc/mounts)
to discover installed .efi bootloaders on disk.
"""

import os
from typing import List, Dict, Any, Optional
from core.platform_info import IS_WINDOWS, IS_LINUX, run_system_command


class ESPBootloader:
    """Represents a bootloader found directly on the EFI System Partition."""

    def __init__(self, distro_folder: str, file_path: str, efi_name: str, suggested_name: str, os_family: str):
        self.distro_folder = distro_folder
        self.file_path = file_path
        self.efi_name = efi_name
        self.suggested_name = suggested_name
        self.os_family = os_family

    def to_dict(self) -> Dict[str, Any]:
        return {
            "distro_folder": self.distro_folder,
            "file_path": self.file_path,
            "efi_name": self.efi_name,
            "suggested_name": self.suggested_name,
            "os_family": self.os_family,
        }


class ESPScanner:
    """Inspects the EFI System Partition for installed .efi binaries on Windows & Linux."""

    KNOWN_DISTRO_MAP = {
        "ubuntu": ("Ubuntu Linux", "ubuntu"),
        "fedora": ("Fedora Linux", "fedora"),
        "debian": ("Debian Linux", "debian"),
        "arch": ("Arch Linux", "arch"),
        "mint": ("Linux Mint", "mint"),
        "pop": ("Pop!_OS", "pop_os"),
        "manjaro": ("Manjaro Linux", "manjaro"),
        "opensuse": ("openSUSE", "opensuse"),
        "kali": ("Kali Linux", "kali"),
        "zorin": ("Zorin OS", "zorin"),
        "steamos": ("SteamOS", "steamos"),
        "refind": ("rEFInd Boot Manager", "grub"),
        "systemd": ("systemd-boot", "grub"),
        "microsoft": ("Windows Boot Manager", "windows"),
        "boot": ("Default UEFI Fallback", "generic"),
        "oc": ("OpenCore (macOS)", "macos"),
        "clover": ("Clover Bootloader", "macos"),
    }

    def __init__(self, mount_letter: str = "S:"):
        self.mount_letter = mount_letter
        if not self.mount_letter.endswith(":"):
            self.mount_letter += ":"
        self.last_esp_root: str = ""

    def _get_free_drive_letter(self) -> str:
        """Finds an unused Windows drive letter for temporary ESP mounting."""
        used = set()
        for drive in "DEFGHIJKLMNOPQRSTUVWXYZ":
            if os.path.exists(f"{drive}:\\"):
                used.add(drive)
        for drive in "SZYXWVUT":
            if drive not in used:
                return f"{drive}:"
        return "S:"

    def mount_esp(self) -> bool:
        """Mounts EFI partition on Windows."""
        if not IS_WINDOWS:
            return False
        rc, _, _ = run_system_command(["mountvol", self.mount_letter, "/S"])
        return rc == 0

    def unmount_esp(self) -> bool:
        """Unmounts EFI partition on Windows."""
        if not IS_WINDOWS:
            return False
        rc, _, _ = run_system_command(["mountvol", self.mount_letter, "/D"])
        return rc == 0

    @staticmethod
    def find_linux_esp_mount() -> Optional[str]:
        """Detects mounted EFI System Partition path on Linux without external tools."""
        # 1. Inspect /proc/mounts for mounted vfat partitions containing an EFI directory
        vfat_mounts: List[str] = []
        try:
            with open("/proc/mounts", "r", encoding="utf-8", errors="ignore") as f:
                for line in f:
                    parts = line.split()
                    if len(parts) >= 3 and parts[2].lower() in ("vfat", "msdos"):
                        mp = parts[1].replace("\\040", " ")
                        vfat_mounts.append(mp)
        except Exception:
            pass

        for preferred in ("/boot/efi", "/efi", "/boot"):
            if preferred in vfat_mounts and os.path.isdir(os.path.join(preferred, "EFI")):
                return preferred

        for mp in vfat_mounts:
            if os.path.isdir(os.path.join(mp, "EFI")):
                return mp

        # 2. Direct standard path check
        for candidate in ("/boot/efi", "/efi", "/boot"):
            if os.path.isdir(os.path.join(candidate, "EFI")):
                return candidate

        return None

    def _scan_efi_dir(self, efi_root: str, sep: str = "\\") -> List[ESPBootloader]:
        """Scans an EFI directory for .efi binaries."""
        found_loaders: List[ESPBootloader] = []
        if not os.path.isdir(efi_root):
            return found_loaders

        for folder in sorted(os.listdir(efi_root)):
            folder_path = os.path.join(efi_root, folder)
            if not os.path.isdir(folder_path):
                continue

            folder_lower = folder.lower()
            suggested_title, os_family = self.KNOWN_DISTRO_MAP.get(
                folder_lower,
                (f"{folder.capitalize()} (EFI)", "other"),
            )

            try:
                for fname in sorted(os.listdir(folder_path)):
                    if fname.lower().endswith(".efi"):
                        rel_path = f"{sep}EFI{sep}{folder}{sep}{fname}"
                        found_loaders.append(
                            ESPBootloader(
                                distro_folder=folder,
                                file_path=rel_path,
                                efi_name=fname,
                                suggested_name=f"{suggested_title} [{fname}]",
                                os_family=os_family,
                            )
                        )
            except Exception:
                pass
        return found_loaders

    def scan_esp(self) -> List[ESPBootloader]:
        """
        Inspects the EFI System Partition for installed .efi bootloaders.
        Works on Windows (temporary mountvol) and Linux (/boot/efi or /efi).
        """
        if IS_LINUX:
            esp_mount = self.find_linux_esp_mount()
            if not esp_mount:
                self.last_esp_root = ""
                return []
            efi_root = os.path.join(esp_mount, "EFI")
            self.last_esp_root = efi_root
            return self._scan_efi_dir(efi_root, sep="/")

        if IS_WINDOWS:
            self.mount_letter = self._get_free_drive_letter()
            if not self.mount_esp():
                return []
            try:
                efi_root = os.path.join(self.mount_letter + "\\", "EFI")
                self.last_esp_root = efi_root
                return self._scan_efi_dir(efi_root, sep="\\")
            finally:
                self.unmount_esp()

        return []
