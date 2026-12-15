"""Build the color-coded "Guest Journey" demo page from the database.

    python -m smc_sequencer demo            -> output/guest_journey.html (and docs/demo.html with --publish)

Every variable piece of every email is shown in the highlight color Saranya used for it, with
the form question it came from, so a viewer can see that nothing was invented.
"""
from __future__ import annotations

import html
import json
from datetime import datetime

from . import config, db, engine, inputs, roster

JOURNEY_STAGES = ["1A", "1B", "2A", "2B", "3", "4", "5", "6", "7", "8", "9", "10", "11", "12"]


def build(con) -> dict:
    people = []
    for c in db.contacts(con):
        v = db.inputs_for(con, c["id"])
        track_stages = [s for s in JOURNEY_STAGES if not (s in ("1A", "2A") and c["track"] == "Warm")
                        and not (s in ("1B", "2B") and c["track"] == "Cold")]
        stages = {}
        for s in track_stages:
            stages[s] = {vo: engine.render(s, v, vo) for vo in engine.voices()}
        survey = con.execute("SELECT * FROM guest_survey WHERE contact_id=? ORDER BY id DESC", (c["id"],)).fetchone()
        intake = con.execute("SELECT raw_json FROM pre_guest_intake WHERE contact_id=? ORDER BY id DESC", (c["id"],)).fetchone()
        people.append({"id": c["id"], "name": c["full_name"], "first": c["first_name"], "last": c["last_name"],
                       "email": c["email"], "track": c["track"], "referrer": c["referrer"],
                       "inputs": v, "stages": stages, "order": track_stages,
                       "route": roster.route(c["email"], c["referrer"], " ".join(str(x) for x in v.values())) if roster.officer(c["referrer"]) else None,
                       "survey": dict(survey) if survey else None,
                       "intake_raw": json.loads(intake["raw_json"]) if intake else None})
    holds = [{"reason": h["reason"], "raw": json.loads(h["raw_json"])} for h in con.execute("SELECT * FROM intake_holds")]
    return {"people": people, "intake_holds": holds, "catalog": {k: list(t) for k, t in inputs.CATALOG.items()},
            "colors": inputs.COLORS, "voices": sorted(engine.voices(), key=lambda x: x != "saranya"),
            "backend": {"name": config.DRAFT_BACKEND, "gmail": config.GMAIL_ADDRESS, "outlook": config.OUTLOOK_ACCOUNT},
            "links": {k: list(v) for k, v in config.LINKS.items()}, "built": f"{datetime.now():%b %d, %Y %H:%M}"}


SAMPLE = {"officer_name": "Kaylee Goulding", "contact_full_name": "Jordan Rivera", "contact_first_name": "Jordan",
          "contact_email": "jordan.rivera@example.test", "track": "Warm", "invite_type": "A specific event",
          "program_name": "a day-long hackathon", "program_timing": "February", "program_part": "a case competition",
          "session_type": "workshop", "session_timing": "the last week of November",
          "role": "leading this case competition workshop", "time_commitment": "90 mins",
          "topics": "winning strategies, expectations of judges", "intro_meeting_people": "you, Saranya and me",
          "meeting_window": "next week", "event_title": "Case Competition 101", "event_date": "Nov 23, 2026",
          "event_time": "4:00pm to 5:30pm", "event_location": "PCAR 190, 4277 E Stevens Way NE, Seattle, WA 98195",
          "agenda": "Welcome and a quick introduction to SMC\nWinning strategies for case competitions (led by you)\nWhat judges expect\nQ&A",
          "recap": "Your session gave our students a better idea of how to approach a case competition"}


def write_voice_data(path) -> str:
    """docs/assets/voice-data.js: Saranya's templates, the input catalog and sample values for Voice Studio."""
    sar = engine.load_voice("saranya")
    officer = roster.officer(SAMPLE["officer_name"])
    samples = {st: engine.derive(SAMPLE, st, sar, officer) for st in inputs.STAGES}
    data = {"saranya": sar, "catalog": {k: list(t) for k, t in inputs.CATALOG.items()}, "derived": inputs.DERIVED,
            "colors": inputs.COLORS, "samples": samples, "stages": inputs.STAGES,
            "links": {k: list(v) for k, v in config.LINKS.items()}}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("window.SMC_VOICE_DATA = " + json.dumps(data, ensure_ascii=False) + ";\n", encoding="utf-8")
    return str(path)


def write(con, path) -> str:
    data = build(con)
    page = PAGE.replace("/*DATA*/", json.dumps(data, ensure_ascii=False).replace("</", "<\\/"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(page, encoding="utf-8")
    return str(path)


PAGE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>SMC Email Sequencer · Guest Journey</title>
<style>
:root{--purple:#4B2E83;--purple-2:#32006E;--gold:#B7A57A;--gold-2:#E8E3D3;--ink:#1d1b22;--muted:#6b6577;--line:#e4e0ea;--bg:#f7f5fa}
*{box-sizing:border-box}body{margin:0;font:15px/1.5 "Segoe UI",Aptos,system-ui,sans-serif;color:var(--ink);background:var(--bg)}
header{background:var(--purple-2);color:#fff;padding:22px 32px}
header .k{letter-spacing:.14em;text-transform:uppercase;font-size:12px;color:var(--gold)}
header h1{margin:4px 0 2px;font-size:26px}header p{margin:0;color:#d9d1ea;max-width:900px}
main{max-width:1240px;margin:0 auto;padding:24px 32px 60px}
h2{font-size:13px;letter-spacing:.12em;text-transform:uppercase;color:var(--purple);margin:30px 0 10px}
.row{display:grid;grid-template-columns:330px 1fr;gap:20px;align-items:start}
.card{background:#fff;border:1px solid var(--line);border-radius:12px;padding:16px 18px}
.people{display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px}
.pill{border:1px solid var(--line);background:#fff;border-radius:999px;padding:6px 14px;cursor:pointer;font:inherit}
.pill.on{background:var(--purple);color:#fff;border-color:var(--purple)}
.pill small{opacity:.7;margin-left:6px}
.kv{display:grid;grid-template-columns:1fr;gap:6px;font-size:13px}
.kv div{display:flex;gap:8px;align-items:baseline}.kv b{min-width:120px;color:var(--muted);font-weight:500}
.sw{display:inline-block;width:10px;height:10px;border-radius:2px;flex:none;transform:translateY(1px)}
.timeline{display:flex;gap:4px;flex-wrap:wrap;align-items:center;margin-bottom:12px}
.st{border:1px solid var(--line);background:#fff;border-radius:8px;padding:6px 10px;cursor:pointer;font:600 13px/1 inherit;color:var(--purple)}
.st.on{background:var(--purple);color:#fff}.st.hold{border-color:#d93025;color:#d93025}.st.hold.on{background:#d93025;color:#fff}
.div{font-size:11px;color:var(--muted);padding:0 8px;border-left:2px dashed var(--gold);margin-left:6px}
.mail{font-family:Aptos,Calibri,Arial,sans-serif;font-size:15px}
.mail .meta{font-size:13px;color:var(--muted);border-bottom:1px solid var(--line);padding-bottom:10px;margin-bottom:12px}
.mail .meta div{margin:2px 0}.mail p{margin:0 0 12px}
.in{border-radius:3px;padding:0 2px;cursor:help}
.in.purple{background:#B4A7D6}.in.blue{background:#c9d3ff;color:#0000c8}.in.light_yellow{background:#FFE599}.in.orange{background:#FFCC80}
.in.pink{background:#EAD1DC;display:inline-block}.in.light_blue{background:#cfe2f3}.in.red{background:#f4cccc;color:#990000}
.in.green{background:#B6D7A8}.in.dark_blue{background:#9fc5e8}.in.derived{background:#eceff1;outline:1px dashed #b0b6bb}
a.in.link{color:#1A7F37;font-weight:700}
.voice{display:flex;gap:6px;margin:0 0 10px}.note{font-size:12px;color:var(--muted)}
.hold{background:#fdecea;border:1px solid #f5c2c0;border-radius:10px;padding:14px 16px;color:#8a1c14}
.stats{display:grid;grid-template-columns:repeat(4,1fr);gap:12px}
.stat{background:#fff;border:1px solid var(--line);border-radius:12px;padding:14px 16px}.stat b{display:block;font-size:26px;color:var(--purple)}
.legend{display:flex;flex-wrap:wrap;gap:6px 14px;font-size:12px;color:var(--muted);margin-top:10px}
pre{background:#1d1b22;color:#e8e3d3;border-radius:10px;padding:14px 16px;overflow:auto;font-size:12.5px}
pre .chg{color:#FFD54F;font-weight:700}
.tip{position:fixed;pointer-events:none;background:#1d1b22;color:#fff;font-size:12px;padding:6px 9px;border-radius:6px;max-width:320px;display:none;z-index:9}
@media(max-width:900px){.row{grid-template-columns:1fr}.stats{grid-template-columns:1fr 1fr}}
</style></head><body>
<header><div class="k">Specialty Master’s Club · Email Sequencer · <a href="index.html" style="color:#B7A57A">Officer Portal</a> · <a href="https://github.com/kayleeag/smc-email-sequencer" style="color:#B7A57A">Code</a></div>
<h1>Guest Journey</h1>
<p>One referral from an officer becomes 14 possible emails, each in a person’s own hand-typed voice. Every colored word came from a form answer; nothing is invented, and nothing is ever sent automatically.</p></header>
<main>
<div class="stats" id="stats"></div>

<h2>1 · Pick a guest from the intake database</h2>
<div class="people" id="people"></div><div id="iholds"></div>
<div class="row">
  <div>
    <div class="card"><div class="note" style="margin-bottom:8px">What the officer answered (SMC Officer Intake, Microsoft Forms)</div><div class="kv" id="intake"></div></div>
    <div class="card" style="margin-top:12px"><div class="note" style="margin-bottom:8px">What the guest answered (availability survey on the SMC site)</div><div class="kv" id="survey"></div></div>
  </div>
  <div>
    <h2 style="margin-top:0">2 · Walk the sequence</h2>
    <div class="timeline" id="timeline"></div>
    <div class="voice" id="voices"></div>
    <div class="card mail" id="mail"></div>
    <div class="legend" id="legend"></div>
  </div>
</div>

<h2>3 · Same code, any inbox</h2>
<div class="row"><div class="card"><p style="margin-top:0"><b>Demo:</b> drafts land in <code id="gm"></code>.</p><p><b>Live:</b> the same drafts go to SMC’s Outlook Drafts folder through Microsoft Graph, which is given permission to write drafts but not to send.</p><p class="note">To move it to another Gmail account, change the marked lines and set that account’s app password. Nothing else changes.</p></div>
<pre id="cfg"></pre></div>
</main><div class="tip" id="tip"></div>
<script>
const D=/*DATA*/;
const $=s=>document.querySelector(s);let P=0,S=null,V="saranya";
const label=k=>(D.catalog[k]||[k])[0], src=k=>(D.catalog[k]||["","","derived","worked out from the answers"]);
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
function stats(){const ppl=D.people, d=ppl.flatMap(p=>Object.values(p.stages).map(s=>s.saranya));
 const ok=d.filter(x=>x.status==="DRAFT").length, mins=d.filter(x=>x.status==="DRAFT").reduce((a,x)=>a+(x.minutes_by_hand||0),0);
 $("#stats").innerHTML=[[ppl.length,"guests in the database"],[ok,"drafts written, 0 sent"],[d.length-ok,"stages waiting on a person (HOLD)"],[Math.round(mins),"minutes of hand-typing saved"]].map(([n,t])=>`<div class="stat"><b>${n}</b>${t}</div>`).join("")}
function people(){$("#people").innerHTML=D.people.map((p,i)=>`<button class="pill ${i===P?"on":""}" onclick="P=${i};S=null;draw()">${esc(p.name)}<small>${p.track} · ${esc(p.referrer)}</small></button>`).join("")}
function intake(){const p=D.people[P],v=p.inputs;const keys=["officer_name","contact_full_name","contact_first_name","contact_email","track","invite_type","program_name","program_timing","program_part","session_type","session_timing","role","time_commitment","topics","intro_meeting_people","meeting_window","event_title","event_date","event_time","event_location","recap"];
 $("#intake").innerHTML=keys.filter(k=>v[k]).map(k=>{const c=D.colors[src(k)[1]]||"#ccc";return `<div><span class="sw" style="background:${c}"></span><b>${esc(label(k))}</b><span>${esc(v[k])}</span></div>`}).join("");
 const s=p.survey;$("#survey").innerHTML=s?["promo_name_title","intro_meeting_times","session_times","attendance_mode","agenda_notes","needs"].filter(k=>s[k]).map(k=>`<div><b>${k.replace(/_/g," ")}</b><span>${esc(s[k])}</span></div>`).join(""):'<span class="note">Not filled in yet. Stage 6 and 8 drafts link the guest to it.</span>'}
function timeline(){const p=D.people[P],st=p.order;if(!S||!p.stages[S])S=st[0];
 $("#timeline").innerHTML=st.map(s=>{const r=p.stages[s][V]||p.stages[s].saranya;const pre=s==="6"?'<span class="div">guest said yes · post-guest</span>':(s==="11"?'<span class="div">declined</span>':"");return pre+`<button class="st ${s===S?"on":""} ${r.status==="HOLD"?"hold":""}" onclick="S='${s}';draw()">${s}</button>`}).join("");
 $("#voices").innerHTML=D.voices.map(v=>`<button class="pill ${v===V?"on":""}" onclick="V='${v}';draw()">${v[0].toUpperCase()+v.slice(1)}’s voice</button>`).join("")}
function mail(){const p=D.people[P],r=p.stages[S][V]||p.stages[S].saranya;
 if(r.status==="HOLD"){$("#legend").innerHTML="";$("#mail").innerHTML=`<div class="hold"><b>HOLD · Stage ${S} was not drafted.</b><br>${esc(r.reason)}</div><p class="note" style="margin-top:12px">The officer who referred this guest gets the reason and fixes the answer. The engine never fills a gap with a guess.</p>`;return}
 const rt=p.route||{};const fb=r.voice_used!==V?`<div class="note">${V[0].toUpperCase()+V.slice(1)} hasn’t hand-typed Stage ${S} yet, so Saranya’s template is used until she does.</div>`:"";
 $("#mail").innerHTML=`<div class="meta"><div><b>To</b> ${esc(p.email)}</div><div><b>CC</b> ${esc(rt.cc||"")}</div>${rt.bcc&&rt.bcc.length?`<div><b>BCC</b> ${esc(rt.bcc)}</div>`:""}<div><b>Subject</b> ${r.subject_annotated}</div>${fb}<div class="note">Hand-typed: about ${r.minutes_by_hand} min · Engine: under a second · Status: saved as a draft, not sent</div></div>${r.annotated}`;
 const used=new Set([...document.querySelectorAll("#mail [data-key]")].map(e=>e.dataset.key));
 const known=[...used].filter(k=>D.catalog[k]),der=[...used].some(k=>!D.catalog[k]);
 $("#legend").innerHTML=known.map(k=>`<span><span class="sw" style="background:${D.colors[src(k)[1]]||"#ddd"}"></span> ${esc(label(k))}</span>`).join("")+(der?`<span><span class="sw" style="background:#eceff1;outline:1px dashed #b0b6bb"></span> Grammar worked out from the answers</span>`:"")}
function cfg(){$("#gm").textContent=D.backend.gmail;
 const L=[["DRAFT_BACKEND = \"gmail\"","# <-- CHANGE: \"gmail\" (demo) or \"outlook\" (SMC)"],["GMAIL_ADDRESS = \""+D.backend.gmail+"\"","# <-- CHANGE: any Gmail inbox"],["OUTLOOK_ACCOUNT = \""+D.backend.outlook+"\"","# <-- CHANGE: SMC's Microsoft 365 account"],["OUTLOOK_SCOPES = [\"Mail.ReadWrite\"]","# drafts only, never Mail.Send"],["LINKS[\"availability_link\"] = (\"availability form\", \""+D.links.availability_link[1]+"\")",""]];
 $("#cfg").innerHTML="# smc_sequencer/config.py\n"+L.map(([a,b])=>esc(a)+"  <span class=chg>"+esc(b)+"</span>").join("\n")+"\n\n# secrets stay out of the code:\n$ setx GMAIL_APP_PASSWORD \"••••••••••••••••\""}
function iholds(){$("#iholds").innerHTML=(D.intake_holds||[]).map(h=>`<div class="hold" style="margin-bottom:12px"><b>Held at intake, not added to the database:</b> ${esc(h.raw["Contact's full name"]||"a contact")} (referred by “${esc(h.raw["Your name"]||"?")}”) · ${esc(h.reason)}. The engine never guesses who the sender is.</div>`).join("")}
function draw(){iholds();people();intake();timeline();mail()}
document.addEventListener("mousemove",e=>{const t=e.target.closest&&e.target.closest("[data-key]"),tip=$("#tip");if(!t){tip.style.display="none";return}
 const k=t.dataset.key,s=src(k);tip.innerHTML=`<b>${esc(label(k))}</b><br>${esc(s[2]==="officer_intake"?"Officer Intake, "+s[3]:s[2]==="officer_event"?"Entered by an officer: "+s[3]:s[2]==="roster"?"Officer roster":s[2]==="code"?"Inserted by code (approved link only)":s[2]==="auto"?"The voice’s own line for this stage":"Worked out from the answers")}`;tip.style.display="block";tip.style.left=(e.clientX+14)+"px";tip.style.top=(e.clientY+14)+"px"});
stats();cfg();draw();
</script></body></html>"""
