-- SMC Email Sequencer: intake database (SQLite)
-- One row per person in `contacts`; every form answer is kept with its raw export row,
-- so nothing a person typed is ever overwritten. See database/DATA_DICTIONARY.md.

PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS officers (
    full_name     TEXT PRIMARY KEY,
    first_name    TEXT NOT NULL,
    program       TEXT NOT NULL,          -- MSBA, MSIS, MSCM, ...
    position      TEXT NOT NULL,          -- signoff line, e.g. "President"
    department    TEXT NOT NULL,          -- routing department
    voice         TEXT NOT NULL DEFAULT 'saranya'  -- template set: smc_sequencer/templates/<voice>.json
);

CREATE TABLE IF NOT EXISTS contacts (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    first_name       TEXT NOT NULL,       -- always used in the greeting
    last_name        TEXT NOT NULL DEFAULT '',
    full_name        TEXT NOT NULL,
    email            TEXT NOT NULL UNIQUE COLLATE NOCASE,   -- normalized (trimmed, lower case): the match key
    track            TEXT NOT NULL CHECK (track IN ('Warm', 'Cold')),
    referrer         TEXT NOT NULL REFERENCES officers(full_name),
    is_synthetic     INTEGER NOT NULL DEFAULT 0,             -- 1 = demo/test contact (@example.test)
    do_not_contact   INTEGER NOT NULL DEFAULT 0,
    last_stage_sent  TEXT,                -- set by a person after they press Send
    last_sent_at     TEXT,                -- ISO timestamp
    reply_class      TEXT NOT NULL DEFAULT 'none',  -- none|accept|decline|question|reconnect_later|out_of_office|unsubscribe
    reply_at         TEXT,
    form_submitted   INTEGER NOT NULL DEFAULT 0,
    created_at       TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Officer Intake (Microsoft Form "SMC Officer Intake - Invite a Professional Guest")
CREATE TABLE IF NOT EXISTS pre_guest_intake (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id       INTEGER NOT NULL REFERENCES contacts(id),
    submitted_at     TEXT,
    officer_name     TEXT NOT NULL,       -- Q1
    invite_type      TEXT NOT NULL,       -- Q5  'General involvement with SMC' | 'A specific event'
    program_name     TEXT,                -- Q6  light blue   "a day-long hackathon"
    program_timing   TEXT,                -- Q7  red          "February"
    program_part     TEXT,                -- Q8  light blue   "a case competition"
    session_type     TEXT,                -- Q9  light blue   "workshop"
    session_timing   TEXT,                -- Q10 red          "the last week of November"
    role             TEXT,                -- Q11 green        "leading this case competition workshop"
    time_commitment  TEXT,                -- Q12 red          "90 mins"
    topics           TEXT,                -- Q13 light blue   "winning strategies, expectations of judges"
    raw_json         TEXT NOT NULL        -- the untouched export row
);

-- Guest survey (Microsoft Form "SMC Guest Availability and Logistics", on the SMC website)
CREATE TABLE IF NOT EXISTS guest_survey (
    id                   INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id           INTEGER REFERENCES contacts(id),   -- matched by email; NULL = needs review
    submitted_at         TEXT,
    full_name            TEXT,
    email                TEXT,
    promo_name_title     TEXT,
    intro_meeting_times  TEXT,
    session_times        TEXT,
    attendance_mode      TEXT,
    agenda_notes         TEXT,
    needs                TEXT,
    raw_json             TEXT NOT NULL
);

-- Facts SMC decides after the guest says yes (Stages 6-10)
CREATE TABLE IF NOT EXISTS events (
    contact_id            INTEGER PRIMARY KEY REFERENCES contacts(id),
    intro_meeting_people  TEXT,   -- light blue  "you, Kaylee and me"
    meeting_window        TEXT,   -- red         "next week"
    event_title           TEXT,   -- light blue  "Case Competition 101"
    event_date            TEXT,
    event_time            TEXT,
    event_location        TEXT,
    agenda                TEXT,   -- one item per line
    recap                 TEXT,   -- dark blue, after the event
    updated_at            TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Intake rows that could not become a contact (unknown officer, no email): a person reviews them
CREATE TABLE IF NOT EXISTS intake_holds (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    reason      TEXT NOT NULL,
    raw_json    TEXT NOT NULL,
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

-- Every draft the engine produced (or the HOLD it raised instead)
CREATE TABLE IF NOT EXISTS drafts (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    contact_id    INTEGER NOT NULL REFERENCES contacts(id),
    stage         TEXT NOT NULL,
    status        TEXT NOT NULL CHECK (status IN ('DRAFTED', 'HOLD', 'SAVED')),
    voice         TEXT,
    subject       TEXT,
    body_text     TEXT,
    body_html     TEXT,
    to_addr       TEXT,
    cc            TEXT,
    bcc           TEXT,
    backend       TEXT,             -- gmail | outlook | none
    backend_ref   TEXT,             -- Graph message id or IMAP note
    hold_reason   TEXT,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

-- The inputs a stage can use, flattened: what the template engine reads
CREATE VIEW IF NOT EXISTS contact_inputs AS
SELECT c.id AS contact_id, c.first_name AS contact_first_name, c.last_name AS contact_last_name,
       c.full_name AS contact_full_name, c.email AS contact_email, c.track, c.referrer AS officer_name,
       i.invite_type, i.program_name, i.program_timing, i.program_part, i.session_type, i.session_timing,
       i.role, i.time_commitment, i.topics,
       e.intro_meeting_people, e.meeting_window, e.event_title, e.event_date, e.event_time,
       e.event_location, e.agenda, e.recap
FROM contacts c
LEFT JOIN pre_guest_intake i ON i.id = (SELECT MAX(id) FROM pre_guest_intake WHERE contact_id = c.id)
LEFT JOIN events e ON e.contact_id = c.id;
