# SMC Email Sequencer

An officer answers a 3-minute form. Fourteen possible emails come back, written in a person's own hand-typed voice and saved as **drafts** in the club's mailbox. Nothing is sent until an officer presses Send.

Built for the University of Washington **Specialty Master's Club (SMC)** by Kaylee Goulding, with Sai Saranya Kannan (SMC President). It started as the BUS AN 517 final project (Team 9: Kaylee, Saranya, Simon, Sydney, Christina and Taro); the frozen class version and its evaluation are kept below.

**Live site:** [Officer Portal](https://kayleeag.github.io/smc-email-sequencer/) · [Guest Journey demo](https://kayleeag.github.io/smc-email-sequencer/demo.html) · [Voice Studio](https://kayleeag.github.io/smc-email-sequencer/voice-studio.html)

## What makes it different

| | |
|---|---|
| **People write, code assembles** | Every sentence comes from a template a person hand-typed (Saranya's 14 stages, timed at 3 to 9 minutes each). The code only fills in the pieces she highlighted. No model writes the body, so the voice can't drift. |
| **Every word is traceable** | Each variable piece is tied to one of Saranya's highlight colors and to the exact form question that supplied it. The Guest Journey demo shows them in color. |
| **Nobody can send early** | Drafts are saved with the To line blank. The reviewing officer, who already has the guest's email from the intake form, adds it only after reading the draft. |
| **Holds instead of guesses** | A missing answer, an officer not on the roster, or an answer containing a link, money or instruction-like text puts the contact on HOLD for a person. It is never copied into an email. |
| **Any officer's voice** | The Voice Studio lets each officer hand-type their own version of any stage. Stages they skip keep using Saranya's wording. |
| **Any inbox, by changing marked lines** | `config.py` marks every account-specific line with `# <-- CHANGE`. The public demo writes to a demo Gmail; SMC's live drafts go to Outlook through Microsoft Graph with permission to write drafts but not to send. |

## How it works

```
Officer Intake (Microsoft Form)  ──►  SQLite intake database  ──►  next stage (frozen ML-project rules)
                                            ▲                              │
Guest availability survey (website) ────────┘                              ▼
                                                   hand-typed template + inputs + input guard
                                                                           │
                                                Gmail draft (demo)  or  Outlook draft (SMC)  ──►  officer reviews, presses Send
```

| Stage group | Stages | Inputs come from |
|---|---|---|
| Pre-guest | 1A/1B invitation, 2A/2B follow-up, 3 breakup, 4 form request, 5 reminder, 11 decline, 12 reconnection | Officer Intake form |
| Post-guest | 6 booking intro, 7 thank-you, 8 logistics, 9 reminder, 10 post-event | Guest availability survey + event facts an officer records |

Warm and cold tracks are mutually exclusive: the referring officer's answer decides 1B/2B or 1A/2A.

## Quick start

Python 3.10 or newer; standard library only (add `openpyxl` to read `.xlsx` exports directly).

```
python -m smc_sequencer example            # load 4 synthetic contacts (one is a red-team case, one an unknown officer)
python -m smc_sequencer contacts           # everyone in the database and their next step
python -m smc_sequencer preview 1 1B       # print a draft, or the reason it is on HOLD
python -m smc_sequencer demo               # build output/guest_journey.html
python -m smc_sequencer check              # 11 self-tests
```

Real responses: in Microsoft Forms, open **Responses > Open in Excel**, save the file, then

```
python -m smc_sequencer import-intake "SMC Officer Intake.xlsx"
python -m smc_sequencer import-survey "SMC Guest Availability and Logistics.xlsx"
python -m smc_sequencer event 1 --event-title "Case Competition 101" --event-date "Jan 29, 2027" --event-time "4:00pm to 5:30pm" --event-location "PCAR 190" --agenda "Welcome|Strategies (led by you)|Q&A"
python -m smc_sequencer draft 1            # saves the next stage as a draft after you confirm
```

## Switching inboxes

Open `smc_sequencer/config.py` and change only the lines marked `# <-- CHANGE`.

**Another Gmail account (demo):** set `GMAIL_ADDRESS`, turn on 2-Step Verification for that account, create an app password at myaccount.google.com/apppasswords, and store it outside the code: `setx GMAIL_APP_PASSWORD "abcdabcdabcdabcd"` (Windows) or `export GMAIL_APP_PASSWORD=...` (Mac/Linux). Demo mode refuses any recipient that isn't `@example.test`.

**No mailbox connection allowed:** `python -m smc_sequencer draft 1 --backend eml` writes an unsent `.eml` file to `output/drafts/`. Double-click it to open it in Outlook as a new message and save it to Drafts.

**SMC's Outlook (live):** an SMC admin registers an app in Microsoft Entra ID (allow public client flows, delegated permission **Mail.ReadWrite** only), then set `DRAFT_BACKEND = "outlook"`, `OUTLOOK_ACCOUNT` and `OUTLOOK_CLIENT_ID`, and save the officer list as `database/officer_emails.csv` (columns `Name`, `UW Email`; ignored by git, so addresses never reach GitHub). The first `draft` run prints a sign-in code for microsoft.com/devicelogin; the token is cached in your home folder, never in the repo.

## Files

| Path | What it is |
|---|---|
| `smc_sequencer/config.py` | Every account-specific setting, marked `# <-- CHANGE` |
| `smc_sequencer/voices/saranya.json` | Saranya's 14 hand-typed stages; `{placeholders}` are her highlighted inputs |
| `smc_sequencer/voices/kaylee.json` | Kaylee's voice: empty until she finishes her hand-typed drafts in the Voice Studio |
| `smc_sequencer/inputs.py` | The input catalog: color, form question, example and stages for every input |
| `smc_sequencer/engine.py` | Template + inputs → draft (text, HTML, color-annotated), or HOLD |
| `smc_sequencer/guard.py` | Holds answers that contain links, emails, money, instructions or hidden characters |
| `smc_sequencer/db.py`, `database/schema.sql` | SQLite intake database and Microsoft Forms import ([data dictionary](database/DATA_DICTIONARY.md)) |
| `smc_sequencer/drafts.py` | Draft savers: Gmail (IMAP), Outlook (Graph) or `.eml` files. No sending code. |
| `smc_sequencer/demo.py`, `journey.html` | Builds the Guest Journey demo page |
| `smc_sequencer/stages.py` | Next stage, using the frozen rules in `ml_project/pipeline/stage_logic.py` |
| `docs/` | The Officer Portal website (GitHub Pages): intake, guest survey, Voice Studio, demo |
| `examples/` | Synthetic Microsoft Forms exports for the demo |
| `tests/` | Self-tests (`python -m smc_sequencer check`) |
| `ml_project/` | The frozen ML final project (v1): pipeline, sealed-test results, grading sheets ([details](ml_project/README.md)) |

## ML final project: evaluation (v1, frozen)

**What we measured:** whether the system takes the right action (draft, hold, wait, or stop), routes CC and BCC to the right officers, sounds like Saranya (1-10), gets every detail right, needs a major rewrite, and how long a member takes to review and fix a draft.

**How we tested it:**
- Three separate sets: 13 training cases (tuned on, AI-created stage templates), 45 validation cases (checked progress, Saranya's hand-typed templates), and 27 sealed test cases written by a separate model after the code was locked with a password, then run once.
- Baselines: B0 is the old hand-typed process (Saranya: 9 minutes for a cold invite, 8 for a warm one, 18 with two follow-ups). B1 is one generic AI prompt given the same contact details.
- Drafts were graded blind by four teammates (35 grades; 8 emails graded twice).

**Results (sealed test, 27 contacts):**

| Measure | Our system | B1 - one AI prompt |
|---|---|---|
| Right action | 27 of 27 | 19 of 27 |
| CC and BCC to the right officers | 23 of 23 | 0 of 23 |
| Voice match (1-10) | 8.1 | 6.4 |
| Details accurate | 81% | 63% |
| Needed a major rewrite | 0% | 31% |
| Minutes to review and fix | 2.1 | 4.7 |

Send or don't send, from the run logs (23 contacts should get a draft, 4 should not):

| | Should draft (23) | Should not draft (4) |
|---|---|---|
| Our system | drafted 23 | drafted 0 (2 held, 1 waited, 1 stopped) |
| B1 | drafted 22, held 1 | drafted 3 |

The voice gap is statistically significant (permutation test, p ≈ 0.005). The other human scores show direction: graders often disagreed (voice within 2 points on 1 of 8 shared emails). B1 was re-run once with a higher length limit after its first run was cut off; our system was not re-run.

**Cost:** about $2.51 per invitation by hand vs. $0.63 with the system (8.5 vs. 2.1 minutes at a Washington minimum-wage rate of $17.73/hr), plus about $0.002 of Claude per draft.

## Where it fails

| Failure | Example | Who catches it |
|---|---|---|
| Out-of-office reply | An auto-reply looks like no reply, so a follow-up is drafted while the guest is away | The member reviewing the draft |
| A detail is off | Only 81% of sealed-test drafts had every detail right | The member, who checks every detail |
| No promise check | The checker blocks links and money but has no rule for promises Claude might add | The member reviewing the draft |
| Graders disagreed | Voice scores within 2 points on only 1 of 8 double-graded emails | Read human scores as direction, not precision |

Next steps from v1: teach the rules to recognize out-of-office replies, and collect a hand-typed template from every member so each email sounds like the member who sends it. v2 (above) adds the second one: the Voice Studio.
