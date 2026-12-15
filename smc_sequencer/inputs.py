"""The input catalog: every piece of an email that changes from guest to guest.

Each entry is one highlight color from Saranya's `Hand-Typed Email Drafts` (or a word Kaylee
marked as an input on 2026-12-14), where its value comes from, and which form question asks it.
This one table drives the database columns, the template placeholders, the color-coded demo
and the Voice Studio palette, so they can never drift apart.
"""
from __future__ import annotations

# Saranya's highlight colors (hex as they appear in the Google Doc)
COLORS = {
    "purple": "#B4A7D6", "blue": "#0000FF", "light_yellow": "#FFE599", "orange": "#FF9900",
    "pink": "#EAD1DC", "light_blue": "#6FA8DC", "red": "#CC0000", "green": "#B6D7A8",
    "dark_blue": "#3D85C6", "link": "#1A7F37", "derived": "#9AA0A6",
}

# key: (label, color, source, question / rule, Saranya's example, stages)
#   source = officer_intake (MS Form "SMC Officer Intake"), guest_survey (MS Form on the website),
#            officer_event (entered by an officer after the guest says yes), roster, auto, derived, code
CATALOG: dict[str, tuple[str, str, str, str, str, str]] = {
    "officer_name":        ("Officer (sender)", "pink", "officer_intake", "Q1 Your name", "Sai Saranya Kannan", "all"),
    "contact_full_name":   ("Contact's full name", "purple", "officer_intake", "Q2 Contact's full name", "Tejash Patel", "all"),
    "contact_first_name":  ("Contact's first name", "purple", "derived", "First word of the full name; always used in the greeting", "Tejash", "all"),
    "contact_email":       ("Contact's email", "purple", "officer_intake", "Q3 Contact's email", "avery.sample@example.test", "all (To line)"),
    "track":               ("Warm / cold", "derived", "officer_intake", "Q4 Do you know this contact personally?", "Warm", "1A/1B, 2A/2B"),
    "invite_type":         ("General or specific event", "light_blue", "officer_intake", "Q5 What are you inviting them to?", "A specific event", "1A-2B"),
    "program_name":        ("Larger event or program", "light_blue", "officer_intake", "Q6 What is the larger event or program?", "a day-long hackathon", "1B, 10"),
    "program_timing":      ("When the program is", "red", "officer_intake", "Q7 When is it?", "February", "1B, 10"),
    "program_part":        ("Part the guest helps with", "light_blue", "officer_intake", "Q8 Which part of it is this guest helping with?", "a case competition", "1B"),
    "session_type":        ("Kind of session", "light_blue", "officer_intake", "Q9 What kind of session?", "workshop", "1B, 2B, 6-10"),
    "session_timing":      ("When the session is", "red", "officer_intake", "Q10 When is the session?", "the last week of November", "1B, 2B"),
    "role":                ("Role we're asking for", "green", "officer_intake", "Q11 What role would you like them to play?", "leading this case competition workshop", "1B, 6, 7, 9, 10"),
    "time_commitment":     ("Time commitment", "red", "officer_intake", "Q12 About how long would it take them?", "90 mins", "2B"),
    "topics":              ("What they'd share", "light_blue", "officer_intake", "Q13 What would you like them to share?", "winning strategies, expectations of judges", "1B"),
    "sender_first_name":   ("Sender's first name", "light_yellow", "roster", "From the officer's name", "Saranya", "1A, 1B"),
    "sender_intro_role":   ("Sender's SMC role", "orange", "roster", "From the officer's name", "President", "1A, 1B"),
    "signoff":             ("Signoff block", "pink", "roster", "From the officer's name", "Sai Saranya Kannan / UW - MSBA'27 / President / Specialty Master's Club (SMC)", "all"),
    "pleasantry":          ("Opening pleasantry", "blue", "auto", "The voice's own line for each stage", "Hope this email finds you well!", "1A-10, 12"),
    "intro_meeting_people":("Who is in the intro meeting", "light_blue", "officer_event", "Officer: who joins the intro meeting", "you, Kaylee and me", "6, 7"),
    "meeting_window":      ("When to offer meeting times", "red", "officer_event", "Officer: when should the guest offer times?", "next week", "6"),
    "event_title":         ("Official event title", "light_blue", "officer_event", "Officer (after the guest survey)", "Case Competition 101", "8"),
    "event_date":          ("Event date", "light_blue", "officer_event", "Officer (after the guest survey)", "Nov 23, 2026", "8, 9"),
    "event_time":          ("Event time", "light_blue", "officer_event", "Officer (after the guest survey)", "4:00pm to 5:30pm", "8, 9"),
    "event_location":      ("Event location", "light_blue", "officer_event", "Officer (after the guest survey)", "PCAR 190, 4277 E Stevens Way NE, Seattle, WA 98195", "8, 9"),
    "agenda":              ("Agenda", "red", "officer_event", "Officer: one item per line", "Welcome and a quick introduction to SMC | Winning strategies for case competitions (led by you) | What judges expect | Q&A", "8"),
    "recap":               ("Post-event recap", "dark_blue", "officer_event", "Officer, after the event", "Your session gave our students a better idea of how to approach a case competition", "10"),
    "guest_invitation_link": ("SMC Guest Invitation link", "link", "code", "Inserted by code from config.LINKS", "SMC Guest Invitation", "1A-5"),
    "availability_link":   ("SMC Guest Availability link", "link", "code", "Inserted by code from config.LINKS", "SMC Guest Availability", "6, 8"),
}

# Placeholders the engine works out from the answers above (shown in grey in the demo)
DERIVED = {
    "session_name": "program_part without its article + session_type, e.g. 'case competition workshop'",
    "session_title": "session_name in Title Case, for subjects",
    "program_short": "last word of program_name, e.g. 'hackathon'",
    "program_part_cap": "program_part with a capital first letter",
    "program_part_plural": "program_part made plural, e.g. 'case competitions'",
    "program_quarter_clause": "', in the winter quarter' when program_timing names a month",
    "role_the": "role with 'this' -> 'the'", "role_it": "role up to 'this' + 'it'",
    "role_verb": "first word of role, e.g. 'leading'", "role_verb_base": "'lead'",
    "intro_meeting_others": "intro_meeting_people without 'you, '",
    "reason_general": "the voice's general reason phrase", "reason_followup_cold": "", "reason_followup_warm": "",
}

# Which stage needs which inputs before it may be drafted (missing -> HOLD for a person)
REQUIRED = {
    "1A": ["contact_first_name", "contact_email"],
    "1B": ["contact_first_name", "contact_email"],
    "1B:event": ["program_name", "program_timing", "program_part", "session_type", "session_timing", "role", "topics"],
    "2A": ["contact_first_name", "contact_email"],
    "2B": ["contact_first_name", "contact_email"],
    "2B:event": ["program_part", "session_type", "session_timing", "time_commitment"],
    "3": ["contact_first_name"], "4": ["contact_first_name"], "5": ["contact_first_name"],
    "6": ["contact_first_name", "session_type", "role", "intro_meeting_people", "meeting_window"],
    "7": ["contact_first_name", "role", "intro_meeting_people"],
    "8": ["contact_first_name", "session_type", "event_title", "event_date", "event_time", "event_location", "agenda"],
    "9": ["contact_first_name", "program_part", "session_type", "role", "event_date", "event_time", "event_location"],
    "10": ["contact_first_name", "role", "session_type", "recap", "program_name", "program_timing"],
    "11": ["contact_first_name"], "12": ["contact_first_name"],
}

STAGES = ["1A", "1B", "2A", "2B", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"]
PRE_GUEST = ["1A", "1B", "2A", "2B", "3", "4", "5", "11", "12"]
POST_GUEST = ["6", "7", "8", "9", "10"]
