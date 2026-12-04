"""
Theme and Qt StyleSheet (QSS) definitions for NextBoot 2.0 (Concept A: Obsidian Command Center).
Cross-platform styling optimized for Windows 11 and Linux desktop environments.
"""

from core.platform_info import IS_WINDOWS


class Theme:
    # Obsidian Command Center Palette
    BG_CANVAS = "#0d1017"
    BG_SIDEBAR = "#11151f"
    BG_CARD = "#151a25"
    BG_CARD_ALT = "#181e2c"
    BG_CARD_HOVER = "#1b2231"
    BG_INPUT = "#0e121b"
    BG_HEADER = "#11151f"

    BORDER_SUBTLE = "#1e2433"
    BORDER_DEFAULT = "#232b3e"
    BORDER_HOVER = "#334155"
    BORDER_ACTIVE = "#38bdf8"
    BORDER_SUCCESS = "#10b981"
    BORDER_WARNING = "#f59e0b"

    TEXT_PRIMARY = "#f8fafc"
    TEXT_SECONDARY = "#94a3b8"
    TEXT_MUTED = "#64748b"

    ACCENT_SKY = "#0284c7"
    ACCENT_SKY_HOVER = "#0ea5e9"
    ACCENT_SKY_LIGHT = "#38bdf8"

    ACCENT_EMERALD = "#059669"
    ACCENT_EMERALD_HOVER = "#10b981"
    ACCENT_EMERALD_LIGHT = "#34d399"

    ACCENT_AMBER = "#d97706"
    ACCENT_AMBER_LIGHT = "#fbbf24"

    ACCENT_ROSE = "#dc2626"
    ACCENT_ROSE_HOVER = "#ef4444"

    FONT_UI = "Segoe UI" if IS_WINDOWS else "Inter, Ubuntu, Noto Sans, Cantarell, sans-serif"
    FONT_MONO = "Consolas" if IS_WINDOWS else "JetBrains Mono, Ubuntu Mono, monospace"

    @classmethod
    def stylesheet(cls) -> str:
        return f"""
        QMainWindow, QDialog {{
            background-color: {cls.BG_CANVAS};
            color: {cls.TEXT_PRIMARY};
            font-family: {cls.FONT_UI};
            font-size: 13px;
        }}
        QWidget {{
            color: {cls.TEXT_PRIMARY};
            font-family: {cls.FONT_UI};
        }}
        QFrame#Sidebar {{
            background-color: {cls.BG_SIDEBAR};
            border-right: 1px solid {cls.BORDER_SUBTLE};
        }}
        QFrame#TopWarnBanner {{
            background-color: #3f1d07;
            border-bottom: 1px solid #92400e;
        }}
        QFrame#BottomStatusBar {{
            background-color: {cls.BG_SIDEBAR};
            border-top: 1px solid {cls.BORDER_SUBTLE};
        }}
        QFrame#Card, QFrame#HardwareCard {{
            background-color: {cls.BG_CARD};
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 12px;
        }}
        QFrame#CardInner {{
            background-color: {cls.BG_INPUT};
            border: 1px solid {cls.BORDER_SUBTLE};
            border-radius: 9px;
        }}
        QFrame#NextBootBanner {{
            background-color: rgba(245, 158, 11, 0.12);
            border: 1px solid rgba(245, 158, 11, 0.45);
            border-radius: 10px;
        }}
        QFrame#DropZone {{
            background-color: #131823;
            border: 2px dashed #2b354b;
            border-radius: 12px;
        }}
        QFrame#DropZone[dragOver="true"] {{
            border-color: {cls.BORDER_ACTIVE};
            background-color: #162033;
        }}
        QPushButton {{
            background-color: #1d2332;
            color: {cls.TEXT_PRIMARY};
            border: 1px solid #2a3349;
            border-radius: 8px;
            padding: 7px 14px;
            font-weight: 600;
            font-size: 12px;
        }}
        QPushButton:hover {{
            background-color: #262e42;
            border-color: #3b4763;
        }}
        QPushButton:pressed {{
            background-color: #181d2b;
        }}
        QPushButton:disabled {{
            background-color: #141822;
            color: {cls.TEXT_MUTED};
            border-color: {cls.BORDER_SUBTLE};
        }}
        QPushButton[variant="primary"] {{
            background-color: {cls.ACCENT_SKY};
            border-color: #0369a1;
            color: #ffffff;
        }}
        QPushButton[variant="primary"]:hover {{
            background-color: {cls.ACCENT_SKY_HOVER};
        }}
        QPushButton[variant="success"] {{
            background-color: {cls.ACCENT_EMERALD};
            border-color: #047857;
            color: #ffffff;
        }}
        QPushButton[variant="success"]:hover {{
            background-color: {cls.ACCENT_EMERALD_HOVER};
        }}
        QPushButton[variant="danger"] {{
            background-color: {cls.ACCENT_ROSE};
            border-color: #b91c1c;
            color: #ffffff;
        }}
        QPushButton[variant="danger"]:hover {{
            background-color: {cls.ACCENT_ROSE_HOVER};
        }}
        QPushButton[variant="nav"] {{
            background-color: transparent;
            border: 1px solid transparent;
            border-radius: 10px;
            padding: 9px 12px;
            text-align: left;
            color: {cls.TEXT_SECONDARY};
            font-weight: 500;
            font-size: 13px;
        }}
        QPushButton[variant="nav"]:hover {{
            background-color: #171d2b;
            color: {cls.TEXT_PRIMARY};
        }}
        QPushButton[variant="nav"][active="true"] {{
            background-color: rgba(56, 189, 248, 0.14);
            border: 1px solid rgba(56, 189, 248, 0.35);
            color: {cls.ACCENT_SKY_LIGHT};
            font-weight: 600;
        }}
        QScrollArea {{
            border: none;
            background-color: transparent;
        }}
        QScrollArea > QWidget > QWidget {{
            background-color: transparent;
        }}
        QScrollBar:vertical {{
            background: transparent;
            width: 8px;
            margin: 2px 0;
        }}
        QScrollBar::handle:vertical {{
            background: #2b344a;
            border-radius: 4px;
            min-height: 28px;
        }}
        QScrollBar::handle:vertical:hover {{
            background: #3d4966;
        }}
        QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
            height: 0px;
        }}
        QComboBox, QSpinBox, QLineEdit {{
            background-color: {cls.BG_INPUT};
            color: {cls.TEXT_PRIMARY};
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 8px;
            padding: 6px 10px;
            font-size: 12px;
        }}
        QComboBox:hover, QSpinBox:hover, QLineEdit:hover {{
            border-color: {cls.BORDER_HOVER};
        }}
        QComboBox QAbstractItemView {{
            background-color: {cls.BG_SIDEBAR};
            color: {cls.TEXT_PRIMARY};
            selection-background-color: {cls.ACCENT_SKY};
            border: 1px solid {cls.BORDER_DEFAULT};
        }}
        QListWidget {{
            background-color: {cls.BG_INPUT};
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 10px;
            padding: 4px;
            outline: none;
        }}
        QListWidget::item {{
            padding: 9px 10px;
            border-radius: 7px;
            margin: 2px 0;
        }}
        QListWidget::item:selected {{
            background-color: rgba(56, 189, 248, 0.18);
            border: 1px solid rgba(56, 189, 248, 0.4);
            color: {cls.TEXT_PRIMARY};
        }}
        QPlainTextEdit {{
            background-color: #090c12;
            color: #cbd5e1;
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 10px;
            font-family: {cls.FONT_MONO};
            font-size: 12px;
            padding: 8px;
        }}
        QCheckBox {{
            spacing: 8px;
            color: {cls.TEXT_SECONDARY};
            font-size: 12px;
        }}
        QCheckBox::indicator {{
            width: 16px;
            height: 16px;
            border-radius: 4px;
            border: 1px solid {cls.BORDER_HOVER};
            background-color: {cls.BG_INPUT};
        }}
        QCheckBox::indicator:checked {{
            background-color: {cls.ACCENT_SKY};
            border-color: {cls.ACCENT_SKY_LIGHT};
        }}
        QTableWidget {{
            background-color: {cls.BG_INPUT};
            gridline-color: {cls.BORDER_SUBTLE};
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 10px;
            font-size: 12px;
        }}
        QHeaderView::section {{
            background-color: {cls.BG_CARD};
            color: {cls.TEXT_SECONDARY};
            border: none;
            border-bottom: 1px solid {cls.BORDER_DEFAULT};
            padding: 6px 10px;
            font-weight: 600;
            font-size: 12px;
        }}
        QProgressBar {{
            background-color: {cls.BG_INPUT};
            border: 1px solid {cls.BORDER_DEFAULT};
            border-radius: 6px;
            text-align: center;
            height: 10px;
        }}
        QProgressBar::chunk {{
            background-color: {cls.ACCENT_SKY};
            border-radius: 5px;
        }}
        QToolTip {{
            background-color: #161c2a;
            color: #f8fafc;
            border: 1px solid {cls.BORDER_ACTIVE};
            border-radius: 8px;
            padding: 8px 10px;
            font-size: 12px;
        }}
        """
