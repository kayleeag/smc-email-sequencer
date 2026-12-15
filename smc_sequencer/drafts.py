"""Save drafts to Gmail (demo) or Outlook (SMC). There is no sending code anywhere in this file.

Gmail:   IMAP APPEND into the Drafts folder with the \\Draft flag (app password).
Outlook: Microsoft Graph POST /me/messages, which creates a message in Drafts. The app asks only
         for Mail.ReadWrite, never Mail.Send, so even a bug could not send an email.
"""
from __future__ import annotations

import getpass
import imaplib
import json
import os
import time
import urllib.parse
import urllib.request
from email.message import EmailMessage
from email.utils import formatdate, getaddresses, make_msgid
from pathlib import Path

from . import config

TOKEN_CACHE = Path.home() / ".smc_outlook_token.json"   # outside the repo, never committed


class SafetyError(RuntimeError):
    pass


def _addresses(*fields: str) -> list[tuple[str, str]]:
    return [(n, a) for n, a in getaddresses([f for f in fields if f and f != "ROUTING HOLD"]) if a]


def safety_check(d: dict):
    """Demo mode: every recipient must be @example.test, so a mistaken Send reaches no one."""
    if config.DEMO_MODE:
        bad = [a for _, a in _addresses(d["to"], d.get("cc", ""), d.get("bcc", ""))
               if not a.lower().endswith("@" + config.FAKE_DOMAIN)]
        if bad:
            raise SafetyError(f"Demo mode refuses real addresses: {', '.join(bad)}")


def build_mime(d: dict, from_addr: str) -> bytes:
    msg = EmailMessage()
    msg["From"] = from_addr
    if d.get("to"):
        msg["To"] = d["to"]
    if d.get("cc"):
        msg["Cc"] = d["cc"]
    if d.get("bcc") and d["bcc"] != "ROUTING HOLD":
        msg["Bcc"] = d["bcc"]
    msg["Subject"] = d["subject"]
    msg["Date"] = formatdate(localtime=True)
    msg["Message-ID"] = make_msgid(domain="smc-sequencer.local")
    msg["X-SMC-Sequencer"] = f"contact={d.get('contact_id')} stage={d.get('stage')}"
    msg.set_content(d["text"])
    msg.add_alternative(d["html"], subtype="html")
    return msg.as_bytes()


# --------------------------------------------------------------------------- Gmail
class GmailDrafts:
    name = "gmail"

    def __init__(self, address: str = config.GMAIL_ADDRESS):
        self.address = address
        pw = os.environ.get("GMAIL_APP_PASSWORD", "").replace(" ", "") or \
            getpass.getpass(f"App password for {address} (typing stays hidden): ").replace(" ", "")
        self.m = imaplib.IMAP4_SSL(config.GMAIL_IMAP_HOST)
        self.m.login(address, pw)
        self.folder = self._drafts_folder()

    def _drafts_folder(self) -> str:
        _, boxes = self.m.list()
        for b in boxes or []:
            line = b.decode(errors="ignore")
            if "\\Drafts" in line:
                return line.split(' "/" ')[-1].strip()
        return f'"{config.GMAIL_DRAFTS_FOLDER}"'

    def save(self, d: dict) -> str:
        safety_check(d)
        typ, data = self.m.append(self.folder, "(\\Draft)", imaplib.Time2Internaldate(time.time()),
                                  build_mime(d, self.address))
        if typ != "OK":
            raise RuntimeError(f"Gmail refused the draft: {data}")
        return f"gmail:{self.folder}"


# --------------------------------------------------------------------------- Outlook
class OutlookDrafts:
    name = "outlook"
    AUTH = "https://login.microsoftonline.com/{tenant}/oauth2/v2.0/{what}"
    GRAPH = "https://graph.microsoft.com/v1.0/me/messages"   # creates a DRAFT; /send is never called

    def __init__(self):
        if not config.OUTLOOK_CLIENT_ID:
            raise RuntimeError("Set OUTLOOK_CLIENT_ID in config.py (or SMC_OUTLOOK_CLIENT_ID) first. See README > Outlook setup.")
        self.scope = " ".join(config.OUTLOOK_SCOPES + ["offline_access"])
        self.token = self._token()

    def _post(self, url: str, form: dict) -> dict:
        req = urllib.request.Request(url, data=urllib.parse.urlencode(form).encode())
        try:
            with urllib.request.urlopen(req) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            return json.load(e)

    def _token(self) -> str:
        url = lambda what: self.AUTH.format(tenant=config.OUTLOOK_TENANT, what=what)
        if TOKEN_CACHE.exists():
            cached = json.loads(TOKEN_CACHE.read_text())
            t = self._post(url("token"), {"client_id": config.OUTLOOK_CLIENT_ID, "grant_type": "refresh_token",
                                          "refresh_token": cached.get("refresh_token", ""), "scope": self.scope})
            if "access_token" in t:
                TOKEN_CACHE.write_text(json.dumps(t))
                return t["access_token"]
        dc = self._post(url("devicecode"), {"client_id": config.OUTLOOK_CLIENT_ID, "scope": self.scope})
        print(dc.get("message", dc))   # "To sign in, open https://microsoft.com/devicelogin and enter code ..."
        while True:
            time.sleep(dc.get("interval", 5))
            t = self._post(url("token"), {"client_id": config.OUTLOOK_CLIENT_ID, "device_code": dc["device_code"],
                                          "grant_type": "urn:ietf:params:oauth:grant-type:device_code"})
            if "access_token" in t:
                TOKEN_CACHE.write_text(json.dumps(t))
                return t["access_token"]
            if t.get("error") not in ("authorization_pending", "slow_down"):
                raise RuntimeError(f"Microsoft sign-in failed: {t.get('error_description', t)}")

    def save(self, d: dict) -> str:
        safety_check(d)
        rcpt = lambda field: [{"emailAddress": {"name": n or a, "address": a}} for n, a in _addresses(field or "")]
        body = {"subject": d["subject"], "body": {"contentType": "HTML", "content": d["html"]},
                "toRecipients": rcpt(d["to"]), "ccRecipients": rcpt(d.get("cc")), "bccRecipients": rcpt(d.get("bcc"))}
        req = urllib.request.Request(self.GRAPH, data=json.dumps(body).encode(), method="POST",
                                     headers={"Authorization": f"Bearer {self.token}", "Content-Type": "application/json"})
        with urllib.request.urlopen(req) as r:
            return "outlook:" + json.load(r)["id"]


# --------------------------------------------------------------------------- .eml files (no permissions needed)
class EmlDrafts:
    """Fallback when no mailbox connection is allowed: writes an unsent .eml file per draft.
    Double-click it and Outlook (or Apple Mail) opens it as a new, editable message;
    press Ctrl+S to keep it in Drafts. Nothing is uploaded anywhere."""
    name = "eml"

    def __init__(self):
        self.folder = config.OUTPUT_DIR / "drafts"
        self.folder.mkdir(parents=True, exist_ok=True)

    def save(self, d: dict) -> str:
        safety_check(d)
        raw = b"X-Unsent: 1\r\n" + build_mime(d, config.OUTLOOK_ACCOUNT)
        path = self.folder / f"contact{d.get('contact_id')}-stage{d.get('stage')}.eml"
        path.write_bytes(raw)
        return f"eml:{path}"


def backend(name: str | None = None):
    name = name or config.DRAFT_BACKEND
    return {"gmail": GmailDrafts, "outlook": OutlookDrafts, "eml": EmlDrafts}[name]()
