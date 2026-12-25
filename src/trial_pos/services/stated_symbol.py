"""D-212 (2026-12-24): the symbol a registration statement gives for the company's OWN listed common stock (or ordinary
shares, or ADSs), for dating a 2009-16 filer's ticker without a current-ticker guess. Pure. Sentences about applying or
intending to list (a company not yet trading) and about warrants or units are not read; the first listed symbol wins.
"""
from __future__ import annotations

import re
from typing import Optional

_SECURITY = r"(?:common\s+stock|common\s+shares|ordinary\s+shares|american\s+depositary\s+shares|ADSs)"
_VENUE = (r"(?:the\s+)?(?:NASDAQ|Nasdaq|New\s+York\s+Stock\s+Exchange|NYSE(?:\s+(?:American|MKT|Amex))?|"
          r"American\s+Stock\s+Exchange|OTC(?:QB|QX|BB)?|OTC\s+Bulletin\s+Board|OTC\s+Markets)")
_LISTED = re.compile(_SECURITY + r"[^.;]{0,160}?\b(?:is|are|is\s+currently|are\s+currently)\s+(?:listed|traded|quoted)\s+on\s+"
                     + _VENUE + r"[^.;]{0,120}?\bunder\s+the\s+(?:trading\s+)?symbol\s+[\"“'‘]?([A-Z]{1,5})\b", re.IGNORECASE)
_PLAN = re.compile(r"\b(?:applied|apply|intend|will\s+be|proposed|expect|anticipate)\b", re.IGNORECASE)


def text_of(html_or_text: str) -> str:
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", html_or_text or "")
    t = re.sub(r"<[^>]+>", " ", t)
    t = t.replace("&nbsp;", " ").replace("&#8220;", "\"").replace("&#8221;", "\"").replace("&amp;", "&")
    return re.sub(r"\s+", " ", t)


def own_symbol(raw: str) -> Optional[str]:
    t = text_of(raw)
    for m in _LISTED.finditer(t):
        if _PLAN.search(m.group(0)):
            continue
        sym = m.group(1).upper()
        if sym.endswith("W") and len(sym) == 5 and "warrant" in t[max(0, m.start() - 80):m.end()].lower():
            continue
        return sym
    return None
