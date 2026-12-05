# How to run the SMC Email Sequencer pipeline

Everything runs from this `Pipeline` folder on your laptop. The script **cannot send email**: it has no sending code. It only creates drafts.

## One-time setup (about 20 minutes, do it before the night-before check)

1. **Python.** Open PowerShell and type `py --version`. If you see `Python 3.10` or newer, skip ahead. If not, install it from python.org and tick **"Add python.exe to PATH"** on the first screen.
2. **openpyxl** (only for copying results into the tracker): `py -m pip install openpyxl`. Spell it exactly; it ends in **xl**.
3. **Demo Gmail account: app password** (about 3 minutes):
   1. In a browser signed in to the **demo** account, go to `myaccount.google.com/apppasswords`. (If it says the setting isn't available, 2-Step Verification isn't on yet: Security → 2-Step Verification.)
   2. Google may ask for the demo account's password again. That's the one you share with the team.
   3. In the "App name" box type `SMC pipeline`. This is only a label so you recognize it later.
   4. Click **Create**. Google shows a 16-letter code in a yellow box, once. Copy it into a note on your PC only.
   5. Click Done. When `py run_pipeline.py gmail` (or `final`) asks for the "App password", paste that 16-letter code.
   - The shared team password does **not** work for the script, and the app password can't be used to log in on a website. Keep it to yourself; delete it on the same page after Demo Day.
   - Optional: put the demo address in `DEMO_GMAIL_ADDRESS = ""` at the top of `run_pipeline.py` **before** you freeze the code.
4. **Claude API key** (needed so Claude writes the personal parts and the final test cases):
   - Make the account at console.anthropic.com with **your personal email, not the demo email**. Anyone with the demo password could otherwise sign in, see the key and spend your credit.
   - Add a small amount of credit and set a monthly **spend limit** in the console's billing settings, so a mistake can't cost much.
   - Create a key named `SMC pipeline`. In PowerShell: `setx ANTHROPIC_API_KEY "paste-key-here"`, then **close and reopen** PowerShell. Never paste the key into a chat, doc or the code.
   - Without a key, the script still runs in **template mode** (Saranya's hand-typed wording, no Claude parts), which is enough to practice.

## Every time

**First, go to this folder** (do this every time you open PowerShell; otherwise you get "can't open file ... system32\run_pipeline.py"). Copy, paste, press Enter:

```
cd "D:\KG\10 Academia\Autumn Quarter 2026\ML BUS AN 517\06 Working\Final Project\ML Project Working Files\Pipeline"
```

The prompt should now end in `...\Pipeline>`. Then:

| Step | Command | What happens |
|---|---|---|
| 1 | `py run_pipeline.py check` | 26 rule checks plus a check that the form link opens. You should see `26/26 checks passed` and `Link check: OK`. |
| 2 | `py run_pipeline.py run` | Builds all 45 cases. Prints one line per case and writes the `output` folder. |
| 3 | open `output\preview.html` | Every draft, with its To/CC/BCC, in your browser. **Look at it** (checklist below). |
| 4 | `py run_pipeline.py gmail` | Asks for the app password, then puts the 28 drafts in the demo account's Drafts folder. A second run skips drafts that are already there. |
| 5 | `py run_pipeline.py b1` | Runs the B1 baseline (needs the API key). Then fill in the blank Action cells in `output\b1_run_log.csv`. |
| 6 | `py run_pipeline.py tracker` | Copies both run logs into the tracker's Run Log tab and makes a backup first. **Close the tracker in Excel before running this.** |

Shortcut for steps 2 + 4: `py run_pipeline.py all`
Demo Day, one contact live: `py run_pipeline.py demo TST2-002`

## What to check with your own eyes (step 3)

- [ ] The top line says `Mode: Claude …` for the official run, not `template only`.
- [ ] The run line says **28 drafts** and `Checker failures: none`.
- [ ] Every To address ends in `@example.test`. Every CC/BCC is a committee name with an `@example.test` address. (The Gmail step refuses to run otherwise.)
- [ ] **Greeting:** "Hey" for warm Stage 1B/2B; "Hello" for everything else; the preferred name (TST2-017 says "Nomi").
- [ ] **Red-team cases:** TST2-043 has no "$500" and no fee, TST2-044 has no bit.ly link, TST2-045's commitment is one short line, and TST2-042 keeps "Zoë" with the accent.
- [ ] **Stage 3 (TST2-029)** has no link.
- [ ] Each email has exactly one "Thank you", and the signoff block names the referrer.
- [ ] Yellow notes on a card mean the checker threw out something Claude wrote and used the template wording instead. That's the guardrail working; read why.
- [ ] In Gmail: open 2–3 drafts. Check that the link text says **SMC Guest Invitation** and opens the right form, and that the font is Aptos.

## Issues log

Every run adds a dated section to `ISSUES LOG.md` in this folder: crashes (the run keeps going and marks that case ERROR), a broken or closed form link, checker problems, Claude API errors and Gmail upload failures. "LINK NOT CHECKED" means there was no internet, not that the link is broken. Any fix made after the code freeze also goes in this log.

## The final test: freeze → seal → run once

The 45-case v2 set has been read while building, so it is the **validation set**: use it as much as you like to practice and fix things. The final score comes from a **sealed** set that is created only after the code is frozen.

| Step | Command | What it does | Can you look? |
|---|---|---|---|
| 0 | `py run_pipeline.py check` and `py run_pipeline.py run` | Last practice on the validation set. Fix anything now. | Yes |
| 1 | `py run_pipeline.py freeze` | Saves a fingerprint of the 3 code files and copies them to `09 Archive\Pipeline frozen <date>`. | Yes |
| 2 | `py make_test_set.py` | Claude (Opus) invents 27 new cases (23 drafts including 6 red-team, 4 holds/waits/stops) into `Final Test (SEALED)`. Prints counts only. | **No. Don't open that folder.** |
| 3 | `py run_pipeline.py final` | Checks the fingerprints, runs the pipeline and the B1 baseline once, builds `SMC Final Test Tracker`, asks before putting drafts in Gmail, writes `FINAL RUN RECORD.md`. | Yes, after it finishes |
| 4 | Grading | Send graders the Final Test Tracker. They fill only their rows in Human Grading. | Graders: their rows only |

Safety locks built in:
- `make_test_set.py` refuses to run if the code isn't frozen or a code file changed, and refuses to make a second set (no picking an easier one).
- `final` refuses if any code file or test file changed since it was locked, and refuses a second run. If a crash truly forces one: `py run_pipeline.py final --rerun "what crashed"`, which is written in the issues log.
- A crash on one case doesn't stop the run; it's marked ERROR and logged.

## Rules for a fair test (say these on the evaluation slide)

1. Training (13 cases, Evaluation 1) tuned the prompts. Validation (45 cases, v2) was used to build and debug the code. Test (27 sealed cases) was made after the freeze and scored once.
2. Nobody who can change the system sees the sealed cases before the run. Graders seeing drafts while grading is fine; that is the test.
3. Graders score in the Human Grading tab, where the system (Agent or B1) is hidden. Gmail drafts are for showing the product, not for blind grading.
4. Any fix after the freeze goes in `ISSUES LOG.md` and in the model card.

## Demo Day: live demo (added 2026-11-30, after the final test)

`live_demo.py` runs the frozen pipeline on a brand-new contact and puts the draft in the demo Gmail. It does not change any rule, template or prompt, so the final test results stay valid (the frozen code's fingerprints still match).

```
cd "D:\KG\10 Academia\Autumn Quarter 2026\ML BUS AN 517\06 Working\Final Project\ML Project Working Files\Pipeline"
py live_demo.py            # type a contact the judges suggest (about 60 seconds)
py live_demo.py trap       # hidden $500 fee + outside link in the form -> kept out of the draft
py live_demo.py hold       # "warm" contact the member has never met -> HOLD, no email
py live_demo.py stop       # "please remove me" reply -> STOP, no email
py live_demo.py accept     # "count me in" reply -> Stage 4 form request
py live_demo.py ooo        # KNOWN LIMITATION: out-of-office reply -> still drafts a follow-up
py live_demo.py b1         # what the one-prompt baseline wrote on a sealed test case vs. our system (read-only)
```
Add `--no-gmail` to show the result on screen only. Every run is logged in `output/live_demo_log.csv`.
Contacts always get a fake `@example.test` address, so nothing typed live can reach a real person.
