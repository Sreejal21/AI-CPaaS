"""Chat with the sales agent in the terminal (tests Gemini key + prompts + routing, no audio).
   python scripts/text_chat.py"""
import asyncio, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.agents.knowledge import KnowledgeBase
from src.agents.profile import Profile, update_profile
from src.agents.prompts import build_system_prompt, greeting
from src.agents.router import pick_agent
from src.config import settings as cfg
from src.llm.gemini_client import GeminiLLM


async def main():
    llm, kb, prof, key = GeminiLLM(cfg.gemini_api_key, cfg.gemini_model), KnowledgeBase(cfg.kb_path), Profile(), "generic"
    g = greeting("inbound", cfg.company_name, cfg.agent_name)
    print("AGENT:", g)
    hist = [{"role": "user", "text": "(call connected)"}, {"role": "model", "text": g}]
    while True:
        text = input("YOU:   ").strip()
        if not text: continue
        update_profile(prof, text)
        new = pick_agent(prof, key, cfg.luxury_budget_cr)
        handoff, key = new != key, new
        projects, note = kb.search(prof)
        name = cfg.luxury_agent_name if key == "luxury" else cfg.agent_name
        system = build_system_prompt(agent_key=key, agent_name=name, company=cfg.company_name, direction="inbound",
                                     profile=prof, projects_text=kb.format(projects),
                                     general=" ".join(kb.general.values()), note=note, handoff=handoff)
        hist.append({"role": "user", "text": text})
        print(f"[{key}] profile: {prof.describe()}\n{name.upper()}: ", end="", flush=True)
        reply = ""
        async for tok in llm.stream(system, hist):
            print(tok, end="", flush=True); reply += tok
        print(); hist.append({"role": "model", "text": reply})

asyncio.run(main())
