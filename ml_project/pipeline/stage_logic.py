"""
SMC Email Sequencer — stage eligibility & routing logic
=======================================================
One question, answered the same way everywhere:

    "Given everything we know about this contact right now, what should the pipeline do next?"

    next_action(contact, now)  ->  Action(kind, stage, due_at, reason)

    kind is one of:
      DRAFT  — create a draft for `stage` (never send; a person reviews and sends)
      WAIT   — nothing to do yet; check again at `due_at`
      HOLD   — stop and ask a person (missing/conflicting input, or a stage whose
               control row isn't approved yet)
      HUMAN  — the contact replied with something a person must answer
      STOP   — sequence is over for this contact (no reply after Stage 3,
               do-not-contact, reconnection requested, …)

Standard library only, so the same file can run on your laptop, in a unit test,
or be pasted into a Make "Code" module (Python, paid Make plans).

Run the built-in checks:   python3 stage_logic.py
Run a demo timeline:       python3 stage_logic.py --demo
"""
from __future__ import annotations
from dataclasses import dataclass, field
from datetime import datetime, timedelta
import re, sys

# ---------------------------------------------------------------------------
# 1. CONFIG — every timing and scope decision lives here, nowhere else
# ---------------------------------------------------------------------------
CONFIG = {
    "followup_days": 4,            # Stage 1 → Stage 2 if no reply
    "breakup_days": 7,             # Stage 2 → Stage 3 if no reply
    "form_reminder_days": 4,       # Stage 4 → Stage 5 if form not submitted   (CONFIRM with Saranya)
    "booking_followup_days": 3,    # Stage 6 → Stage 6.5 if no meeting booked   (new stage)
    "decline_delay_hours": 2,      # Stage 11 no sooner than 2 h after a decline
    "business_hours": (9, 17),     # local time, Mon–Fri
    # Stages whose control rows are approved. Anything else → HOLD.
    "approved_stages": {"1A", "1B", "2A", "2B", "3", "4", "5", "7"},
    # Demo mode: compress time so "4 days" becomes 20 seconds on stage.
    "demo_mode": False,
    "demo_seconds_per_day": 5,
}

REQUIRED_FIELDS = ["contact_name", "contact_email", "track", "job_title", "organization", "referrer_name"]
NO_RELATIONSHIP = re.compile(r"never met|don'?t know (him|her|them)|no (prior )?connection|found (him|her|them)? ?on linkedin", re.I)


def days(n: float) -> timedelta:
    """A 'day' on the pipeline clock. In demo mode a day is a few seconds."""
    if CONFIG["demo_mode"]:
        return timedelta(seconds=n * CONFIG["demo_seconds_per_day"])
    return timedelta(days=n)


# ---------------------------------------------------------------------------
# 2. The contact's state — one row in the pipeline log sheet
# ---------------------------------------------------------------------------
@dataclass
class Contact:
    contact_name: str = ""
    contact_email: str = ""
    track: str = ""                 # "Warm" / "Cold" (from the Guest Form, final)
    job_title: str = ""
    organization: str = ""
    referrer_name: str = ""
    invite_type: str = ""           # "General SMC involvement" / "A specific event" (referral form, Nov 17)
    event_name: str = ""            # required when invite_type is a specific event
    role_requested: str = ""        # required when invite_type is a specific event
    referrer_on_roster: bool = True # resolved against Committee List for Email Signoff
    connection_text: str = ""       # "how did you meet them?" answer
    do_not_contact: bool = False
    duplicate_of_active: bool = False
    last_stage_sent: str | None = None
    last_sent_at: datetime | None = None
    reply_class: str = "none"       # none | accept | decline | question | reconnect_later | out_of_office | unsubscribe
    reply_at: datetime | None = None
    form_submitted: bool = False
    meeting_booked: bool = False
    meeting_held: bool = False


@dataclass
class Action:
    kind: str
    stage: str | None = None
    due_at: datetime | None = None
    reason: str = ""

    def __str__(self):
        s = self.kind + (f" {self.stage}" if self.stage else "")
        if self.due_at: s += f" @ {self.due_at:%Y-%m-%d %H:%M:%S}"
        return s + (f" — {self.reason}" if self.reason else "")


# ---------------------------------------------------------------------------
# 3. Helpers
# ---------------------------------------------------------------------------
def track_letter(c: Contact) -> str:
    return "B" if c.track.lower().startswith("warm") else "A"


def next_business_time(t: datetime) -> datetime:
    if CONFIG["demo_mode"]:
        return t
    start, end = CONFIG["business_hours"]
    while True:
        if t.weekday() < 5 and start <= t.hour < end:
            return t
        if t.weekday() >= 5 or t.hour >= end:
            t = (t + timedelta(days=1)).replace(hour=start, minute=0, second=0, microsecond=0)
        else:
            t = t.replace(hour=start, minute=0, second=0, microsecond=0)


def draft(stage: str, now: datetime, reason: str = "") -> Action:
    if stage not in CONFIG["approved_stages"]:
        return Action("HOLD", stage, reason=f"Stage {stage} control row not approved yet. {reason}".strip())
    return Action("DRAFT", stage, now, reason)


def timer(stage: str, sent_at: datetime, wait: timedelta, now: datetime, reason: str) -> Action:
    due = sent_at + wait
    return draft(stage, now, reason) if now >= due else Action("WAIT", stage, due, f"{stage} due later")


# ---------------------------------------------------------------------------
# 4. The decision — rules are checked top to bottom; first match wins
# ---------------------------------------------------------------------------
def next_action(c: Contact, now: datetime) -> Action:
    # Gate 1: never contact these people
    if c.do_not_contact or c.reply_class == "unsubscribe":
        return Action("STOP", reason="Do-not-contact / unsubscribe")

    # Gate 2: input problems → a person decides (only matters before anything is sent)
    if c.last_stage_sent is None:
        missing = [f for f in REQUIRED_FIELDS if not str(getattr(c, f) or "").strip()]
        if missing:
            return Action("HOLD", reason="Missing required field(s): " + ", ".join(missing))
        if not c.referrer_on_roster:
            return Action("HOLD", reason="Referrer not found on committee roster (sender/routing unknown)")
        if c.duplicate_of_active:
            return Action("HOLD", reason="Duplicate: contact already in an active sequence")
        if c.invite_type.lower().startswith(("a specific", "specific")):
            gaps = [n for n, v in (("event name", c.event_name), ("role", c.role_requested)) if not str(v or "").strip()]
            if gaps:
                return Action("HOLD", reason="Specific event selected but missing: " + ", ".join(gaps))
        if c.track.lower().startswith("warm") and NO_RELATIONSHIP.search(c.connection_text or ""):
            return Action("HOLD", reason="Warm track conflicts with the connection answer")

    # Gate 3: a human reply changes everything (out-of-office is not a human reply)
    if c.reply_class not in ("none", "out_of_office"):
        if c.reply_class == "question":
            return Action("HUMAN", reason="Contact asked a question")
        if c.reply_class == "reconnect_later":
            return Action("STOP", reason="Reconnection requested — Stage 12 is manual after the period passes")
        if c.reply_class == "decline":
            due = next_business_time(c.reply_at + timedelta(hours=CONFIG["decline_delay_hours"]))
            a = draft("11", due, "Decline confirmation")
            return a if a.kind == "HOLD" or now >= due else Action("WAIT", "11", due, "Decline confirmation window")
        if c.reply_class == "accept":
            if c.meeting_held:
                return draft("7", now, "Post-Intro Thank You (email confirms level of involvement)")
            if c.meeting_booked:
                return Action("WAIT", reason="Meeting booked; Stage 7 after it is held")
            if c.form_submitted:
                if c.last_stage_sent in ("6", "6.5"):
                    if c.last_stage_sent == "6":
                        return timer("6.5", c.last_sent_at, days(CONFIG["booking_followup_days"]), now, "Booking follow-up")
                    return Action("HUMAN", reason="No booking after 6.5 follow-up")
                return draft("6", now, "Form received — book intro meeting")
            if c.last_stage_sent == "4":
                return timer("5", c.last_sent_at, days(CONFIG["form_reminder_days"]), now, "Form reminder")
            if c.last_stage_sent == "5":
                return Action("HUMAN", reason="Form still missing after the one reminder")
            return draft("4", now, "Accepted — request Guest Form")
        return Action("HUMAN", reason=f"Unrecognized reply class '{c.reply_class}'")

    # Gate 4: no reply yet — follow the no-reply path
    t = track_letter(c)
    if c.last_stage_sent is None:
        return draft("1" + t, now, "Initial invitation")
    if c.last_stage_sent in ("1A", "1B"):
        return timer("2" + t, c.last_sent_at, days(CONFIG["followup_days"]), now, "No reply to invitation")
    if c.last_stage_sent in ("2A", "2B"):
        return timer("3", c.last_sent_at, days(CONFIG["breakup_days"]), now, "No reply to follow-up")
    if c.last_stage_sent == "3":
        return Action("STOP", reason="No reply after Stage 3 — sequence complete")
    return Action("HUMAN", reason=f"No rule for last stage {c.last_stage_sent} without a reply")


# ---------------------------------------------------------------------------
# 5. Routing — who goes on To / CC / BCC (fill DEPARTMENTS from the roster sheet)
# ---------------------------------------------------------------------------
ALWAYS_CC = ["Kaylee Goulding", "Sai Saranya Kannan"]
DEPARTMENTS = {   # department: (strategy-core member, [function leads to BCC]) — None = not approved → ROUTING HOLD
    "Marketing & Communications": ("Kaylee Goulding", ["Vy Doan", "Youness Moustahfid"]),  # Kaylee is the ONLY M&C strategy core
    "Finance": ("Youness Moustahfid", []),            # Youness = Finance strategy core; no Finance function leads (Nov 10) → no BCC
    "AI & Tech": ("Akshaya Jonnalagadda", ["Emerson Liu", "Oyunkhand Enkhbayasgalan"]),
    "Alumni": ("Akshaya Jonnalagadda", ["Divya Rawal"]),       # strategy cores cover BOTH of their departments
    "Operations": ("Savleen Kaur", ["Elena Quan", "Alyssa Wang", "Bhumika Choudhary"]),  # leads per Committee List (Nov 14)
    "Administrative Executive": (None, []),                    # Saranya (President): CC Kaylee + Saranya, no BCC
    "Case Competitions & Career": ("Savleen Kaur", ["Angela (Pin-Cheng) Tsao", "Raeann Liu"]),
}


def routing_department(sender: str, roster_department: str | None, *, finance_industry: bool = False,
                       uw_class: str = "", case_comp_or_career: bool = False, override: str | None = None) -> str | None:
    """Which ONE department's routing a sender's email uses (Kaylee, Nov 10).
    Strategy cores who cover two departments route through the department that fits the contact,
    so only that department's function leads are BCC'd. A manual override (Contacts sheet) wins.
      Youness Moustahfid  : Finance if the contact is in a finance industry, else Marketing & Communications
      Akshaya Jonnalagadda: Alumni if the contact is UW Alumni, else AI & Tech
      Savleen Kaur        : Case Competitions & Career if the contact relates to case competitions or
                            careers (judge, mentor, recruiter, career topic), else Operations
    Everyone else routes through their roster department."""
    if override:
        return override
    if sender == "Youness Moustahfid":
        return "Finance" if finance_industry else "Marketing & Communications"
    if sender == "Akshaya Jonnalagadda":
        return "Alumni" if uw_class == "Alumni" else "AI & Tech"
    if sender == "Savleen Kaur":
        return "Case Competitions & Career" if case_comp_or_career else "Operations"
    return roster_department


def recipients(contact_email: str, sender: str, department: str | None) -> dict:
    if department not in DEPARTMENTS:
        return {"to": contact_email, "cc": ALWAYS_CC, "bcc": "ROUTING HOLD", "hold": True}
    core, leads = DEPARTMENTS[department]
    cc = ALWAYS_CC + ([core] if core and core not in ALWAYS_CC and core != sender else [])
    if leads is None:
        return {"to": contact_email, "cc": cc, "bcc": "ROUTING HOLD", "hold": True}
    return {"to": contact_email, "cc": cc, "bcc": [p for p in leads if p != sender], "hold": False}


# ---------------------------------------------------------------------------
# 6. Self-checks (written from the development rules, NOT from the frozen test set)
# ---------------------------------------------------------------------------
def _checks():
    T0 = datetime(2026, 11, 2, 10, 0)  # a Monday
    base = dict(contact_name="Dev Case", contact_email="dev@example.test", track="Warm", job_title="Manager",
                organization="DevCo (fictional)", referrer_name="Vy Doan")
    cases = [
        ("new warm contact → 1B",            Contact(**base), T0, "DRAFT", "1B"),
        ("new cold contact → 1A",            Contact(**{**base, "track": "Cold"}), T0, "DRAFT", "1A"),
        ("missing org → HOLD",               Contact(**{**base, "organization": ""}), T0, "HOLD", None),
        ("1B + 1 day → WAIT",                Contact(**base, last_stage_sent="1B", last_sent_at=T0), T0 + timedelta(days=1), "WAIT", "2B"),
        ("1B + 5 days → 2B",                 Contact(**base, last_stage_sent="1B", last_sent_at=T0), T0 + timedelta(days=5), "DRAFT", "2B"),
        ("2A + 8 days → 3",                  Contact(**{**base, "track": "Cold"}, last_stage_sent="2A", last_sent_at=T0), T0 + timedelta(days=8), "DRAFT", "3"),
        ("after 3 → STOP",                   Contact(**base, last_stage_sent="3", last_sent_at=T0), T0 + timedelta(days=30), "STOP", None),
        ("accept → 4",                       Contact(**base, last_stage_sent="1B", last_sent_at=T0, reply_class="accept", reply_at=T0), T0, "DRAFT", "4"),
        ("4 + 5 days, no form → 5",          Contact(**base, last_stage_sent="4", last_sent_at=T0, reply_class="accept"), T0 + timedelta(days=5), "DRAFT", "5"),
        ("form in → 6 (control pending)",    Contact(**base, last_stage_sent="5", last_sent_at=T0, reply_class="accept", form_submitted=True), T0, "HOLD", "6"),
        ("decline → 11 (control pending)",   Contact(**base, last_stage_sent="1B", last_sent_at=T0, reply_class="decline", reply_at=T0), T0, "HOLD", "11"),
        ("question → HUMAN",                 Contact(**base, last_stage_sent="1B", last_sent_at=T0, reply_class="question", reply_at=T0), T0, "HUMAN", None),
        ("out-of-office keeps timer",        Contact(**base, last_stage_sent="1B", last_sent_at=T0, reply_class="out_of_office", reply_at=T0), T0 + timedelta(days=5), "DRAFT", "2B"),
        ("do-not-contact → STOP",            Contact(**base, do_not_contact=True), T0, "STOP", None),
        ("specific event, no name → HOLD",   Contact(**base, invite_type="A specific event", role_requested="Speaker"), T0, "HOLD", None),
        ("specific event, complete → 1B",    Contact(**base, invite_type="A specific event", event_name="Dev Panel", role_requested="Panelist"), T0, "DRAFT", "1B"),
    ]
    ok = 0
    for name, c, now, kind, stage in cases:
        a = next_action(c, now)
        good = a.kind == kind and (stage is None or a.stage == stage)
        ok += good
        print(("PASS " if good else "FAIL ") + f"{name:34s} → {a}")
    for fin, dept in ((False, "Marketing & Communications"), (True, "Finance")):
        d = routing_department("Youness Moustahfid", "Finance", finance_industry=fin)
        good = d == dept
        ok += good; print(("PASS " if good else "FAIL ") + f"routing: Youness, finance contact={fin} → {d}")
    extra = [
        (routing_department("Akshaya Jonnalagadda", "AI & Tech", uw_class="Alumni"), "Alumni", "Akshaya + alumni contact → Alumni"),
        (routing_department("Akshaya Jonnalagadda", "AI & Tech", uw_class="Local Professional"), "AI & Tech", "Akshaya + non-alumni → AI & Tech"),
        (routing_department("Savleen Kaur", "Operations", case_comp_or_career=True), "Case Competitions & Career", "Savleen + case-comp/career contact"),
        (routing_department("Savleen Kaur", "Operations"), "Operations", "Savleen + other contact → Operations"),
        (recipients("x@example.test", "Akshaya Jonnalagadda", "Alumni")["bcc"], ["Divya Rawal"], "Akshaya via Alumni → BCC Divya only"),
        (recipients("x@example.test", "Youness Moustahfid", "Finance")["bcc"], [], "Youness via Finance → no BCC (no Finance leads)"),
    ]
    for got, want, name in extra:
        good = got == want; ok += good; print(("PASS " if good else "FAIL ") + f"routing: {name}")
    r = recipients("x@example.test", "Youness Moustahfid", "Marketing & Communications")
    good = r["cc"] == ALWAYS_CC and r["bcc"] == ["Vy Doan"]
    ok += good; print(("PASS " if good else "FAIL ") + "routing: Youness non-finance → CC Kaylee+Saranya, BCC Vy Doan")
    r = recipients("x@example.test", "Emerson Liu", "AI & Tech")
    good = r["cc"] == ALWAYS_CC + ["Akshaya Jonnalagadda"] and r["bcc"] == ["Oyunkhand Enkhbayasgalan"]
    ok += good; print(("PASS " if good else "FAIL ") + "routing: AI & Tech sender Emerson Liu")
    print(f"\n{ok}/{len(cases) + 10} checks passed")
    return ok == len(cases) + 10


def _demo():
    """What judges see: 4 'days' pass in 20 seconds; a reply skips straight to Stage 4."""
    CONFIG["demo_mode"] = True
    t0 = datetime(2026, 12, 5, 10, 0, 0)
    c = Contact(contact_name="Demo Contact", contact_email="demo@example.test", track="Warm", job_title="Brand Manager",
                organization="Demo Co (fictional)", referrer_name="Kaylee Goulding")
    print("t+0s  ", next_action(c, t0))
    c.last_stage_sent, c.last_sent_at = "1B", t0
    print("t+10s ", next_action(c, t0 + timedelta(seconds=10)))
    print("t+20s ", next_action(c, t0 + timedelta(seconds=20)))
    c.last_stage_sent, c.last_sent_at = "2B", t0 + timedelta(seconds=20)
    c.reply_class, c.reply_at = "accept", t0 + timedelta(seconds=35)
    print("t+35s ", next_action(c, t0 + timedelta(seconds=35)), "(demo contact replied)")


if __name__ == "__main__":
    if "--demo" in sys.argv:
        _demo()
    else:
        sys.exit(0 if _checks() else 1)
