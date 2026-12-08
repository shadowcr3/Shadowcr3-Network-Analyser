"""ReportLab colours derived from the shared brand constants."""
from __future__ import annotations

from reportlab.lib.colors import HexColor

from shadowcr3_na import branding as _b

NAME, NAME_ACCENT, PRODUCT, PRODUCT_TITLE = _b.NAME, _b.NAME_ACCENT, _b.PRODUCT, _b.PRODUCT_TITLE
NAVY, INK, SLATE, MUTED = (HexColor(_b.NAVY), HexColor(_b.INK), HexColor(_b.SLATE),
                           HexColor(_b.MUTED))
ACCENT, ACCENT_DARK, BAND_TEXT = HexColor(_b.ACCENT), HexColor(_b.ACCENT_DARK), HexColor(_b.BAND_TEXT)
LIGHT, BORDER, WHITE = HexColor(_b.LIGHT), HexColor(_b.BORDER), HexColor(_b.WHITE)
OK, WARN, BAD = HexColor(_b.OK), HexColor(_b.WARN), HexColor(_b.BAD)
