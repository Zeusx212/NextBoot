"""
High-DPI SVG vector icon renderer for NextBoot 2.0 (PySide6).
Generates crisp brand badges and action glyphs across Windows and Linux displays.
"""

from PySide6.QtCore import Qt, QByteArray
from PySide6.QtGui import QPixmap, QPainter, QIcon
from PySide6.QtSvg import QSvgRenderer


BRAND_COLORS = {
    "windows": "#0284c7",
    "ubuntu": "#ea580c",
    "fedora": "#2563eb",
    "arch": "#0ea5e9",
    "debian": "#be123c",
    "mint": "#16a34a",
    "pop_os": "#0d9488",
    "manjaro": "#15803d",
    "opensuse": "#65a30d",
    "kali": "#1d4ed8",
    "steamos": "#4338ca",
    "macos": "#334155",
    "grub": "#4f46e5",
    "hardware": "#7c3aed",
    "generic": "#475569",
    "other": "#475569",
}

_GLYPHS = {
    "windows": (
        '<rect x="13" y="13" width="9" height="9" rx="1.5" fill="white"/>'
        '<rect x="24" y="13" width="9" height="9" rx="1.5" fill="white"/>'
        '<rect x="13" y="24" width="9" height="9" rx="1.5" fill="white"/>'
        '<rect x="24" y="24" width="9" height="9" rx="1.5" fill="white"/>'
    ),
    "ubuntu": (
        '<circle cx="23" cy="23" r="8" fill="none" stroke="white" stroke-width="2.6"/>'
        '<circle cx="23" cy="23" r="2.3" fill="white"/>'
        '<circle cx="31" cy="23" r="2.6" fill="white"/>'
        '<circle cx="19" cy="16" r="2.6" fill="white"/>'
        '<circle cx="19" cy="30" r="2.6" fill="white"/>'
    ),
    "arch": (
        '<path d="M23 11 L33 34 L26 30.5 L23 34 L20 30.5 L13 34 Z" fill="white"/>'
    ),
    "fedora": (
        '<circle cx="19.5" cy="24" r="5" fill="none" stroke="white" stroke-width="2.6"/>'
        '<circle cx="26.5" cy="21" r="5" fill="none" stroke="white" stroke-width="2.6"/>'
        '<path d="M22.5 14 V31" stroke="white" stroke-width="2.6" stroke-linecap="round"/>'
    ),
    "debian": (
        '<path d="M26 32 C18 33 13 27 14 20 C15 14 21 12 26 14 C31 16 32 22 28 25 C25 27 21 26 21 22 C21 19 24 18 25 20" '
        'fill="none" stroke="white" stroke-width="2.6" stroke-linecap="round"/>'
    ),
    "mint": (
        '<circle cx="23" cy="23" r="10" fill="none" stroke="white" stroke-width="2.4"/>'
        '<path d="M18 28 V18 M18 23 H22 V28 M26 18 V28" fill="none" stroke="white" stroke-width="2.4" stroke-linecap="round"/>'
    ),
    "macos": (
        '<circle cx="23" cy="23" r="9.5" fill="none" stroke="white" stroke-width="2.5"/>'
        '<path d="M23 15 L23 31 M16 23 L30 23" stroke="white" stroke-width="2" stroke-linecap="round"/>'
    ),
    "hardware": (
        '<rect x="14" y="16" width="18" height="14" rx="2.5" fill="none" stroke="white" stroke-width="2.4"/>'
        '<path d="M18 16 V12 M23 16 V12 M28 16 V12 M18 34 V30 M23 34 V30 M28 34 V30" stroke="white" stroke-width="2.2" stroke-linecap="round"/>'
    ),
    "grub": (
        '<path d="M16 17 L22 23 L16 29 M24 29 H31" fill="none" stroke="white" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"/>'
    ),
}

_APP_LOGO_SVG = """
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48">
  <defs>
    <linearGradient id="g" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="#38bdf8"/>
      <stop offset="100%" stop-color="#2563eb"/>
    </linearGradient>
  </defs>
  <rect x="2" y="2" width="44" height="44" rx="12" fill="url(#g)"/>
  <path d="M26 10 L15 26 H24 L21 38 L33 21 H24 Z" fill="white"/>
</svg>
"""


class IconRenderer:
    """Renders vector SVG icons into crisp QPixmap / QIcon assets."""

    @staticmethod
    def get_brand_color(os_family: str) -> str:
        return BRAND_COLORS.get(os_family, BRAND_COLORS["generic"])

    @staticmethod
    def _svg_to_pixmap(svg_str: str, size: int, dpr: float = 2.0) -> QPixmap:
        px_size = int(size * dpr)
        pixmap = QPixmap(px_size, px_size)
        pixmap.fill(Qt.GlobalColor.transparent)

        renderer = QSvgRenderer(QByteArray(svg_str.encode("utf-8")))
        painter = QPainter(pixmap)
        renderer.render(painter)
        painter.end()
        pixmap.setDevicePixelRatio(dpr)
        return pixmap

    @classmethod
    def get_os_pixmap(cls, os_family: str, size: int = 44) -> QPixmap:
        bg = cls.get_brand_color(os_family)
        glyph = _GLYPHS.get(os_family)
        if not glyph:
            if os_family in ("pop_os", "manjaro", "opensuse", "kali", "steamos", "redhat"):
                glyph = _GLYPHS["grub"]
            else:
                glyph = (
                    '<circle cx="23" cy="23" r="9" fill="none" stroke="white" stroke-width="2.5"/>'
                    '<circle cx="23" cy="23" r="3" fill="white"/>'
                )

        svg = (
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 46 46">'
            f'<rect x="1" y="1" width="44" height="44" rx="11" fill="{bg}"/>'
            '<rect x="1" y="1" width="44" height="44" rx="11" fill="none" stroke="rgba(255,255,255,0.16)" stroke-width="1"/>'
            f'{glyph}'
            '</svg>'
        )
        return cls._svg_to_pixmap(svg, size)

    @classmethod
    def get_app_icon(cls, size: int = 40) -> QIcon:
        return QIcon(cls._svg_to_pixmap(_APP_LOGO_SVG, size))

    @classmethod
    def get_app_pixmap(cls, size: int = 32) -> QPixmap:
        return cls._svg_to_pixmap(_APP_LOGO_SVG, size)
