"""Property knowledge base + context-aware filtering (the anti-hallucination layer)."""
from __future__ import annotations

import json
from pathlib import Path

from src.agents.profile import Profile


def _fmt_price(lo: float, hi: float) -> str:
    def f(v: float) -> str:
        return f"{round(v * 100)} lakh" if v < 1 else f"{v:g} crore"
    return f"{f(lo)} to {f(hi)}"


class KnowledgeBase:
    def __init__(self, path: Path):
        data = json.loads(Path(path).read_text(encoding="utf-8"))
        self.projects: list[dict] = data["projects"]
        self.ncr: set[str] = set(data["ncr_cities"])
        self.general: dict = data["general"]
        self.cities: set[str] = {p["city"] for p in self.projects}

    def _city_filter(self, city: str | None) -> set[str] | None:
        if not city:
            return None
        if city == "NCR":
            return self.ncr
        return {city} if city in self.cities else set()

    def search(self, p: Profile, limit: int = 3) -> tuple[list[dict], str]:
        """Return (projects, note). Property TYPE is never relaxed: a villa request never gets an apartment."""
        cities = self._city_filter(p.city)
        note = ""
        if cities == set():
            note = (f"We have no projects in {p.city}. Say so honestly and offer our Delhi NCR options "
                    f"(Noida, Greater Noida, Gurgaon).")
            cities = None

        def run(use_city: bool, use_bhk: bool, use_budget: bool) -> list[dict]:
            out = []
            for pr in self.projects:
                if p.ptype and pr["type"] != p.ptype: continue
                if use_city and cities is not None and pr["city"] not in cities: continue
                if use_bhk and p.bhk and pr["bhk"] and p.bhk not in pr["bhk"]: continue
                if use_budget and p.budget_cr and pr["price_cr"][0] > p.budget_cr * 1.1: continue
                out.append(pr)
            return out

        for flags in [(1, 1, 1), (1, 1, 0), (1, 0, 0), (0, 0, 0)]:
            res = run(*map(bool, flags))
            if res:
                if flags != (1, 1, 1) and not note:
                    note = ("No project matches every preference exactly. Mention the closest options honestly "
                            "(e.g. slightly above budget or a different BHK / city).")
                return res[:limit], note
        return [], note or (f"We have no {p.ptype or 'matching'} projects right now. Say the sales team "
                            f"will follow up; do NOT suggest a different property type.")

    @staticmethod
    def format(projects: list[dict]) -> str:
        if not projects:
            return "(no matching projects)"
        lines = []
        for pr in projects:
            bhk = "/".join(map(str, pr["bhk"])) + "BHK, " if pr["bhk"] else ""
            lines.append(f"- {pr['name']} ({pr['type']}, {pr['locality']}, {pr['city']}, {pr['tier']}): {bhk}"
                         f"{_fmt_price(*pr['price_cr'])}, {pr['size_sqft']} sq ft, possession {pr['possession']}. "
                         f"Highlights: {', '.join(pr['highlights'])}.")
        return "\n".join(lines)
