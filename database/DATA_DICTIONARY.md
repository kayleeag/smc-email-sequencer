# Intake database: data dictionary

SQLite file `database/smc_intake.db` (not committed; built from `schema.sql`). This is the shared contract for the SMC AI team: every input an email can use, where it comes from, and which stages use it. The same table drives the templates, the demo colors and the Voice Studio (`smc_sequencer/inputs.py`).

## Tables

| Table | One row per | Filled by |
|---|---|---|
| `officers` | SMC officer | The roster in `roster.py` |
| `contacts` | Guest (unique, normalized email) | Officer Intake import; first and last name split from the full name |
| `pre_guest_intake` | Officer Intake response (raw row kept in `raw_json`) | `import-intake` |
| `intake_holds` | Response that couldn't become a contact (unknown officer, bad email) | `import-intake` |
| `guest_survey` | Guest availability response, matched to a contact by email | `import-survey` |
| `events` | Contact's event facts for Stages 6-10 | `event` command |
| `drafts` | Draft saved, or HOLD raised | `draft` command |
| `contact_inputs` (view) | Contact, flattened: what the template engine reads | — |

## Rules

- The contact's **email is the match key** (trimmed, lower case). A second intake for the same email updates the contact and adds a new intake row; nothing is overwritten.
- The **first name** is the first word of the full name after removing Dr./Mr./Ms./Mrs./Mx./Prof.; it is always the name in the greeting.
- Synthetic contacts use `@example.test` and are flagged `is_synthetic = 1`. Never mix them with real contacts in reports.
- `raw_json` is the untouched Microsoft Forms export row, so any parsing change can be re-run from the source.

## Inputs

| Key | Meaning | Saranya's highlight | Source | Example | Stages |
|---|---|---|---|---|---|
| `officer_name` | Officer (sender) | pink | Officer Intake form: Q1 Your name | Sai Saranya Kannan | all |
| `contact_full_name` | Contact's full name | purple | Officer Intake form: Q2 Contact's full name | Tejash Patel | all |
| `contact_first_name` | Contact's first name | purple | Worked out: First word of the full name; always used in the greeting | Tejash | all |
| `contact_email` | Contact's email | purple | Officer Intake form: Q3 Contact's email | avery.sample@example.test | all (To line) |
| `track` | Warm / cold | derived | Officer Intake form: Q4 Do you know this contact personally? | Warm | 1A/1B, 2A/2B |
| `invite_type` | General or specific event | light blue | Officer Intake form: Q5 What are you inviting them to? | A specific event | 1A-2B |
| `program_name` | Larger event or program | light blue | Officer Intake form: Q6 What is the larger event or program? | a day-long hackathon | 1B, 10 |
| `program_timing` | When the program is | red | Officer Intake form: Q7 When is it? | February | 1B, 10 |
| `program_part` | Part the guest helps with | light blue | Officer Intake form: Q8 Which part of it is this guest helping with? | a case competition | 1B |
| `session_type` | Kind of session | light blue | Officer Intake form: Q9 What kind of session? | workshop | 1B, 2B, 6-10 |
| `session_timing` | When the session is | red | Officer Intake form: Q10 When is the session? | the last week of November | 1B, 2B |
| `role` | Role we're asking for | green | Officer Intake form: Q11 What role would you like them to play? | leading this case competition workshop | 1B, 6, 7, 9, 10 |
| `time_commitment` | Time commitment | red | Officer Intake form: Q12 About how long would it take them? | 90 mins | 2B |
| `topics` | What they'd share | light blue | Officer Intake form: Q13 What would you like them to share? | winning strategies, expectations of judges | 1B |
| `sender_first_name` | Sender's first name | light yellow | Roster: From the officer's name | Saranya | 1A, 1B |
| `sender_intro_role` | Sender's SMC role | orange | Roster: From the officer's name | President | 1A, 1B |
| `signoff` | Signoff block | pink | Roster: From the officer's name | Sai Saranya Kannan / UW - MSBA'27 / President / Specialty Master's Club (SMC) | all |
| `pleasantry` | Opening pleasantry | blue | Voice template: The voice's own line for each stage | Hope this email finds you well! | 1A-10, 12 |
| `intro_meeting_people` | Who is in the intro meeting | light blue | Officer (event facts): Officer: who joins the intro meeting | you, Kaylee and me | 6, 7 |
| `meeting_window` | When to offer meeting times | red | Officer (event facts): Officer: when should the guest offer times? | next week | 6 |
| `event_title` | Official event title | light blue | Officer (event facts): Officer (after the guest survey) | Case Competition 101 | 8 |
| `event_date` | Event date | light blue | Officer (event facts): Officer (after the guest survey) | Nov 23, 2026 | 8, 9 |
| `event_time` | Event time | light blue | Officer (event facts): Officer (after the guest survey) | 4:00pm to 5:30pm | 8, 9 |
| `event_location` | Event location | light blue | Officer (event facts): Officer (after the guest survey) | PCAR 190, 4277 E Stevens Way NE, Seattle, WA 98195 | 8, 9 |
| `agenda` | Agenda | red | Officer (event facts): Officer: one item per line | Welcome and a quick introduction to SMC | Winning strategies for case competitions (led by you) | What judges expect | Q&A | 8 |
| `recap` | Post-event recap | dark blue | Officer (event facts): Officer, after the event | Your session gave our students a better idea of how to approach a case competition | 10 |
| `guest_invitation_link` | SMC Guest Invitation link | link | Code (config.LINKS): Inserted by code from config.LINKS | SMC Guest Invitation | 1A-5 |
| `availability_link` | SMC Guest Availability link | link | Code (config.LINKS): Inserted by code from config.LINKS | SMC Guest Availability | 6, 8 |

Grammar helpers worked out by the engine (not stored): `session_name`, `session_title`, `program_short`, `program_part_cap`, `program_part_plural`, `program_quarter_clause`, `role_the`, `role_it`, `role_verb`, `role_verb_base`, `intro_meeting_others`, `reason_general`, `reason_followup_cold`, `reason_followup_warm`.
