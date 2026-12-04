"""
Cross-platform utilities for NextBoot (Windows & Linux).
Provides unified subprocess execution, OS detection, and raw sysfs/DMI helpers
without relying on external third-party software.
"""

import os
import sys
import subprocess
from typing import List, Tuple, Optional

IS_WINDOWS = (sys.platform == "win32")
IS_LINUX = sys.platform.startswith("linux")


def get_host_os_name() -> str:
    """Returns a concise label for the active host operating system."""
    if IS_WINDOWS:
        return "Windows"
    if IS_LINUX:
        try:
            if os.path.isfile("/etc/os-release"):
                with open("/etc/os-release", "r", encoding="utf-8", errors="ignore") as f:
                    for line in f:
                        if line.startswith("PRETTY_NAME="):
                            return line.split("=", 1)[1].strip().strip('"')
        except Exception:
            pass
        return "Linux"
    return sys.platform


def read_sysfs_file(path: str, default: str = "") -> str:
    """Safely reads a single-line sysfs/procfs file on Linux."""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except Exception:
        return default


def run_system_command(cmd: List[str], timeout: int = 15) -> Tuple[int, str, str]:
    """
    Executes a system command cleanly without popping console windows on Windows.
    Returns (returncode, stdout, stderr).
    """
    flags = subprocess.CREATE_NO_WINDOW if IS_WINDOWS else 0
    try:
        proc = subprocess.run(
            cmd,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            creationflags=flags,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""
    except FileNotFoundError:
        return 127, "", f"Command not found: {cmd[0]}"
    except subprocess.TimeoutExpired:
        return 124, "", f"Command timed out after {timeout}s: {' '.join(cmd)}"
    except Exception as e:
        return 1, "", str(e)


def detect_linux_dmi_info() -> dict:
    """Reads motherboard and BIOS metadata directly from Linux DMI sysfs."""
    base = "/sys/class/dmi/id"
    info = {
        "manufacturer": read_sysfs_file(os.path.join(base, "board_vendor"), "Unknown"),
        "product": read_sysfs_file(os.path.join(base, "board_name"), "Unknown Motherboard"),
        "bios_version": read_sysfs_file(os.path.join(base, "bios_version"), "Unknown"),
        "bios_date": read_sysfs_file(os.path.join(base, "bios_date"), "Unknown"),
    }
    if not info["manufacturer"] or info["manufacturer"] == "Unknown":
        info["manufacturer"] = read_sysfs_file(os.path.join(base, "sys_vendor"), "Unknown")
    if not info["product"] or info["product"] == "Unknown Motherboard":
        info["product"] = read_sysfs_file(os.path.join(base, "product_name"), "Unknown Motherboard")
    return info


def detect_linux_secure_boot() -> Optional[bool]:
    """
    Reads UEFI Secure Boot state directly from kernel efivars without external tools.
    Falls back to mokutil if efivars entry cannot be read.
    """
    efivars_dir = "/sys/firmware/efi/efivars"
    if os.path.isdir(efivars_dir):
        try:
            for fname in os.listdir(efivars_dir):
                if fname.startswith("SecureBoot-"):
                    with open(os.path.join(efivars_dir, fname), "rb") as f:
                        data = f.read()
                    # EFI variable payload: 4-byte attributes + 1-byte boolean
                    if len(data) >= 5:
                        return data[-1] == 1
        except Exception:
            pass

    rc, out, _ = run_system_command(["mokutil", "--sb-state"])
    if rc == 0:
        low = out.lower()
        if "enabled" in low:
            return True
        if "disabled" in low:
            return False
    return None
