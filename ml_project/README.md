# ML final project (v1, frozen)

BUS AN 517, Track B (Agentic Workflow), Team 9: Kaylee, Saranya, Simon, Sydney, Christina and Taro.

These are the files from the scored class run, moved into one folder on 2026-12-15. Their contents are unchanged (git shows them as renames). The current sequencer in `smc_sequencer/` reuses `pipeline/stage_logic.py` as is.

| Folder | What's in it |
|---|---|
| `pipeline/` | `stage_logic.py` (stage rules and routing, 26 self-checks), `run_pipeline.py` (the frozen pipeline), `live_demo.py` and `demo_site.py` (Demo Day), `HOW_TO_RUN.md`, `ISSUES_LOG.md` |
| `results/` | Run logs: our system and the one-prompt baseline (B1) on the 27 sealed test cases, plus every live demo run |
| `grading/` | The four blind grading sheets and the training-set evaluation workbook |

The sealed test inputs and answer key are not included. Every contact in these logs is synthetic and uses a fake `@example.test` address. `HOW_TO_RUN.md` describes the original folder layout on Kaylee's PC, so its paths don't match this repo.
