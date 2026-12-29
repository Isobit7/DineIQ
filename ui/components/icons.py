"""Reusable crisp outline SVG icons matching the DineIQ coral/charcoal design reference."""

from __future__ import annotations

import base64

# 24x24 Lucide-style outline SVG paths
_ICON_PATHS: dict[str, str] = {
    "home": '<path d="M3 10.5L12 3l9 7.5V20a1 1 0 0 1-1 1h-5v-6h-6v6H4a1 1 0 0 1-1-1z"/>',
    "layers": '<path d="M12 2L2 7l10 5 10-5-10-5z"/><path d="M2 12l10 5 10-5"/><path d="M2 17l10 5 10-5"/>',
    "store": '<path d="M3 9l2-5h14l2 5"/><path d="M3 9a2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0 2 2 0 0 0 4 0"/><path d="M5 11v9h14v-9"/><path d="M10 20v-5h4v5"/>',
    "compare": '<path d="M4 20V14"/><path d="M9 20V9"/><path d="M15 20V5"/><path d="M20 20V11"/>',
    "help": '<circle cx="12" cy="12" r="9"/><path d="M9.5 9.2a2.6 2.6 0 1 1 4.1 2.1c-.9.6-1.6 1.1-1.6 2.2"/><circle cx="12" cy="17.2" r="0.6" fill="currentColor"/>',
    "coins": '<ellipse cx="12" cy="6" rx="7" ry="2.8"/><path d="M5 6v4.5c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8V6"/><path d="M5 10.5V15c0 1.5 3.1 2.8 7 2.8s7-1.3 7-2.8v-4.5"/>',
    "bars_up": '<path d="M4 20V15"/><path d="M9.5 20V11"/><path d="M15 20V7"/><path d="M20 20V4"/><path d="M3 20h18"/>',
    "percent": '<line x1="19" y1="5" x2="5" y2="19"/><circle cx="6.5" cy="6.5" r="2.6"/><circle cx="17.5" cy="17.5" r="2.6"/>',
    "warning": '<path d="M10.3 3.9L1.9 18.2A2 2 0 0 0 3.6 21h16.8a2 2 0 0 0 1.7-2.8L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4.5"/><circle cx="12" cy="16.8" r="0.6" fill="currentColor"/>',
    "download": '<path d="M12 3v12"/><path d="M7 10l5 5 5-5"/><path d="M5 20h14"/>',
    "search": '<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>',
    "chevron_right": '<path d="M9 6l6 6-6 6"/>',
    "chevron_down": '<path d="M6 9l6 6 6-6"/>',
    "swap": '<path d="M7 7h11l-3-3"/><path d="M17 17H6l3 3"/>',
    "menu": '<path d="M4 7h16"/><path d="M4 12h16"/><path d="M4 17h16"/>',
}


def svg_icon(name: str, color: str = "currentColor", size: int = 20, stroke_width: float = 1.9) -> str:
    """Return inline SVG markup for a clean outline icon."""
    paths = _ICON_PATHS.get(name, _ICON_PATHS["help"])
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" '
        f'width="{size}" height="{size}" fill="none" stroke="{color}" '
        f'stroke-width="{stroke_width}" stroke-linecap="round" stroke-linejoin="round" '
        f'aria-hidden="true">{paths}</svg>'
    )


def svg_data_uri(name: str, color: str = "#FFFFFF", size: int = 20, stroke_width: float = 1.9) -> str:
    """Return base64 data URI suitable for CSS background-image."""
    raw = svg_icon(name, color=color, size=size, stroke_width=stroke_width)
    b64 = base64.b64encode(raw.encode("utf-8")).decode("ascii")
    return f"data:image/svg+xml;base64,{b64}"
