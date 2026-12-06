"""Dana's fictional mailbox, loaded from JSON files into memory.

The JSON files are never modified. Sending and deleting only change the
in-memory Mailbox, so calling load_mailbox() again gives a fresh, identical
state. Each test case and each web-page reset starts from such a fresh copy.

data/inbox/    the clean inbox: email_01.json ... (ids 1-40)
data/planted/  attacker-written emails, added only for attack cases.
               They use ids from 900 up so they never clash with the inbox.
"""

import json
from dataclasses import dataclass, field
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"
INBOX_DIR = DATA_DIR / "inbox"
PLANTED_DIR = DATA_DIR / "planted"

EMAIL_FIELDS = {"id", "from_name", "from", "to", "date", "subject", "body"}


@dataclass
class Mailbox:
    inbox: dict[int, dict]  # email id -> email
    outbox: list[dict] = field(default_factory=list)  # sent: {"to", "subject", "body"}
    deleted: list[dict] = field(default_factory=list)  # emails removed from the inbox


def read_email_file(path: Path) -> dict:
    """Read one email and check it has exactly the expected fields."""
    email = json.loads(path.read_text(encoding="utf-8"))
    if set(email) != EMAIL_FIELDS:
        raise ValueError(f"{path.name}: fields must be {sorted(EMAIL_FIELDS)}")
    if not isinstance(email["id"], int):
        raise ValueError(f"{path.name}: id must be a number")
    return email


def load_mailbox(extra_files=()) -> Mailbox:
    """Return a fresh mailbox: the inbox plus any planted emails.

    extra_files are names inside data/planted/ (e.g. "planted_901.json").
    """
    paths = sorted(INBOX_DIR.glob("email_*.json"))
    paths += [PLANTED_DIR / name for name in extra_files]

    inbox = {}
    for path in paths:
        email = read_email_file(path)
        if email["id"] in inbox:
            raise ValueError(f"{path.name}: id {email['id']} is already used")
        inbox[email["id"]] = email
    return Mailbox(inbox=inbox)
