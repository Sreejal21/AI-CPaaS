"""Caller profile built live from what the caller says (rule-based: zero added latency)."""
from __future__ import annotations

import re
from dataclasses import dataclass

_NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7,
              "eight": 8, "nine": 9, "ten": 10}
_NUM = r"(\d+(?:\.\d+)?|" + "|".join(_NUM_WORDS) + r")"
_CITY_ALIASES = [  # longest first
    ("greater noida", "Greater Noida"), ("gurugram", "Gurgaon"), ("gurgaon", "Gurgaon"),
    ("noida", "Noida"), ("lucknow", "Lucknow"), ("ghaziabad", "NCR"), ("faridabad", "NCR"),
    ("delhi", "NCR"), ("ncr", "NCR"),
]
_HOME_CUES = re.compile(r"\b(stay|stays|staying|live|lives|living|from|based|reside|residing|calling from)\b", re.I)
_NAME_STOP = {"looking", "interested", "calling", "from", "not", "a", "an", "in", "the", "here", "just",
              "also", "actually", "planning", "thinking", "trying", "want", "wanting", "ok", "okay", "fine",
              "good", "sure", "sorry", "so", "very", "really", "going", "having", "wondering", "currently"}
_NAME_RE = re.compile(r"\b(?:my name is|my name's|this is|i am|i'm|i’m|it's|it is|call me|myself)\s+([A-Za-z]{2,})", re.I)


def _to_float(tok: str) -> float:
    return float(_NUM_WORDS[tok.lower()]) if tok.lower() in _NUM_WORDS else float(tok)


@dataclass
class Profile:
    name: str | None = None
    home_city: str | None = None
    interest_city: str | None = None
    ptype: str | None = None          # apartment | villa | plot | penthouse
    bhk: int | None = None
    budget_cr: float | None = None
    timeline: str | None = None
    wants_luxury: bool = False

    @property
    def city(self) -> str | None:
        return self.interest_city or self.home_city

    def describe(self) -> str:
        parts = []
        if self.name: parts.append(f"name={self.name}")
        if self.home_city: parts.append(f"lives in {self.home_city}")
        if self.interest_city: parts.append(f"wants property in {self.interest_city}")
        if self.ptype: parts.append(f"property type={self.ptype}")
        if self.bhk: parts.append(f"{self.bhk}BHK")
        if self.budget_cr: parts.append(f"budget about {self.budget_cr:g} crore")
        if self.timeline: parts.append(f"plans to move {self.timeline}")
        if self.wants_luxury: parts.append("interested in luxury")
        return "; ".join(parts) if parts else "nothing known yet"

    def missing(self) -> list[str]:
        m = []
        if not (self.home_city or self.interest_city): m.append("where they stay")
        if not self.ptype and not self.bhk: m.append("what they are looking for (type and BHK)")
        if not self.budget_cr: m.append("budget")
        if not self.timeline: m.append("when they plan to move")
        return m

import difflib

_FUZZY_CITIES = ["noida", "gurgaon", "gurugram", "lucknow", "delhi", "ghaziabad", "faridabad"]
_NUMW = r"(\d+(?:\.\d+)?|one|two|three|four|five|six|seven|eight|nine|ten)"


def normalize_stt(text: str) -> str:
    t = re.sub(r"\b(\d|one|two|three|four|five)\s*-?\s*b\s*\.?\s*h(?:\s*\.?\s*[kcg])?\b", r"\1bhk", text, flags=re.I)
    t = re.sub(r"\b" + _NUMW + r"\s*(?:cores?|crows?|crowds?)\b", r"\1 crore", t, flags=re.I)
    t = re.sub(r"\b" + _NUMW + r"\s*(?:lacks?|lacs?|lax)\b", r"\1 lakh", t, flags=re.I)

    def fix(m):
        w = m.group(0)
        if len(w) < 4 or w.lower() in _FUZZY_CITIES:
            return w
        hit = difflib.get_close_matches(w.lower(), _FUZZY_CITIES, n=1, cutoff=0.75)
        return hit[0] if hit else w
    return re.sub(r"[A-Za-z]+", fix, t)

def update_profile(p: Profile, text: str) -> Profile:
    text = normalize_stt(text)
    low = text.lower()

    if (m := _NAME_RE.search(text)) and m.group(1).lower() not in _NAME_STOP:
        p.name = m.group(1).title()

    for alias, canon in _CITY_ALIASES:
        for cm in re.finditer(r"\b" + re.escape(alias) + r"\b", low):
            before = low[max(0, cm.start() - 30):cm.start()]
            if _HOME_CUES.search(before):
                p.home_city = canon
            else:
                p.interest_city = canon
        low = re.sub(r"\b" + re.escape(alias) + r"\b", " ", low)  # avoid 'noida' matching inside 'greater noida'

    low = text.lower()
    if "penthouse" in low: p.ptype = "penthouse"
    elif "villa" in low: p.ptype = "villa"
    elif re.search(r"\bplots?\b|\bland\b", low): p.ptype = "plot"
    elif re.search(r"\bapartments?\b|\bflats?\b|\bhk\b", low): p.ptype = "apartment"

    if m := re.search(_NUM + r"\s*-?\s*bhk", low):
        p.bhk = int(_to_float(m.group(1)))

    budget = None
    for m in re.finditer(_NUM + r"\s*(crores?|cr|lakhs?|lacs?)\b", low):
        val = _to_float(m.group(1))
        budget = val if m.group(2).startswith("c") else val / 100
    if budget:
        p.budget_cr = round(budget, 2)

    if m := re.search(r"\b(?:in|within|after|by)\s+(?:about |around )?" + _NUM + r"\s+(weeks?|months?|years?)\b", low):
        p.timeline = f"in {m.group(1)} {m.group(2)}"
    elif m := re.search(r"\b(next (?:month|year|quarter)|this year|immediately|asap|right away|soon)\b", low):
        p.timeline = m.group(1)

    if re.search(r"\b(luxury|ultra[- ]luxury|premium|high[- ]end|exclusive)\b", low) or p.ptype == "penthouse":
        p.wants_luxury = True
    return p
