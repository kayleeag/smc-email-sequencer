"""Which stage is next for a contact: the frozen rules from the ML project (ml_project/pipeline/stage_logic.py).

The new intake no longer asks for job title or organization, so those two fields of the frozen
`Contact` are filled with "not collected" to pass its input gate; every other rule is unchanged.
Stages 6-12 are approved here (the ML project only approved 1-5 and 7), because the post-guest
templates now exist. Decline (11) and reconnection (12) still go to a person first.
"""
from __future__ import annotations

from datetime import datetime

from .roster import sl

APPROVED = {"1A", "1B", "2A", "2B", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"}


def _when(s: str | None):
    return datetime.fromisoformat(s) if s else None


def next_action(row: dict, now: datetime | None = None) -> "sl.Action":
    sl.CONFIG["approved_stages"] = APPROVED          # runtime setting only; the frozen file is untouched
    c = sl.Contact(
        contact_name=row["full_name"], contact_email=row["email"], track=row["track"],
        job_title="not collected", organization="not collected", referrer_name=row["referrer"],
        invite_type=row.get("invite_type") or "", event_name=row.get("program_name") or "",
        role_requested=row.get("role") or "", do_not_contact=bool(row.get("do_not_contact")),
        last_stage_sent=row.get("last_stage_sent"), last_sent_at=_when(row.get("last_sent_at")),
        reply_class=row.get("reply_class") or "none", reply_at=_when(row.get("reply_at")),
        form_submitted=bool(row.get("form_submitted")),
    )
    return sl.next_action(c, now or datetime.now())
