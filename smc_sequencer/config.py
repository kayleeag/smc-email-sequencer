"""
SMC Email Sequencer - settings
==============================

Every account-specific value lives in this one file. Each line you might change is marked
`# <-- CHANGE`. Nothing else in the package needs editing to move the sequencer to another
inbox, another club or another officer roster.

DRAFTS ONLY. Neither backend below contains any sending code: Gmail drafts are written with
IMAP APPEND to the Drafts folder, and Outlook drafts with Microsoft Graph `POST /me/messages`,
which creates a draft and never sends it. A person opens each draft, reviews it and presses Send.

Secrets (app passwords, tokens) are never written here. They are read from environment
variables, so this file is safe to publish on GitHub.
"""
from __future__ import annotations

import os
from pathlib import Path

# ---------------------------------------------------------------------------
# 1. WHERE DRAFTS GO
# ---------------------------------------------------------------------------
# "gmail"   -> the demo inbox (public GitHub demo, class demo)
# "outlook" -> SMC's real Outlook mailbox (Microsoft 365), used by the officers
# "eml"     -> no mailbox connection at all: one .eml file per draft that opens in Outlook
DRAFT_BACKEND = os.environ.get("SMC_DRAFT_BACKEND", "gmail")          # <-- CHANGE: "gmail" or "outlook"

# --- Gmail (demo) ---------------------------------------------------------
# To use a different Gmail account, change this ONE line and create an app password
# for that account at myaccount.google.com/apppasswords (needs 2-Step Verification).
# Then, in a terminal:  setx GMAIL_APP_PASSWORD "abcdabcdabcdabcd"   (Windows)
#                       export GMAIL_APP_PASSWORD=abcdabcdabcdabcd    (Mac/Linux)
GMAIL_ADDRESS = "kayleeagtrash@gmail.com"                              # <-- CHANGE: the Gmail inbox that receives drafts
GMAIL_IMAP_HOST = "imap.gmail.com"                                     # same for every Gmail account
GMAIL_DRAFTS_FOLDER = "[Gmail]/Drafts"                                 # found automatically; this is the fallback

# --- Outlook / Microsoft 365 (SMC's real mailbox) -------------------------
# Drafts are created through Microsoft Graph in the signed-in account's Drafts folder.
# One-time setup (an SMC admin, about 10 minutes): register an app in Microsoft Entra ID
# (portal.azure.com > App registrations), allow "public client flows", and add the delegated
# permission Mail.ReadWrite. Paste its Application (client) ID below. No client secret is needed:
# the officer signs in once in the browser with a device code.
OUTLOOK_ACCOUNT = "smcommittee@uw.edu"                                       # <-- CHANGE: SMC's Microsoft 365 sign-in
OUTLOOK_CLIENT_ID = os.environ.get("SMC_OUTLOOK_CLIENT_ID", "")         # <-- CHANGE: app registration client ID
OUTLOOK_TENANT = "organizations"                                       # <-- CHANGE: tenant ID or domain if required
OUTLOOK_SCOPES = ["Mail.ReadWrite"]                                    # read/write drafts; deliberately NOT Mail.Send
# Real officer addresses for CC/BCC in Outlook and .eml drafts. They are NOT stored in this public
# repo: export the "Committee List for Email Signoff" sheet (columns "Name" and "UW Email") as
# database/officer_emails.csv on your own computer. That file is ignored by git.
# Officers missing from it get an unreachable @example.test address.
OFFICER_EMAILS_FILE = Path(__file__).resolve().parent.parent / "database" / "officer_emails.csv"


def _officer_emails() -> dict[str, str]:
    import csv
    if not OFFICER_EMAILS_FILE.exists():
        return {}
    with open(OFFICER_EMAILS_FILE, newline="", encoding="utf-8-sig") as f:
        return {r["Name"].strip(): r["UW Email"].strip() for r in csv.DictReader(f) if r.get("UW Email", "").strip()}


OFFICER_EMAILS: dict[str, str] = _officer_emails()

# ---------------------------------------------------------------------------
# 2. LINKS THE CODE INSERTS (the model never types a URL)
# ---------------------------------------------------------------------------
SITE_URL = "https://kayleeag.github.io/smc-email-sequencer"            # <-- CHANGE: where docs/ is published
LINKS = {
    # placeholder name      (display text,              URL)
    "guest_invitation_link": ("SMC Guest Invitation", "https://forms.gle/FBwzctE75oR9zAfw9"),   # <-- CHANGE
    "availability_link":     ("SMC Guest Availability", f"{SITE_URL}/availability.html"),
}
OFFICER_INTAKE_URL = ("https://forms.cloud.microsoft/Pages/ResponsePage.aspx?"
                      "id=W9229i_wGkSZoBYqxQYL0hF-4at0KgZOjEVmncDwWehUMjVZRlI0NEsyWVVZM1hISTlWSzdPQUhMNy4u")
GUEST_SURVEY_URL = ("https://forms.cloud.microsoft/Pages/ResponsePage.aspx?"
                    "id=W9229i_wGkSZoBYqxQYL0hF-4at0KgZOjEVmncDwWehUOUhMS0JDUk9DODlOVlFFUFI0OFdZVDBLNC4u")

# ---------------------------------------------------------------------------
# 3. CLUB DETAILS
# ---------------------------------------------------------------------------
CLUB_NAME = "Specialty Master’s Club"     # never "Committee"
CLUB_SHORT = "SMC"
CLASS_YEAR = "’27"                         # <-- CHANGE each year (signoff line "UW - MSBA’27")

# Guardrail: drafts are saved with an EMPTY To line, so nobody (the referring officer or anyone
# else with access to the mailbox) can send a draft before it has been reviewed. The reviewer
# pastes the guest's email (they typed it into the intake form) into To when the draft is ready.
LEAVE_TO_BLANK = True                                                  # <-- CHANGE only with SMC approval

# Safety: in demo mode every To/CC/BCC address must end with this reserved domain,
# so nothing can reach a real inbox even if Send is pressed by mistake.
DEMO_MODE = DRAFT_BACKEND == "gmail"
FAKE_DOMAIN = "example.test"

# ---------------------------------------------------------------------------
# 4. FILES
# ---------------------------------------------------------------------------
ROOT = Path(__file__).resolve().parent.parent
DB_PATH = Path(os.environ.get("SMC_DB", ROOT / "database" / "smc_intake.db"))
VOICE_DIR = Path(__file__).resolve().parent / "voices"
OUTPUT_DIR = ROOT / "output"
