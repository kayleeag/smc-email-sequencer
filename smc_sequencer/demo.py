"""Build the color-coded "Guest Journey" demo page from the database.

    python -m smc_sequencer demo            -> output/guest_journey.html (and docs/demo.html with --publish)

Every variable piece of every email is shown in the highlight color Saranya used for it, with
the form question it came from, so a viewer can see that nothing was invented.
"""
from __future__ import annotations

import html
import json
from datetime import datetime

from . import config, db, engine, inputs, roster

JOURNEY_STAGES = ["1A", "1B", "2A", "2B", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"]


def build(con) -> dict:
    people = []
    for c in db.contacts(con):
        v = db.inputs_for(con, c["id"])
        track_stages = [s for s in JOURNEY_STAGES if not (s in ("1A", "2A") and c["track"] == "Warm")
                        and not (s in ("1B", "2B") and c["track"] == "Cold")]
        typed = [vo for vo in engine.voices() if engine.load_voice(vo).get("stages")]
        stages = {s: {vo: engine.render(s, v, vo) for vo in typed} for s in track_stages}
        survey = con.execute("SELECT * FROM guest_survey WHERE contact_id=? ORDER BY id DESC", (c["id"],)).fetchone()
        intake = con.execute("SELECT raw_json FROM pre_guest_intake WHERE contact_id=? ORDER BY id DESC", (c["id"],)).fetchone()
        people.append({"id": c["id"], "name": c["full_name"], "first": c["first_name"], "last": c["last_name"],
                       "email": c["email"], "track": c["track"], "referrer": c["referrer"],
                       "inputs": v, "to_note": "left blank on purpose", "stages": stages, "order": track_stages,
                       "route": roster.route(c["email"], c["referrer"], " ".join(str(x) for x in v.values())) if roster.officer(c["referrer"]) else None,
                       "survey": dict(survey) if survey else None,
                       "intake_raw": json.loads(intake["raw_json"]) if intake else None})
    holds = [{"reason": h["reason"], "raw": json.loads(h["raw_json"])} for h in con.execute("SELECT * FROM intake_holds")]
    return {"people": people, "intake_holds": holds, "catalog": {k: list(t) for k, t in inputs.CATALOG.items()},
            "colors": inputs.COLORS, "voices": [v for v in sorted(engine.voices(), key=lambda x: x != "saranya") if engine.load_voice(v).get("stages")],
            "saranya": engine.load_voice("saranya"),
            "backend": {"name": config.DRAFT_BACKEND, "gmail": config.GMAIL_ADDRESS, "outlook": config.OUTLOOK_ACCOUNT},
            "links": {k: list(v) for k, v in config.LINKS.items()}, "built": f"{datetime.now():%b %d, %Y %H:%M}"}


SAMPLE = {"officer_name": "Kaylee Goulding", "contact_full_name": "Jordan Rivera", "contact_first_name": "Jordan",
          "contact_email": "jordan.rivera@example.test", "track": "Warm", "invite_type": "A specific event",
          "program_name": "a day-long hackathon", "program_timing": "February", "program_part": "a case competition",
          "session_type": "workshop", "session_timing": "the last week of November",
          "role": "leading this case competition workshop", "time_commitment": "90 mins",
          "topics": "winning strategies, expectations of judges", "intro_meeting_people": "you, Saranya and me",
          "meeting_window": "next week", "event_title": "Case Competition 101", "event_date": "Nov 23, 2026",
          "event_time": "4:00pm to 5:30pm", "event_location": "PCAR 190, 4277 E Stevens Way NE, Seattle, WA 98195",
          "agenda": "Welcome and a quick introduction to SMC\nWinning strategies for case competitions (led by you)\nWhat judges expect\nQ&A",
          "recap": "Your session gave our students a better idea of how to approach a case competition"}


def write_voice_data(path) -> str:
    """docs/assets/voice-data.js: Saranya's templates, the input catalog and sample values for Voice Studio."""
    sar = engine.load_voice("saranya")
    officer = roster.officer(SAMPLE["officer_name"])
    samples = {st: engine.derive(SAMPLE, st, sar, officer) for st in inputs.STAGES}
    data = {"saranya": sar, "catalog": {k: list(t) for k, t in inputs.CATALOG.items()}, "derived": inputs.DERIVED,
            "colors": inputs.COLORS, "samples": samples, "stages": inputs.STAGES,
            "links": {k: list(v) for k, v in config.LINKS.items()}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("window.SMC_VOICE_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    return str(path)


def write(con, path) -> str:
    data = build(con)
    page = PAGE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return str(path)


PAGE = (config.ROOT / "smc_sequencer" / "demo_page.html").read_text(encoding="utf-8")
