from __future__ import annotations

import re


def clean_text(text: str, limit: int = 500) -> str:
    return re.sub(r"[^\x20-\x7e\n]", "?", text)[:limit]
