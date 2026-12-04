# NextBoot — Cross-Platform Multi-OS Boot Manager (Windows & Linux) 🚀

**NextBoot** is a modern desktop utility for **Windows 11/10** and **Linux** designed to detect all operating systems installed on your computer (Windows BCD, UEFI NVRAM via `efibootmgr`, and `systemd-boot`) and allow you to **reboot directly into another OS with a single click**.

---

## ✨ Key Features

- **🔍 Automatic Multi-OS Detection (Windows & Linux)**:
  - Queries Windows BCD (`bcdedit /enum firmware`, `bcdedit /enum osloader`) on Windows, and UEFI NVRAM (`efibootmgr -v`) / `systemd-boot` (`bootctl`) on Linux.
  - Auto-identifies **Linux distributions** (Ubuntu, Fedora, Arch Linux, Debian, Linux Mint, Pop!_OS, Manjaro, openSUSE, Kali, SteamOS, etc.).
  - Auto-identifies **Windows installations** (Windows 11, Windows 10, Windows Server).
  - Auto-identifies **Bootloaders & Hackintosh** (GRUB, systemd-boot, rEFInd, OpenCore, Clover).
- **🛡️ Safe & Non-Destructive (One-Time Boot)**:
  - Uses `bcdedit /set {fwbootmgr} bootsequence` on Windows and `efibootmgr -n` / `bootctl set-oneshot` on Linux.
  - **Your permanent boot order is never ruined**: It boots into the selected OS *once*, and future normal boots safely return to your default system.
- **🎨 NextBoot 2.0 UI (PySide6 — Obsidian Command Center)**:
  - Hardware-accelerated Qt 6 interface with left-rail workspace navigation (`Boot Targets`, `Dual-Boot & UEFI`, `BIOS Flash Assistant`, `ESP & Diagnostics`), High-DPI SVG brand icons, animated pill toggles, and drag-and-drop BIOS staging.
  - Self-contained when bundled — requires **no external WebView, browser runtime, or extra software**.
- **⏱️ Flexible Restart Modes**:
  - **Restart Now**: Immediate safe reboot straight into target OS.
  - **10-Second Countdown**: Gives you time to wrap up with an emergency "Abort Restart" button.
  - **Apply (Restart Later)**: Applies the next-boot sequence so the next time you turn on or restart your PC, it boots into that OS.
- **⚙️ Motherboard Firmware & Dual-Boot Settings**:
  - **Live Diagnostics**: Reads your motherboard model, BIOS version, release date, and Secure Boot status.
  - **UEFI Boot Order Editor**: View and reorder your motherboard's permanent NVRAM boot priority order with Move Up / Move Down buttons.
  - **Boot Menu Timeout**: Configure the bootloader countdown timer (0 to 60 seconds).
  - **Windows Fast Startup Toggle**: 1-click toggle to disable hybrid hibernation, preventing NTFS drive lockouts in Linux.
  - **Hardware RTC Clock Sync (UTC)**: 1-click toggle (`RealTimeIsUniversal=1`) to eliminate the clock jumping back/forth between Linux and Windows.
- **⚡ Universal BIOS Update Assistant & Flashback Staging**:
  - **Multi-Brand Motherboard Support**: Detects and tailors flashing workflows for **Gigabyte / AORUS** (Q-Flash / Q-Flash Plus), **ASUS / ROG / TUF** (EZ Flash 3 / USB Flashback), **MSI** (M-Flash / Flash BIOS Button), **ASRock** (Instant Flash), **Dell / Alienware**, **HP / Omen**, and **Lenovo / ThinkPad**.
  - **Deep Binary Inspection & Integrity**: Analyzes firmware files (`.bin`, `.rom`, `.cap`, `.Fxx`), validates standard SPI flash sizes (8MB, 16MB, 32MB, 64MB, or +2048-byte ASUS capsule header), and computes SHA-256 digests.
  - **Motherboard Model Verification**: Scans binary headers for embedded model tokens (e.g. `B550M DS3H`) to prevent flashing the wrong firmware version.
  - **Automated Flashback USB Staging**: Automatically identifies FAT32 USB drives and formats standard recovery filenames (e.g. `GIGABYTE.bin`, `MSI.ROM`, `[MODEL].CAP`) with post-copy SHA-256 verification.
  - **1-Click Flasher Reboot**: Reboots straight into your motherboard's native firmware flashing environment (`shutdown /r /fw`) with zero key-spamming.
- **⚡ Built-In Firmware Utilities**:
  - **Reboot to BIOS / UEFI Setup**: 1-click reboot directly into motherboard firmware setup without spamming F2/Del (`shutdown /r /fw`).
  - **Windows Recovery Menu**: 1-click reboot to advanced troubleshooting options (`shutdown /r /o`).
  - **Clear Queued Boot**: Cancel any scheduled one-time boot sequence with one click.
  - **ESP Deep Scan**: Inspects the EFI System Partition to find installed `.efi` bootloaders on disk.
- **📦 Self-Contained Standalone Builds**:
  - Powered by **PySide6-Essentials (Qt 6)** — compiles into a standalone portable `NextBoot.exe` (Windows) or `NextBoot` ELF binary (Linux) with zero external GUI runtime dependencies.

---

## 🚀 How to Run

### Method 1: One-Click Launcher (Recommended)
Double-click **`NextBoot.bat`** in this folder:
- It automatically requests Windows Administrator (UAC) privileges.
- Launches the GUI directly.

### Method 2: Silent Launcher (No CMD Window)
Double-click **`NextBoot.vbs`**:
- Launches NextBoot without any black terminal window flash.

### Method 3: Desktop Shortcut
Run **`create_desktop_shortcut.bat`**:
- Creates a handy shortcut named **"NextBoot - OS Switcher"** on your Windows Desktop.

### Method 4: Command Line
```powershell
# Run GUI
python main.py

# Run in test / simulation mode (safe preview)
python main.py --simulate
```

---

## 💻 CLI Commands (For Shortcuts & Automation)

You can also use NextBoot from the command line, scripts, or Stream Deck buttons to switch OSes without opening the GUI:

```powershell
# List all detected operating systems and their GUIDs
python main.py --list

# View Motherboard, BIOS, Secure Boot, and Dual-Boot Diagnostics
python main.py --firmware-info

# View Universal BIOS flashing profile and vendor guidelines
python main.py --bios-guide

# Inspect and verify a BIOS firmware image binary file
python main.py --analyze-bios "C:\Downloads\B550MDS3H.bin"

# Stage firmware to a USB drive with automated Flashback naming
python main.py --stage-bios "C:\Downloads\B550MDS3H.bin" --target-drive "E:\"

# Boot directly into Ubuntu on next restart
python main.py --boot "Ubuntu"

# Boot into a specific OS by exact GUID
python main.py --boot-guid "{fa6c9a30-84c1-11ee-8bb4-806e6f6e6963}"

# Queue next boot without restarting immediately
python main.py --boot "Fedora" --no-reboot

# Reboot straight into Motherboard UEFI BIOS Setup
python main.py --bios

# Clear any pending one-time boot sequence
python main.py --clear
```

---

## 🛠️ Project Structure

```
d:\Antigravity\NextBoot\
├── core\
│   ├── platform_info.py            # Windows & Linux sysfs/DMI/command helpers
│   ├── os_detector.py              # BCD (Windows) & efibootmgr/bootctl (Linux) parser
│   ├── boot_manager.py             # One-time boot sequence & restart dispatcher
│   ├── bios_manager.py             # Motherboard diagnostics & dual-boot tweaks
│   ├── universal_bios_updater.py   # Multi-vendor firmware analyzer & Flashback staging
│   ├── esp_scanner.py              # Cross-platform EFI System Partition (ESP) scanner
│   └── elevation.py                # Windows UAC & Linux Polkit (pkexec) elevation
├── ui\
│   ├── theme.py                    # Obsidian Command Center QSS theme & tokens
│   ├── icons.py                    # High-DPI SVG vector brand & app icons
│   ├── widgets.py                  # ToggleSwitch, OSCardWidget, StatusBadge, DropZone
│   ├── modals.py                   # Reboot confirmation & 10s countdown dialog
│   ├── pages.py                    # Boot Targets, UEFI Settings, BIOS Flash, Diagnostics
│   └── app_window.py               # Main Obsidian Command Center sidebar shell
├── tests\
│   ├── test_detector.py            # BCD parser unit tests
│   ├── test_bios_manager.py        # BIOS manager unit tests
│   ├── test_bios_updater.py        # Universal BIOS updater unit tests
│   ├── test_linux_port.py          # Linux backend & PySide6 UI unit tests
│   └── test_comprehensive.py       # Full suite unit tests
├── main.py                         # Application entry point (PySide6 GUI + CLI)
├── requirements.txt                # PySide6-Essentials dependency
├── NextBoot.bat / NextBoot.sh      # Elevated launchers (Windows / Linux)
├── NextBoot.vbs                    # Silent Windows launcher (no console window)
├── create_desktop_shortcut.bat     # Desktop shortcut generator
├── build_exe.bat / build_linux.sh  # Standalone PyInstaller build scripts
└── README.md                       # Documentation
```

---

## 📦 Building Standalone Executables (Windows & Linux)

NextBoot bundles Qt 6 inside a single standalone executable so end-users do **not** need Python or any external runtime installed:

* **Windows**: Double-click `build_exe.bat` to produce `NextBoot.exe` (with embedded Administrator UAC manifest).
* **Linux**: Run `./build_linux.sh` to produce a standalone `NextBoot` binary. Launch with `./NextBoot` or `pkexec ./NextBoot`.

---

## 🔒 Security & Safety Guarantee

NextBoot does **not** patch or overwrite boot sectors, MBR, or partition tables. It utilizes Windows's built-in `bcdedit.exe` subsystem to communicate with your motherboard's UEFI firmware boot manager. When you select an OS, it sets a **temporary one-time boot flag** that the motherboard clears upon boot. If anything fails or you change your mind, your standard Windows boot configuration remains 100% intact.

---

## 👤 Author & Maintainer

* **[Zeusx212](https://github.com/Zeusx212)** — Project Creator & Lead Maintainer

