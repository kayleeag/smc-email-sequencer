"""SMC officer roster (from `Committee List for Email Signoff`) and CC/BCC routing.

The routing rules themselves are the frozen ones in ml_project/pipeline/stage_logic.py; this module only
adds each officer's signoff details and which hand-typed voice their emails use.
"""
from __future__ import annotations

import re
import sys
from dataclasses import dataclass

from . import config

sys.path.insert(0, str(config.ROOT / "ml_project" / "pipeline"))
import stage_logic as sl  # noqa: E402  (frozen ML-project file, imported unchanged)


@dataclass(frozen=True)
class Officer:
    full_name: str
    first_name: str
    program: str
    position: str          # signoff line 3
    intro_role: str        # "I serve as the ___ of the SMC" (orange)
    department: str
    email_local: str
    voice: str = "saranya"  # which hand-typed template set their emails use

    def signoff(self) -> str:
        return "\n".join([self.full_name, f"UW - {self.program} {config.CLASS_YEAR}", self.position,
                          f"{config.CLUB_NAME} ({config.CLUB_SHORT})"])


_ROWS = [
    # full name, first, program, position, intro role, department, email local part, voice
    ("Sai Saranya Kannan", "Saranya", "MSBA", "President", "President", "Administrative Executive", "sai.kannan", "saranya"),
    ("Kaylee Goulding", "Kaylee", "MSBA", "Vice President / Secretary", "Vice President and Secretary", "Marketing & Communications", "kaylee.goulding", "kaylee"),
    ("Akshaya Jonnalagadda", "Akshaya", "MSIS", "Strategy, AI & Tech and Alumni", "Strategy lead for AI & Tech and Alumni", "AI & Tech", "akshaya.jonnalagadda", "saranya"),
    ("Savleen Kaur", "Savleen", "MSBA", "Strategy, Operations & Case Competitions", "Strategy lead for Operations and Case Competitions", "Operations", "savleen.kaur", "saranya"),
    ("Vy Doan", "Vy", "MSBA", "Function Lead, Marketing & Communications", "Function Lead for Marketing & Communications", "Marketing & Communications", "vy.doan", "saranya"),
    ("Youness Moustahfid", "Youness", "MSBA", "Function Lead, Marketing & Communications", "Function Lead for Marketing & Communications", "Marketing & Communications", "youness.moustahfid", "saranya"),
    ("Emerson Liu", "Emerson", "MSIS", "Function Lead, AI & Tech", "Function Lead for AI & Tech", "AI & Tech", "emerson.liu", "saranya"),
    ("Oyunkhand Enkhbayasgalan", "Oyunkhand", "MSBA", "Function Lead, AI & Tech", "Function Lead for AI & Tech", "AI & Tech", "oyunkhand.enkhbayasgalan", "saranya"),
    ("Divya Rawal", "Divya", "MSIS", "Function Lead, Alumni", "Function Lead for Alumni", "Alumni", "divya.rawal", "saranya"),
    ("Angela (Pin-Cheng) Tsao", "Angela", "MSBA", "Function Lead, Case Competitions & Career", "Function Lead for Case Competitions & Career", "Case Competitions & Career", "angela.tsao", "saranya"),
    ("Raeann Liu", "Raeann", "MSCM", "Function Lead, Case Competitions & Career", "Function Lead for Case Competitions & Career", "Case Competitions & Career", "raeann.liu", "saranya"),
    ("Elena Quan", "Elena", "MSBA", "Function Lead, Operations", "Function Lead for Operations", "Operations", "elena.quan", "saranya"),
    ("Alyssa Wang", "Alyssa", "MSBA", "Function Lead, Operations", "Function Lead for Operations", "Operations", "alyssa.wang", "saranya"),
]
ROSTER: dict[str, Officer] = {r[0]: Officer(*r) for r in _ROWS}
EXTRA = {"Bhumika Choudhary": "bhumika.choudhary"}   # BCC-only

CAREER_WORDS = re.compile(r"\b(recruit\w*|career\w*|judg\w*|mentor\w*|case competition\w*|interview\w*|hiring|talent)\b", re.I)


def officer(name: str) -> Officer | None:
    """Exact roster match, or a unique first-name match (never a guess)."""
    name = (name or "").strip()
    if name in ROSTER:
        return ROSTER[name]
    hits = [o for o in ROSTER.values() if o.first_name.lower() == name.lower()]
    return hits[0] if len(hits) == 1 else None


def address(name: str) -> str:
    """Demo mode: committee members get fake @example.test addresses (real names, unreachable inbox)."""
    if not config.DEMO_MODE and name in config.OFFICER_EMAILS:
        return config.OFFICER_EMAILS[name]
    local = ROSTER[name].email_local if name in ROSTER else EXTRA.get(name, re.sub(r"[^a-z.]", "", name.lower().replace(" ", ".")))
    return f"{local}@{config.FAKE_DOMAIN}"


def route(contact_email: str, sender: str, context_text: str = "", uw_alumni: bool = False) -> dict:
    """To / CC / BCC using the frozen routing map."""
    o = ROSTER[sender]
    dept = sl.routing_department(sender, o.department, uw_class="Alumni" if uw_alumni else "",
                                 case_comp_or_career=bool(CAREER_WORDS.search(context_text)))
    rec = sl.recipients(contact_email, sender, dept)
    fmt = lambda names: ", ".join(f"{n} <{address(n)}>" for n in names) if isinstance(names, list) else names
    return {"to": rec["to"], "cc": fmt(rec["cc"]), "bcc": fmt(rec["bcc"]), "department": dept, "hold": rec["hold"]}
