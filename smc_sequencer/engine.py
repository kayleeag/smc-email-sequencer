"""Template engine: a voice's hand-typed template + one contact's inputs -> one email draft.

Nothing is generated freely. Every sentence comes from a person's hand-typed template; the only
variable text is the inputs officers and guests gave on the forms (each tied to one of Saranya's
highlight colors), plus a few derived grammar helpers. If a stage needs an input that is
missing, the engine returns a HOLD with the reason instead of guessing.
"""
from __future__ import annotations

import html
import json
import re
from functools import lru_cache

from . import config, guard, inputs, roster

PLACEHOLDER = re.compile(r"\{(link:)?([a-z_0-9]+)\}")
MONTH_QUARTER = {m: q for q, ms in {"winter": "january february march", "spring": "april may june",
                                     "summer": "july august", "autumn": "september october november december"}.items()
                 for m in ms.split()}
ARTICLE = re.compile(r"^(a|an|the)\s+", re.I)


@lru_cache(maxsize=None)
def load_voice(voice: str) -> dict:
    path = config.TEMPLATE_DIR / f"{voice}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {"stages": {}}


def voices() -> list[str]:
    return sorted(p.stem for p in config.TEMPLATE_DIR.glob("*.json"))


def stage_template(stage: str, voice: str) -> tuple[dict, str]:
    """The voice's own template for this stage, or Saranya's if that voice hasn't typed it yet."""
    t = load_voice(voice).get("stages", {}).get(stage)
    if t and t.get("paragraphs"):
        return t, voice
    return load_voice("saranya")["stages"][stage], "saranya"


def _plural(noun_phrase: str) -> str:
    w = ARTICLE.sub("", noun_phrase).strip()
    if not w:
        return w
    return w if w.endswith("s") else (w[:-1] + "ies" if w.endswith("y") and w[-2:-1] not in "aeiou" else w + "s")


def derive(v: dict, stage: str, voice_data: dict, officer: roster.Officer | None) -> dict:
    """Grammar helpers worked out from the answers (shown in grey in the demo)."""
    d = dict(v)
    part = ARTICLE.sub("", v.get("program_part", "")).strip()
    stype = v.get("session_type", "").strip().lower()
    d["session_type"] = stype
    d["session_name"] = " ".join(x for x in (part, stype) if x)
    d["session_title"] = d["session_name"].title()
    words = v.get("program_name", "").split()
    d["program_short"] = words[-1] if words else ""
    pp = v.get("program_part", "").strip()
    d["program_part_cap"] = pp[:1].upper() + pp[1:]
    d["program_part_plural"] = _plural(pp)
    q = MONTH_QUARTER.get(v.get("program_timing", "").strip().lower())
    d["program_quarter_clause"] = f", in the {q} quarter" if q else ""
    role = v.get("role", "").strip()
    d["role_the"] = re.sub(r"\bthis\b", "the", role, count=1)
    d["role_it"] = (role.split(" this ")[0] + " it") if " this " in role else role
    d["role_verb"] = role.split(" ")[0] if role else "joining"
    d["role_verb_base"] = re.sub(r"ing$", "", d["role_verb"]) if d["role_verb"].endswith("ing") else "join"
    people = v.get("intro_meeting_people", "").strip()
    d["intro_meeting_others"] = re.sub(r"^you,?\s*(and\s+)?", "", people)
    agenda = [re.sub(r"^[0-9]+[.)]\s*", "", a.strip(" -•\t")) for a in re.split(r"\n|\|", v.get("agenda", ""))]
    d["agenda"] = "\n".join(f"{n}. {a}" for n, a in enumerate([a for a in agenda if a], 1))
    rp = voice_data.get("reason_phrases") or load_voice("saranya")["reason_phrases"]
    d["reason_general"] = rp["general"]
    d["reason_followup_cold"] = rp["followup_cold"]
    d["reason_followup_warm"] = rp["followup_warm"]
    pl = voice_data.get("pleasantries") or load_voice("saranya")["pleasantries"]
    d["pleasantry"] = pl.get(stage, "")
    if officer:
        d["sender_first_name"] = officer.first_name
        d["sender_intro_role"] = officer.intro_role
        d["signoff"] = officer.signoff()
    return d


def _missing(stage: str, v: dict, is_event: bool) -> list[str]:
    need = inputs.REQUIRED.get(stage, []) + (inputs.REQUIRED.get(f"{stage}:event", []) if is_event else [])
    return [k for k in need if not str(v.get(k, "")).strip()]


def render(stage: str, v: dict, voice: str | None = None) -> dict:
    """Return {status, subject, text, html, annotated, missing, voice_used, ...} for one stage."""
    officer = roster.officer(v.get("officer_name", ""))
    if not voice and officer:   # an officer's own file (templates/<first name>.json) wins once it exists
        own = officer.first_name.lower()
        voice = own if (config.TEMPLATE_DIR / f"{own}.json").exists() else officer.voice
    voice = voice or "saranya"
    is_event = v.get("invite_type", "").lower().startswith("a specific")
    out = {"stage": stage, "voice_requested": voice}
    unsafe = guard.check(v)
    if unsafe:
        return {**out, "status": "HOLD", "missing": unsafe,
                "reason": "Unsafe input, not copied into an email: " + "; ".join(unsafe) + ". A person must read it."}
    problems = ([] if officer else ["officer not on the roster"]) + _missing(stage, v, is_event)
    if problems:
        return {**out, "status": "HOLD", "missing": problems,
                "reason": "Missing or unknown: " + ", ".join(problems) + ". A person must fill these in; nothing was guessed."}
    tpl, used = stage_template(stage, voice)
    d = derive(v, stage, load_voice(used), officer)
    keep = lambda p: p if isinstance(p, str) else (p["text"] if (p["if"] == "event") == is_event else None)
    paras = [x for x in (keep(p) for p in tpl["paragraphs"]) if x]
    paras = [f"{tpl.get('greeting', 'Hello')} {{contact_first_name}},"] + paras
    subject = tpl.get("subject_event") if is_event and tpl.get("subject_event") else tpl["subject"]

    def fill(s: str, mode: str) -> str:
        def rep(m):
            is_link, key = m.group(1), m.group(2)
            if is_link:
                text, url = config.LINKS[key]
                if mode == "text":
                    return f"{text} ({url})"
                if mode == "html":
                    return f'<a href="{html.escape(url)}"><b>{html.escape(text)}</b></a>'
                return f'<a class="in link" data-key="{key}" href="{html.escape(url)}" title="{key}: inserted by code">{html.escape(text)}</a>'
            val = str(d.get(key, ""))
            if mode == "text":
                return val
            if mode == "html":
                return html.escape(val).replace("\n", "<br>")
            color = inputs.CATALOG.get(key, ("", "derived"))[1]
            return f'<span class="in {color}" data-key="{key}" title="{key}">{html.escape(val).replace(chr(10), "<br>")}</span>'
        if mode == "text":
            return PLACEHOLDER.sub(rep, s)
        parts, last = [], 0
        for m in PLACEHOLDER.finditer(s):
            parts.append(html.escape(s[last:m.start()]).replace("\n", "<br>"))
            parts.append(rep(m))
            last = m.end()
        parts.append(html.escape(s[last:]).replace("\n", "<br>"))
        return "".join(parts)

    signoff_text = "Regards,\n" + d["signoff"]
    text = "\n\n".join(fill(p, "text") for p in paras) + "\n\n" + signoff_text
    body_html = ('<div style="font-family:Aptos,Calibri,Arial,sans-serif;font-size:12pt;line-height:1.4">'
                 + "".join(f'<p style="margin:0 0 12pt 0">{fill(p, "html")}</p>' for p in paras)
                 + '<p style="margin:0">Regards,<br>' + html.escape(d["signoff"]).replace("\n", "<br>") + "</p></div>")
    annotated = ("".join(f"<p>{fill(p, 'annotated')}</p>" for p in paras)
                 + '<p>Regards,<br><span class="in pink" data-key="signoff" title="signoff">'
                 + html.escape(d["signoff"]).replace("\n", "<br>") + "</span></p>")
    leftover = PLACEHOLDER.findall(text)
    if leftover:  # a template typo must never reach a draft
        return {**out, "status": "HOLD", "missing": [k for _, k in leftover], "reason": "Unfilled placeholder in template"}
    return {**out, "status": "DRAFT", "voice_used": used, "subject": fill(subject, "text"),
            "subject_annotated": fill(subject, "annotated"), "text": text, "html": body_html,
            "annotated": annotated, "missing": [], "minutes_by_hand": load_voice("saranya")["minutes_to_hand_type"].get(stage)}
