"""Command line.   python -m smc_sequencer <command>

  init                         create database/smc_intake.db (officers loaded from the roster)
  import-intake FILE           load an Officer Intake export (.xlsx or .csv from Microsoft Forms)
  import-survey FILE           load a Guest Availability survey export
  event ID --field value ...   record SMC-decided facts for Stages 6-10 (date, room, agenda, recap)
  contacts                     list everyone in the database and their next step
  preview ID STAGE [--voice V] print one draft (or the reason it is on HOLD)
  draft ID [STAGE] [--backend gmail|outlook] [--yes]
                               save the next (or a named) stage as a DRAFT in Gmail or Outlook
  demo [--publish]             build the color-coded Guest Journey page (output/, and docs/ with --publish)
  example                      load the synthetic demo contacts from examples/
  check                        run the self-tests
"""
from __future__ import annotations

import argparse
import sys

from . import config, db, demo, engine, sequence


def _con(args):
    return db.connect(args.db)


def cmd_contacts(args):
    con = _con(args)
    for h in con.execute("SELECT * FROM intake_holds ORDER BY id"):
        print(f"HOLD intake row {h['id']}: {h['reason']}")
    for c in db.contacts(con):
        row = {**dict(c), **db.inputs_for(con, c["id"])}
        act = sequence.next_action(row)
        print(f"#{c['id']:<3} {c['full_name']:<24} {c['email']:<32} {c['track']:<5} via {c['referrer']:<22} next: {act}")


def cmd_preview(args):
    con = _con(args)
    if not con.execute("SELECT 1 FROM contacts WHERE id=?", (args.id,)).fetchone():
        print(f"No contact #{args.id}. Run `contacts` to see the list.")
        return 1
    r = engine.render(args.stage, db.inputs_for(con, args.id), args.voice)
    if r["status"] == "HOLD":
        print(f"HOLD  Stage {args.stage}: {r['reason']}")
        return 1
    note = "" if r["voice_used"] == r["voice_requested"] else f"  ({r['voice_requested']} hasn't typed this stage; using {r['voice_used']})"
    print(f"Subject: {r['subject']}{note}\n\n{r['text']}")


def cmd_draft(args):
    if args.backend:
        config.DRAFT_BACKEND = args.backend
        config.DEMO_MODE = args.backend == "gmail"
        config.DRAFT_BACKEND = args.backend
    con = _con(args)
    row = con.execute("SELECT * FROM contacts WHERE id=?", (args.id,)).fetchone()
    v = db.inputs_for(con, args.id)
    stage = args.stage
    if not stage:
        act = sequence.next_action({**dict(row), **v})
        if act.kind != "DRAFT":
            print(f"Nothing to draft now: {act}")
            return 1
        stage = act.stage
    r = engine.render(stage, v, args.voice)
    if r["status"] == "HOLD":
        con.execute("INSERT INTO drafts (contact_id, stage, status, hold_reason, backend) VALUES (?,?,?,?,?)",
                    (args.id, stage, "HOLD", r["reason"], "none"))
        con.commit()
        print(f"HOLD  Stage {stage}: {r['reason']}")
        return 1
    from . import roster
    rt = roster.route(row["email"], row["referrer"], " ".join(map(str, v.values())))
    d = {**r, "to": "" if config.LEAVE_TO_BLANK else row["email"], "cc": rt["cc"], "bcc": "" if rt["bcc"] in ("", []) else rt["bcc"], "contact_id": args.id}
    print(f"Stage {stage} for {row['full_name']}\nTo: {d['to'] or '(left blank on purpose; add ' + row['email'] + ' after review)'}\nCC: {d['cc']}\nBCC: {d['bcc']}\nSubject: {d['subject']}\n")
    target = {"gmail": config.GMAIL_ADDRESS, "outlook": f"Outlook ({config.OUTLOOK_ACCOUNT})", "eml": "an .eml file in output/drafts"}[config.DRAFT_BACKEND]
    if not args.yes and input(f"Save this as a DRAFT in {target}? Nothing will be sent. [y/N] ").strip().lower() != "y":
        print("Not saved.")
        return 1
    from . import drafts
    ref = drafts.backend().save(d)
    con.execute("INSERT INTO drafts (contact_id, stage, status, voice, subject, body_text, body_html, to_addr, cc, bcc, backend, backend_ref)"
                " VALUES (?,?,?,?,?,?,?,?,?,?,?,?)", (args.id, stage, "SAVED", r["voice_used"], d["subject"], d["text"], d["html"],
                                                     d["to"], d["cc"], d["bcc"], config.DRAFT_BACKEND, ref))
    con.commit()
    print(f"Saved as a draft ({ref}). Review it, paste {row['email']} into To, then press Send yourself.")


def cmd_event(args):
    con = _con(args)
    facts = {k: getattr(args, k) for k in db.EVENT_FIELDS}
    db.set_event(con, args.id, **facts)
    print(f"Saved event facts for contact #{args.id}.")


def cmd_example(args):
    con = _con(args)
    for line in db.import_intake(con, config.ROOT / "examples" / "demo_officer_intake.csv"):
        print("intake ", line)
    for line in db.import_survey(con, config.ROOT / "examples" / "demo_guest_survey.csv"):
        print("survey ", line)
    jid = con.execute("SELECT id FROM contacts WHERE email='jordan.rivera@example.test'").fetchone()["id"]
    db.set_event(con, jid, intro_meeting_people="you, Kaylee and me", meeting_window="next week",
                 event_title="Case Competition 101", event_date="Jan 29, 2027", event_time="4:00pm to 5:30pm",
                 event_location="PCAR 190, 4277 E Stevens Way NE, Seattle, WA 98195",
                 agenda="Welcome and a quick introduction to SMC\nWinning strategies for case competitions (led by you)\nWhat judges expect\nQ&A",
                 recap="Your session gave our students a better idea of how to approach a case competition")
    print("events  Jordan Rivera: intro meeting, event details, agenda and recap recorded")


def cmd_demo(args):
    con = _con(args)
    print("Wrote", demo.write(con, config.OUTPUT_DIR / "guest_journey.html"))
    if args.publish:
        print("Wrote", demo.write(con, config.ROOT / "docs" / "demo.html"))
        print("Wrote", demo.write_voice_data(config.ROOT / "docs" / "assets" / "voice-data.js"))


def cmd_check(args):
    import unittest
    suite = unittest.defaultTestLoader.discover(str(config.ROOT / "tests"))
    return 0 if unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful() else 1


def main(argv=None):
    ap = argparse.ArgumentParser(prog="python -m smc_sequencer", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--db", default=None, help="database file (default database/smc_intake.db)")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("init")
    p = sub.add_parser("import-intake"); p.add_argument("file")
    p = sub.add_parser("import-survey"); p.add_argument("file")
    p = sub.add_parser("event"); p.add_argument("id", type=int)
    for f in db.EVENT_FIELDS:
        p.add_argument("--" + f.replace("_", "-"), dest=f)
    sub.add_parser("contacts")
    p = sub.add_parser("preview"); p.add_argument("id", type=int); p.add_argument("stage"); p.add_argument("--voice")
    p = sub.add_parser("draft"); p.add_argument("id", type=int); p.add_argument("stage", nargs="?")
    p.add_argument("--voice"); p.add_argument("--backend", choices=["gmail", "outlook", "eml"]); p.add_argument("--yes", action="store_true")
    p = sub.add_parser("demo"); p.add_argument("--publish", action="store_true")
    sub.add_parser("example"); sub.add_parser("check")
    args = ap.parse_args(argv)
    if args.cmd == "init":
        _con(args); print(f"Database ready: {args.db or config.DB_PATH}")
    elif args.cmd == "import-intake":
        print("\n".join(db.import_intake(_con(args), args.file)))
    elif args.cmd == "import-survey":
        print("\n".join(db.import_survey(_con(args), args.file)))
    else:
        return {"contacts": cmd_contacts, "preview": cmd_preview, "draft": cmd_draft, "event": cmd_event,
                "example": cmd_example, "demo": cmd_demo, "check": cmd_check}[args.cmd](args) or 0
    return 0


if __name__ == "__main__":
    sys.exit(main())
