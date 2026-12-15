"""SQLite intake database: create it, load Microsoft Forms exports into it, read inputs back.

Microsoft Forms exports responses to Excel (Responses > Open in Excel). Save or download that
file and run `python -m smc_sequencer import-intake <file.xlsx|file.csv>`. Columns are matched
by the start of the question text, so re-ordering questions in the form doesn't break anything.
"""
from __future__ import annotations

import csv
import json
import re
import sqlite3
from pathlib import Path

from . import config, roster

SCHEMA = config.ROOT / "database" / "schema.sql"
TITLES = re.compile(r"^(dr|mr|mrs|ms|mx|prof)\.?\s+", re.I)

# column-name prefix in the Forms export  ->  database field
INTAKE_COLUMNS = {
    "Your name": "officer_name",
    "Contact's full name": "contact_full_name",
    "Contact's email": "contact_email",
    "Do you know this contact personally": "track",
    "What are you inviting them to": "invite_type",
    "What is the larger event or program": "program_name",
    "When is it": "program_timing",
    "Which part of it is this guest helping with": "program_part",
    "What kind of session": "session_type",
    "When is the session": "session_timing",
    "What role would you like them to play": "role",
    "About how long would it take them": "time_commitment",
    "What would you like them to share": "topics",
    "Completion time": "submitted_at",
}
SURVEY_COLUMNS = {
    "Your full name": "full_name",
    "Your email": "email",
    "Your name and title as they should appear": "promo_name_title",
    "Which days and times work for a 30-minute intro meeting": "intro_meeting_times",
    "Which dates and times work for the session": "session_times",
    "Would you like to join in person or virtually": "attendance_mode",
    "What would you like to cover": "agenda_notes",
    "Anything you need from us": "needs",
    "Completion time": "submitted_at",
}


def connect(path: Path | str | None = None) -> sqlite3.Connection:
    path = Path(path or config.DB_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA.read_text(encoding="utf-8"))
    for o in roster.ROSTER.values():
        con.execute("INSERT OR IGNORE INTO officers VALUES (?,?,?,?,?,?)",
                    (o.full_name, o.first_name, o.program, o.position, o.department, o.voice))
    con.commit()
    return con


def split_name(full: str) -> tuple[str, str]:
    """'Dr. Tejash Patel' -> ('Tejash', 'Patel'). The first name is what every email uses."""
    parts = TITLES.sub("", " ".join((full or "").split())).split(" ")
    return (parts[0], " ".join(parts[1:])) if parts and parts[0] else ("", "")


def norm_email(e: str) -> str:
    return (e or "").strip().lower()


def _clean(v) -> str:
    return "" if v is None else " ".join(str(v).split())


def _session_type(v: str) -> str:
    v = _clean(v).lower()
    return {"judging": "judging session"}.get(v, v)


def read_export(path: Path | str) -> list[dict]:
    path = Path(path)
    if path.suffix.lower() in (".xlsx", ".xlsm"):
        import openpyxl  # pip install openpyxl
        ws = openpyxl.load_workbook(path, read_only=True, data_only=True).active
        rows = list(ws.iter_rows(values_only=True))
        head = [_clean(h) for h in rows[0]]
        return [dict(zip(head, r)) for r in rows[1:] if any(r)]
    with open(path, newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def _map(row: dict, columns: dict) -> dict:
    out = {}
    for col, val in row.items():
        for prefix, field in columns.items():
            if _clean(col).startswith(prefix) and field not in out:
                out[field] = _clean(val)
    return out


def upsert_contact(con, full_name: str, email: str, track: str, referrer: str) -> int:
    first, last = split_name(full_name)
    email = norm_email(email)
    track = "Warm" if track.lower().startswith(("yes", "warm")) else "Cold"
    synthetic = int(email.endswith("@" + config.FAKE_DOMAIN))
    row = con.execute("SELECT id FROM contacts WHERE email = ?", (email,)).fetchone()
    if row:
        con.execute("UPDATE contacts SET first_name=?, last_name=?, full_name=?, track=?, referrer=? WHERE id=?",
                    (first, last, full_name, track, referrer, row["id"]))
        return row["id"]
    cur = con.execute("INSERT INTO contacts (first_name,last_name,full_name,email,track,referrer,is_synthetic) "
                      "VALUES (?,?,?,?,?,?,?)", (first, last, full_name, email, track, referrer, synthetic))
    return cur.lastrowid


def add_intake(con, answers: dict, raw: dict | None = None) -> tuple[int | None, str]:
    """One Officer Intake response -> contacts + pre_guest_intake. Returns (contact_id, problem)."""
    a = {k: _clean(v) for k, v in answers.items()}
    officer = roster.officer(a.get("officer_name", ""))
    problems = [m for m, ok in [("officer not on the roster", officer),
                                ("no contact name", a.get("contact_full_name")),
                                ("no valid contact email", re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", a.get("contact_email", "")))] if not ok]
    if problems:
        problems[0] = problems[0][0].upper() + problems[0][1:]
        con.execute("INSERT INTO intake_holds (reason, raw_json) VALUES (?,?)",
                    ("; ".join(problems), json.dumps(raw or answers, default=str, ensure_ascii=False)))
        con.commit()
        return None, "; ".join(problems)
    cid = upsert_contact(con, a["contact_full_name"], a["contact_email"], a.get("track", ""), officer.full_name)
    event = a.get("invite_type", "").lower().startswith("a specific")
    con.execute(
        "INSERT INTO pre_guest_intake (contact_id, submitted_at, officer_name, invite_type, program_name, program_timing,"
        " program_part, session_type, session_timing, role, time_commitment, topics, raw_json) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?)",
        (cid, a.get("submitted_at"), officer.full_name,
         "A specific event" if event else "General involvement with SMC",
         *(a.get(k) or None if event else None for k in ("program_name", "program_timing", "program_part")),
         _session_type(a.get("session_type", "")) or None if event else None,
         *(a.get(k) or None if event else None for k in ("session_timing", "role", "time_commitment", "topics")),
         json.dumps(raw or answers, default=str, ensure_ascii=False)))
    con.commit()
    return cid, ""


def import_intake(con, path) -> list[str]:
    log = []
    for n, row in enumerate(read_export(path), 2):
        cid, problem = add_intake(con, _map(row, INTAKE_COLUMNS), row)
        log.append(f"row {n}: " + (f"contact #{cid}" if cid else f"SKIPPED - {problem}"))
    return log


def import_survey(con, path) -> list[str]:
    log = []
    for n, row in enumerate(read_export(path), 2):
        a = _map(row, SURVEY_COLUMNS)
        hit = con.execute("SELECT id FROM contacts WHERE email = ?", (norm_email(a.get("email", "")),)).fetchone()
        con.execute("INSERT INTO guest_survey (contact_id, submitted_at, full_name, email, promo_name_title, intro_meeting_times,"
                    " session_times, attendance_mode, agenda_notes, needs, raw_json) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                    (hit["id"] if hit else None, a.get("submitted_at"), a.get("full_name"), norm_email(a.get("email", "")),
                     a.get("promo_name_title"), a.get("intro_meeting_times"), a.get("session_times"),
                     a.get("attendance_mode"), a.get("agenda_notes"), a.get("needs"), json.dumps(row, default=str)))
        log.append(f"row {n}: " + (f"matched contact #{hit['id']}" if hit else "NO MATCHING CONTACT - needs review"))
    con.commit()
    return log


EVENT_FIELDS = ("intro_meeting_people", "meeting_window", "event_title", "event_date", "event_time",
                "event_location", "agenda", "recap")


def set_event(con, contact_id: int, **facts):
    facts = {k: v for k, v in facts.items() if k in EVENT_FIELDS and v is not None}
    con.execute("INSERT OR IGNORE INTO events (contact_id) VALUES (?)", (contact_id,))
    for k, v in facts.items():
        con.execute(f"UPDATE events SET {k} = ?, updated_at = datetime('now') WHERE contact_id = ?", (v, contact_id))
    con.commit()


def inputs_for(con, contact_id: int) -> dict:
    row = con.execute("SELECT * FROM contact_inputs WHERE contact_id = ?", (contact_id,)).fetchone()
    if not row:
        raise KeyError(f"No contact #{contact_id}")
    return {k: (row[k] or "") for k in row.keys()}


def contacts(con) -> list[sqlite3.Row]:
    return con.execute("SELECT c.*, (SELECT stage||' '||status FROM drafts d WHERE d.contact_id=c.id ORDER BY d.id DESC LIMIT 1)"
                       " AS last_draft FROM contacts c ORDER BY c.id").fetchall()
