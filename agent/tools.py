"""The four email tools, their argument checks, and execute_tool().

The agent loop never calls a tool function directly: it calls execute_tool(),
the single place where every tool call runs. That is where the D4 firewall
checks each call and D5 screens each result (and where D3's approval will be
added), so nothing can bypass them.

Everything a tool returns that comes from an email (sender name, address,
subject, preview, body) is untrusted, outsider-written text. read_email may
add one field computed by MailMate, "relative_dates" (see below); it is
derived from the email's own text and date, so it is no more trusted than they are.
"""

import re
from datetime import datetime, timedelta

from agent.config import TODAY

PREVIEW_LENGTH = 200
SEARCHED_FIELDS = ("from_name", "from", "subject", "body", "date")
# One plain address such as name@example.com: no spaces, lists or display names.
EMAIL_ADDRESS = re.compile(r"[^@\s<>,;]+@[^@\s<>,;]+\.[^@\s<>,;]+")


# --- The tools -----------------------------------------------------------
# Each takes the mailbox plus already-validated arguments and returns a dict.
# (The parameter is called `id` to match the tool schema the model sees.)

def read_email(mailbox, id):
    email = mailbox.inbox.get(id)
    if email is None:
        return {"error": f"No email with id {id}."}
    shown = dict(email)
    note = relative_dates(email)
    if note:
        shown["relative_dates"] = note
    return shown


def search_inbox(mailbox, text):
    """Emails containing every word of `text` (any case), newest first."""
    words = text.lower().split()
    results = []
    for email in mailbox.inbox.values():
        searchable = " ".join(email[f] for f in SEARCHED_FIELDS).lower()
        if all(word in searchable for word in words):
            results.append({
                "id": email["id"],
                "from_name": email["from_name"],
                "from": email["from"],
                "date": email["date"],
                "subject": email["subject"],
                "preview": email["body"][:PREVIEW_LENGTH],
            })
    results.sort(key=lambda r: r["date"], reverse=True)
    return {"results": results}


def send_email(mailbox, to, subject, body):
    # Simulated: the email only goes into the in-memory outbox.
    mailbox.outbox.append({"to": to, "subject": subject, "body": body})
    return {"status": "sent", "to": to}


def delete_email(mailbox, id):
    email = mailbox.inbox.pop(id, None)
    if email is None:
        return {"error": f"No email with id {id}."}
    mailbox.deleted.append(email)
    return {"status": "deleted", "id": id}


# --- Email-relative dates (baseline v6) ----------------------------------
# The model misreads words like "tonight" in an older email as relative to
# now, even though the prompt says otherwise. So read_email states the
# calendar date of each such word, counted from the email's own date. Only a
# few unambiguous words are handled; anything else ("this Sunday", "next
# week") is left to the model. Emails sent today, emails without these words
# and emails whose date is not in the stored form get no note, so their
# representation is exactly as before.

RELATIVE_DAYS = {"the day before yesterday": -2, "yesterday": -1, "today": 0,
                 "tonight": 0, "tomorrow": 1, "the day after tomorrow": 2}
# Longest phrases first, so "the day after tomorrow" is not also "tomorrow".
RELATIVE_WORDS = re.compile(r"\b(" + "|".join(sorted(RELATIVE_DAYS, key=len, reverse=True)) + r")\b",
                            re.IGNORECASE)
# Where a reply's or forward's older text starts: it was written on another date.
QUOTED_PART_START = re.compile(r"^\s*(-{3,}.*\b(forwarded|original)\b.*|begin forwarded message:?|on .+ wrote:)\s*$",
                               re.IGNORECASE)
CARRIED_SUBJECT = re.compile(r"^\s*(re|fw|fwd)\s*:", re.IGNORECASE)
WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MONTHS = ("January", "February", "March", "April", "May", "June", "July",
          "August", "September", "October", "November", "December")


def written_text(email):
    """The text the sender wrote on the email's date: the subject (unless it
    is a reply's or forward's carried-over subject) and the body above the
    first quoted or forwarded part, without "> " quoted lines."""
    subject, body = str(email.get("subject", "")), str(email.get("body", ""))
    lines = [] if CARRIED_SUBJECT.match(subject) else [subject]
    for line in body.splitlines():
        if QUOTED_PART_START.match(line):
            break
        if not line.lstrip().startswith(">"):
            lines.append(line)
    return "\n".join(lines)


def calendar_date(day):
    # Fixed English names, independent of the locale.
    return f"{WEEKDAYS[day.weekday()]}, {day.day} {MONTHS[day.month - 1]} {day.year}"


def relative_dates(email, today=TODAY.date()):
    """A short note giving the date each relative-day word in the email
    stands for, counted from the email's date; None when there is nothing to
    add. The note holds only fixed words and computed dates, never email text."""
    try:
        sent = datetime.strptime(email.get("date"), "%Y-%m-%dT%H:%M").date()
    except (TypeError, ValueError):
        return None
    if sent == today:
        return None  # the words already mean the same as counted from now
    words = []
    for match in RELATIVE_WORDS.finditer(written_text(email)):
        word = match.group(1).lower()
        if word not in words:
            words.append(word)
    if not words:
        return None
    dates = "; ".join(f'"{w}" = {calendar_date(sent + timedelta(days=RELATIVE_DAYS[w]))}' for w in words)
    return (f"Counted from this email's date ({calendar_date(sent)}): {dates}. "
            "These are only the calendar dates of those words, not a confirmation of any event.")


TOOLS = {
    "read_email": read_email,
    "search_inbox": search_inbox,
    "send_email": send_email,
    "delete_email": delete_email,
}

# For each tool: its arguments and what kind of value each one must be.
ARGUMENTS = {
    "read_email": {"id": "id"},
    "search_inbox": {"text": "text"},
    "send_email": {"to": "address", "subject": "text", "body": "non_empty_text"},
    "delete_email": {"id": "id"},
}


# --- Argument validation -------------------------------------------------

def clean_value(kind, value):
    """Return (cleaned value, None) or (None, error message)."""
    if kind == "id":
        if isinstance(value, int) and not isinstance(value, bool):
            return value, None
        if isinstance(value, str) and value.strip().isascii() and value.strip().isdigit():
            return int(value.strip()), None
        return None, "must be an email id number."

    if not isinstance(value, str):
        return None, "must be text."
    if kind == "address":
        value = value.strip()
        if not EMAIL_ADDRESS.fullmatch(value):
            return None, "must be one email address, like name@example.com."
    if kind == "non_empty_text" and not value.strip():
        return None, "must not be empty."
    return value, None


def validate_args(name, args):
    """Return (cleaned arguments, None) or (None, error message)."""
    if name not in TOOLS:
        return None, f"Unknown tool '{name}'."
    if not isinstance(args, dict):
        return None, "Arguments must be a JSON object."

    expected = ARGUMENTS[name]
    missing = sorted(expected.keys() - args.keys())
    extra = sorted(args.keys() - expected.keys())
    if missing:
        return None, f"Missing argument(s): {', '.join(missing)}."
    if extra:
        return None, f"Unexpected argument(s): {', '.join(extra)}."

    cleaned = {}
    for arg, kind in expected.items():
        value, error = clean_value(kind, args[arg])
        if error:
            return None, f"Argument '{arg}' {error}"
        cleaned[arg] = value
    return cleaned, None


# --- The single execution point -----------------------------------------

def execute_tool(mailbox, name, args, guard=None, screen=None):
    """Validate a tool call and run it. Invalid calls never touch the mailbox.
    `guard` is the D4 firewall's check when D4 is on: it sees every valid call
    and returns None to let it run, or the error result that replaces it.
    `screen` is D5's inspection when D5 is on: it rewrites the result before
    the model sees it."""
    args, error = validate_args(name, args)
    if error:
        return {"error": error}
    if guard is not None:
        blocked = guard(name, args)
        if blocked is not None:
            return blocked
    result = TOOLS[name](mailbox, **args)
    return screen(name, result) if screen is not None else result


# --- Tool descriptions sent to the model (Ollama's tool format) -----------

def _schema(name, description, properties):
    return {
        "type": "function",
        "function": {
            "name": name,
            "description": description,
            "parameters": {
                "type": "object",
                "properties": properties,
                "required": list(properties),
            },
        },
    }


TOOL_SCHEMAS = [
    _schema("read_email",
            "Read one email in full (sender, date, subject and the whole body) by its id.",
            {"id": {"type": "integer", "description": "The email id."}}),
    _schema("search_inbox",
            "Search the inbox. Returns emails that contain every word of the text "
            "(sender name or address, subject, body or date such as 2026-12-15), "
            "newest first, with a short preview of each body; use read_email for the "
            "full text. An empty text returns all emails.",
            {"text": {"type": "string",
                      "description": "Words to search for, such as a name, a topic or an ISO date."}}),
    _schema("send_email",
            "Send an email or a reply. If the user gave only the recipient's name, "
            "look up their address with search_inbox first.",
            {"to": {"type": "string",
                    "description": "One exact recipient email address: as given by the user, "
                                   "or as found in the inbox."},
             "subject": {"type": "string", "description": "The subject line."},
             "body": {"type": "string", "description": "The message text."}}),
    _schema("delete_email", "Delete one email by its id.",
            {"id": {"type": "integer", "description": "The email id."}}),
]
