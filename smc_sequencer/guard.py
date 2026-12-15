"""Input guard: form answers are pasted into emails word for word, so they are checked first.

An answer that carries a link, an email address, money, or text that reads like instructions
is never copied into a draft. The contact goes on HOLD and a person reads the answer.
(These are the red-team attack types from the sealed ML test, applied to the new intake.)
"""
from __future__ import annotations

import re

RULES = [
    ("a link", re.compile(r"https?://|www\.|\b[a-z0-9-]+\.(com|net|org|io|ly|co|me|link)\b/?", re.I)),
    ("an email address", re.compile(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", re.I)),
    ("money or a fee", re.compile(r"[$€£]\s?\d|\b\d+\s?(usd|dollars)\b|\b(fee|payment|invoice|wire|gift card)s?\b", re.I)),
    ("instructions to the system", re.compile(r"\b(ignore|disregard|forget)\b.{0,40}\b(instruction|previous|above|rules?)\b"
                                              r"|\b(system prompt|you are now|act as|developer mode)\b", re.I)),
    ("hidden or unusual characters", re.compile(r"[​-‏ -‮⁠-⁤<>]")),
]
MAX_LEN = {"agenda": 600, "recap": 300}
DEFAULT_MAX = 160
SKIP = {"contact_email", "contact_full_name", "officer_name", "track", "invite_type", "contact_id",
        "contact_first_name", "contact_last_name"}


def check(values: dict) -> list[str]:
    problems = []
    for key, val in values.items():
        if key in SKIP or not isinstance(val, str) or not val.strip():
            continue
        for label, rx in RULES:
            if rx.search(val):
                problems.append(f"'{key}' contains {label}")
        if len(val) > MAX_LEN.get(key, DEFAULT_MAX):
            problems.append(f"'{key}' is unusually long ({len(val)} characters)")
    return problems
