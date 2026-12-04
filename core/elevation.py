"""
Elevation helper module for NextBoot.
Checks for Administrator (Windows) or Root (Linux) privileges and dispatches
native elevation prompts (UAC on Windows, Polkit pkexec on Linux).
"""

import sys
import os
import ctypes
import shutil
import subprocess
from core.platform_info import IS_WINDOWS, IS_LINUX


def is_admin() -> bool:
    """Checks if the current process has administrative / root privileges."""
    if IS_WINDOWS:
        try:
            return ctypes.windll.shell32.IsUserAnAdmin() != 0
        except Exception:
            return False
    if hasattr(os, "geteuid"):
        return os.geteuid() == 0
    return False


def elevate_process(args=None) -> bool:
    """
    Relaunches the current application with elevated privileges.
    - Windows: UAC 'runas' via ShellExecuteW
    - Linux: Polkit 'pkexec' (graphical prompt preserving display environment)
    Returns True if elevation was dispatched cleanly, False if cancelled or unavailable.
    """
    if is_admin():
        return True

    extra_args = list(args) if args is not None else sys.argv[1:]

    if IS_WINDOWS:
        try:
            if getattr(sys, "frozen", False):
                executable = sys.executable
                parameters = " ".join(f'"{a}"' for a in extra_args)
            else:
                executable = sys.executable
                script = os.path.abspath(sys.argv[0])
                param_list = [f'"{script}"'] + [f'"{a}"' for a in extra_args]
                parameters = " ".join(param_list)

            hinstance = ctypes.windll.shell32.ShellExecuteW(
                None,
                "runas",
                executable,
                parameters,
                None,
                1,
            )
            return hinstance > 32
        except Exception:
            return False

    if IS_LINUX:
        pkexec = shutil.which("pkexec")
        if not pkexec:
            return False
        try:
            cmd = [pkexec, "env"]
            for var in ("DISPLAY", "WAYLAND_DISPLAY", "XAUTHORITY", "XDG_RUNTIME_DIR", "DBUS_SESSION_BUS_ADDRESS"):
                val = os.environ.get(var)
                if val:
                    cmd.append(f"{var}={val}")

            if getattr(sys, "frozen", False):
                cmd.append(sys.executable)
            else:
                cmd.extend([sys.executable, os.path.abspath(sys.argv[0])])
            cmd.extend(extra_args)

            subprocess.Popen(cmd)
            return True
        except Exception:
            return False

    return False
