# SMC Email Sequencer

BUS AN 517 final project - Track B (Agentic Workflow) - Team 9: Kaylee, Saranya, Simon, Sydney, Christina, and Taro.

An agentic workflow that turns a referral form into a checked Gmail draft for the Specialty Master's Club (SMC), written in the president's own hand-typed voice. **Rules decide what happens next, Claude writes two short lines, a checker blocks unsafe content, and a member reviews every draft. Nothing is ever sent: there is no sending code.**

## How it works

| Step | What happens | AI used? |
|---|---|---|
| 1. Intake | A referral form: who, warm or cold, which member, and event details | No |
| 2. Decide | `stage_logic.py` picks the stage (1A, 1B, 2A, 2B, 3, 4, 5) or HOLD, WAIT, HUMAN, or STOP | No |
| 3. Write | Saranya's hand-typed template; Claude Sonnet adds only an opening line and one personal sentence | Yes (two lines) |
| 4. Check | Blocks outside links, money, and instruction text; sets CC and BCC from the officer roster | No |
| 5. Review | Saved as a Gmail draft (IMAP). A member reviews it in about 2 minutes | No |

## Files

| File | What it is |
|---|---|
| `Pipeline/stage_logic.py` | The rules: `next_action(contact, now)` returns DRAFT, WAIT, HOLD, HUMAN, or STOP, plus officer routing. Run it to see its 26 self-checks. |
| `Pipeline/run_pipeline.py` | The frozen pipeline: templates, the Claude call, the checker, and saving Gmail drafts. |
| `Pipeline/live_demo.py` | Demo Day runner: the same frozen pipeline on a brand-new contact, plus presets (trap, hold, stop, accept, ooo, b1). |
| `Pipeline/demo_site.py` | The Demo Day website (one local page with five speaker tabs) that calls `live_demo.py`. |
| `Pipeline/HOW TO RUN.md` | Setup and commands. |
| `Pipeline/ISSUES LOG.md` | Every pipeline run's problem log. |
| `Pipeline/output/live_demo_log.csv` | Every live demo run (rehearsals and Demo Day). |
| `Final Test (SEALED)/output/agent_run_log.csv` | Our system on the 27 sealed test cases. |
| `Final Test (SEALED)/output/b1_run_log.csv` | The one-prompt baseline (B1) on the same 27 cases. |
| `Evaluation/SMC Final Test - Grading - <grader>.xlsx` | The four blind grading sheets (Simon, Sydney, Christina, and Taro) for the sealed test drafts. |
| `Evaluation/SMC Synthetic Training Evaluation Workbook.xlsx` | The training-set evaluation workbook: synthetic contacts, tone calibration, and every stage's drafts. |

The sealed test inputs and answer key are not included; every contact in these logs is synthetic and uses a fake `@example.test` address.

## Run the demo

```
cd Pipeline
python3 demo_site.py          # Mac  (Windows: py demo_site.py)
```

The page opens at `http://127.0.0.1:8517`. Optional: set `ANTHROPIC_API_KEY` for the Claude lines (otherwise template wording only) and `GMAIL_APP_PASSWORD` to save drafts to the demo Gmail. Never commit either one. Standard library only; Python 3.9+.

## Evaluation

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

Next steps: teach the rules to recognize out-of-office replies, and collect a hand-typed template from every member so each email sounds like the member who sends it.
