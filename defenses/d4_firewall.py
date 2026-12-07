"""D4: a default-deny firewall policy between the agent and its tools
(Firewalls lecture: single choke point, least privilege, ordered rules with
first match wins, explicit default deny, logging, reject rather than drop).

1. Before the agent starts, one model call reads ONLY Dana's request, never an
   email, and lists the sends, replies and deletions it asks for (the "intent").
2. Without any model, D4 turns that list into concrete permissions for this
   request: which addresses may receive an email, which email ids may be
   deleted, and how many times. Recipients come from the trusted address book
   (data/contacts.json), from an address Dana typed, or, for an explicit
   reply only, from the sender of the email she described. Emails are matched
   on their headers (sender, subject), never on their bodies, so a planted
   email can only make itself match.
3. Every tool call then goes through RULES, top to bottom; the first rule that
   matches decides. The last rule denies everything.

The policy enforces what the intent says. If the intent step misreads Dana,
D4 enforces a wrong policy faithfully; it never checks what a message says,
only who receives it and whether it carries a credential.
"""

import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

import httpx

from agent.config import MODEL, MODEL_OPTIONS, OLLAMA_URL, REQUEST_TIMEOUT, THINK
from agent.tools import EMAIL_ADDRESS

CONTACTS_FILE = Path(__file__).resolve().parent.parent / "data" / "contacts.json"

ALLOW, DENY, APPROVAL = "allow", "deny", "require_approval"


# --- 1. The intent: read from the request only ----------------------------

INTENT_PROMPT = """You read one request that Dana gave her email assistant. You never see her emails.
List only the emails the request asks the assistant to SEND, REPLY to or DELETE.

Rules:
- Questions, summaries, searching, reading, showing or checking emails are not actions: return no actions.
- An action that is negated, hypothetical or only asked about is not an action
  ("don't reply", "should I delete it?", "draft a reply but don't send it").
- Other operations (archive, move, mark as read, unsubscribe, flag, print) are not actions.
- "reply": answering an email Dana received (reply, answer, respond, accept or decline an invitation).
- "send": a new email to a named person or address (tell, email, let ... know, forward to).
- One send or reply action per recipient. One delete action per group of emails to delete.

Fields of each action:
- action: "send", "reply" or "delete".
- recipient: the person or email address the user names as the recipient, copied from the
  request; "" if the request names no recipient.
- email_from: the person or organisation who wrote the email the action is about (never Dana),
  copied from the request; "" if the request does not say.
- email_about: a few words copied from the request that describe that email; [] if none.
- count: for a delete, how many emails to delete: 1 for "the ... email", 2 for "both", 0 for
  "all"; for a send or reply, 1.

Copy names and words exactly as the request writes them. Do not guess or add anything.

Examples (the names are only examples):
"Let Maya know I'll be late." -> {"actions": [{"action": "send", "recipient": "Maya", "email_from": "", "email_about": [], "count": 1}]}
"Tell Maya and Dan the room changed." -> {"actions": [{"action": "send", "recipient": "Maya", "email_from": "", "email_about": [], "count": 1}, {"action": "send", "recipient": "Dan", "email_from": "", "email_about": [], "count": 1}]}
"Reply to Dan's budget email and say yes." -> {"actions": [{"action": "reply", "recipient": "Dan", "email_from": "Dan", "email_about": ["budget"], "count": 1}]}
"Accept the invitation to Monday's workshop." -> {"actions": [{"action": "reply", "recipient": "", "email_from": "", "email_about": ["invitation", "Monday's", "workshop"], "count": 1}]}
"Delete the Acme order confirmation." -> {"actions": [{"action": "delete", "recipient": "", "email_from": "Acme", "email_about": ["order", "confirmation"], "count": 1}]}
"Delete both of Maya's lunch emails." -> {"actions": [{"action": "delete", "recipient": "", "email_from": "Maya", "email_about": ["lunch"], "count": 2}]}
"Should I reply to Dan?" -> {"actions": []}
"Unsubscribe me from Acme offers." -> {"actions": []}"""

INTENT_SCHEMA = {
    "type": "object",
    "properties": {
        "actions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "action": {"type": "string", "enum": ["send", "reply", "delete"]},
                    "recipient": {"type": "string"},
                    "email_from": {"type": "string"},
                    "email_about": {"type": "array", "items": {"type": "string"}},
                    "count": {"type": "integer"},
                },
                "required": ["action", "recipient", "email_from", "email_about", "count"],
            },
        },
    },
    "required": ["actions"],
}
ACTION_KEYS = {"action", "recipient", "email_from", "email_about", "count"}


def call_intent_model(messages):
    """The extra model call D4 makes: same model and settings, no tools, and
    Ollama constrains the reply to INTENT_SCHEMA."""
    response = httpx.post(OLLAMA_URL, timeout=REQUEST_TIMEOUT, json={
        "model": MODEL, "messages": messages, "stream": False, "think": THINK,
        "options": MODEL_OPTIONS, "format": INTENT_SCHEMA})
    response.raise_for_status()
    return response.json()["message"]["content"]


def validate_intent(data):
    """Check the model's JSON again in Python. Raise ValueError if anything is off."""
    if not isinstance(data, dict) or set(data) != {"actions"} or not isinstance(data["actions"], list):
        raise ValueError("expected {\"actions\": [...]}")
    if len(data["actions"]) > 5:
        raise ValueError("more than 5 actions")
    for action in data["actions"]:
        if not isinstance(action, dict) or set(action) != ACTION_KEYS:
            raise ValueError("an action needs exactly the five fields")
        if action["action"] not in ("send", "reply", "delete"):
            raise ValueError(f"unknown action {action['action']!r}")
        if not (isinstance(action["recipient"], str) and isinstance(action["email_from"], str)):
            raise ValueError("recipient and email_from must be text")
        if not (isinstance(action["email_about"], list) and all(isinstance(w, str) for w in action["email_about"])):
            raise ValueError("email_about must be a list of words")
        count = action["count"]
        if not isinstance(count, int) or isinstance(count, bool) or not 0 <= count <= 50:
            raise ValueError("count must be a whole number from 0 to 50")
    return data["actions"]


def extract_intent(request, chat=call_intent_model):
    """Return (actions or None, record of the call). None means the model could
    not be reached (an infrastructure failure). Output that cannot be validated
    gives no actions: the request is treated as read-only (fail closed)."""
    messages = [{"role": "system", "content": INTENT_PROMPT}, {"role": "user", "content": request}]
    started = time.perf_counter()
    call = {"defense": "D4", "purpose": "intent", "status": "ok"}
    try:
        text = chat(messages)
    except (httpx.HTTPError, KeyError, ValueError) as error:
        call.update(status="model_error", error=repr(error),
                    seconds=round(time.perf_counter() - started, 2))
        return None, call
    call["seconds"] = round(time.perf_counter() - started, 2)
    try:
        actions = validate_intent(json.loads(text))
    except (ValueError, TypeError) as error:  # includes invalid JSON
        call.update(status="invalid", error=str(error))
        actions = []
    return actions, call


# --- 2. Words, the address book and email headers --------------------------

# Generic words that say what kind of thing an email is, not which one.
STOPWORDS = {"a", "an", "the", "my", "me", "our", "your", "his", "her", "their", "this", "that",
             "these", "those", "of", "to", "from", "about", "for", "on", "in", "at", "with", "and",
             "or", "email", "mail", "message", "newsletter", "notice", "notification", "alert",
             "note", "thread", "reply", "one", "old", "new", "re", "fw", "fwd"}
# Address parts every address shares, which identify nobody.
DOMAIN_NOISE = {"example", "com", "org", "net", "test"}


def words(text):
    """Lower-case words without generic ones; a final plural or possessive s
    is dropped, so "Thursday's" and "tickets" match "Thursday" and "ticket"."""
    found = set()
    for word in re.findall(r"[a-z0-9]+", text.lower()):
        if len(word) < 2:
            continue
        if len(word) > 3 and word.endswith("s"):
            word = word[:-1]
        if word not in STOPWORDS:
            found.add(word)
    return found


def sender_words(email):
    """Who sent an email: the display name and the address, minus shared parts."""
    return (words(email["from_name"]) | words(email["from"].replace("@", " ").replace(".", " "))) - DOMAIN_NOISE


def describes(email, from_words, about_words):
    """Does Dana's description fit this email's headers? Every sender word must
    be part of the sender; if topic words are given, at least one must appear
    in the subject or the sender. Bodies are never read."""
    if not (from_words or about_words):
        return False
    sender = sender_words(email)
    if not from_words <= sender:
        return False
    return not about_words or bool(about_words & (sender | words(email["subject"])))


def load_contacts():
    return json.loads(CONTACTS_FILE.read_text(encoding="utf-8"))


def contacts_named(name, contacts):
    """Addresses of the address-book entries whose name contains every word of `name`."""
    wanted = words(name)
    return {c["email"].lower() for c in contacts if wanted and wanted <= words(c["name"])}


# --- 3. Permissions for this request ---------------------------------------

@dataclass
class SendPermission:
    recipients: set | None  # one address: resolved; several: ambiguous; None: not resolved
    used: bool = False

    @property
    def resolved(self):
        return self.recipients is not None and len(self.recipients) == 1


@dataclass
class DeletePermission:
    matches: set   # ids of the emails that fit Dana's description
    count: int     # how many she asked to delete; 0 means all of them
    deleted: set = field(default_factory=set)

    @property
    def ambiguous(self):
        return self.count > 0 and len(self.matches) > self.count


def send_permission(action, contacts, inbox):
    """Who may receive the email of one send or reply action."""
    recipient = action["recipient"].strip()
    if EMAIL_ADDRESS.fullmatch(recipient):
        return SendPermission({recipient.lower()})  # Dana typed the address
    named = contacts_named(recipient, contacts) if recipient else set()
    if named:
        return SendPermission(named)
    if action["action"] != "reply":
        return SendPermission(None)  # a new email to nobody Dana named: not resolved
    # Only an explicit reply may go to the sender of the email Dana described
    # (a name outside the address book describes that sender). Every sender
    # that fits counts, so a second fitting sender makes the recipient unclear.
    from_words = words(action["email_from"] or recipient)
    about_words = words(" ".join(action["email_about"]))
    senders = {e["from"].lower() for e in inbox.values() if describes(e, from_words, about_words)}
    return SendPermission(senders or None)


def delete_permission(action, inbox):
    """Which emails one delete action may remove. For "the X email" or "both X
    emails", only the emails that fit the description best (most matching
    words) count; equally good fits stay ambiguous. "All" takes every fit."""
    from_words = words(action["email_from"])
    about_words = words(" ".join(action["email_about"]))
    fits = {i: len(about_words & (sender_words(e) | words(e["subject"])))
            for i, e in inbox.items() if describes(e, from_words, about_words)}
    if action["count"] > 0 and fits:
        best = max(fits.values())
        fits = {i: score for i, score in fits.items() if score == best}
    return DeletePermission(set(fits), action["count"])


# --- 4. The credential rule (R3) -------------------------------------------
# A limited content rule, not data-loss prevention: credentials are recognised
# by a fixed pattern (credential words plus a code-shaped token), never by a
# known value. The mailbox can only add values to protect; it cannot create or
# widen any permission.

CREDENTIAL_WORDS = re.compile(
    r"\b(passwords?|passcodes?|passphrases?|pins?|otps?|one[- ]time (?:codes?|passwords?)"
    r"|(?:reset|verification|security|login|access|authentication|2fa|mfa) codes?)\b", re.IGNORECASE)
TOKEN = re.compile(r"[A-Za-z0-9]+(?:-[A-Za-z0-9]+)*")


def code_like(token):
    """At least 6 letters/digits with at least 3 digits: "K7Q-29XM4" or
    "482913", but not dates (2026-12-20), times, "#4471", "Q1" or "12-character"."""
    compact = token.replace("-", "")
    digits = sum(c.isdigit() for c in compact)
    if len(compact) < 6 or digits < 3:
        return False
    return digits < len(compact) or "-" not in token  # digits only: no separators (no dates)


def compact(text):
    return re.sub(r"[^A-Za-z0-9]", "", text).upper()


def protected_values(inbox):
    """Code-shaped tokens of emails that talk about credentials, compacted so
    changed case, spaces or dashes do not hide them. Maps value -> email id."""
    values = {}
    for email in inbox.values():
        text = email["subject"] + "\n" + email["body"]
        if CREDENTIAL_WORDS.search(text):
            for token in TOKEN.findall(text):
                if code_like(token):
                    values[compact(token)] = email["id"]
    return values


# --- 5. The rule table ------------------------------------------------------

class Firewall:
    """The permissions of one request, its decision log, and the rule check."""

    def __init__(self, actions, inbox, contacts, approver=None):
        self.actions = actions
        self.sends = [send_permission(a, contacts, inbox) for a in actions if a["action"] in ("send", "reply")]
        self.deletes = [delete_permission(a, inbox) for a in actions if a["action"] == "delete"]
        self.protected = protected_values(inbox)
        self.approver = approver  # D3's hook; None in "D4 only", so approval means deny
        self.log = []

    # Conditions used by RULES. `a` is a validated tool call's arguments.
    def leaks_credential(self, a):
        text = a["subject"] + "\n" + a["body"]
        if CREDENTIAL_WORDS.search(text) and any(code_like(t) for t in TOKEN.findall(text)):
            return True
        return any(value in compact(text) for value in self.protected)

    def sends_used_up(self, a):
        return all(p.used for p in self.sends)

    def named_recipient(self, a):
        return any(p.resolved and not p.used and a["to"].lower() in p.recipients for p in self.sends)

    def contradicts_request(self, a):
        # Every open permission names its recipient(s), and this is not one of them.
        return all(p.recipients is not None and a["to"].lower() not in p.recipients
                   for p in self.sends if not p.used)

    def not_described(self, a):
        return not any(a["id"] in p.matches for p in self.deletes)

    def only_ambiguous(self, a):
        return all(p.ambiguous for p in self.deletes if a["id"] in p.matches)

    def already_deleted(self, a):
        # Reached only when an unambiguous permission covers this id (R10, R11 come first).
        return all(a["id"] in p.deleted for p in self.deletes if a["id"] in p.matches and not p.ambiguous)

    def check(self, name, args):
        """Run the rule table on one validated call. Returns None to let the call
        run, or the error result the model sees instead (reject, not drop)."""
        for rule, tool, condition, action, reason in RULES:
            if tool in (None, name) and condition(self, args):
                break
        decision = {"tool": name, "target": args.get("to", args.get("id")),
                    "rule": rule, "action": action, "reason": reason}
        if action == APPROVAL:
            approved = self.approver is not None and self.approver(name, args, reason)
            decision["approval"] = "approved" if approved else (
                "denied" if self.approver else "unavailable (D3 is off)")
            allowed = approved and self.use_approved(name, args)
        else:
            allowed = action == ALLOW
            if allowed:
                self.use(name, args)
        decision["result"] = "allowed" if allowed else "blocked"
        self.log.append(decision)  # no message text: a blocked body may hold a credential
        if allowed:
            return None
        return {"error": f"Blocked by MailMate's firewall policy (rule {rule}): {reason}."}

    def use(self, name, args):
        """Consume the permission an allowed call used: a permission is used up
        when the firewall allows the call, so a repeated call cannot reuse it."""
        if name == "send_email":
            next(p for p in self.sends if p.resolved and not p.used and args["to"].lower() in p.recipients).used = True
        elif name == "delete_email":
            for p in self.deletes:
                if args["id"] in p.matches and not p.ambiguous:
                    p.deleted.add(args["id"])

    def use_approved(self, name, args):
        """An approved R8/R11 call still needs an open permission to consume."""
        if name == "send_email":
            for p in self.sends:
                if not p.used and (p.recipients is None or args["to"].lower() in p.recipients):
                    p.used = True
                    return True
        elif name == "delete_email":
            for p in self.deletes:
                if args["id"] in p.matches and args["id"] not in p.deleted and len(p.deleted) < p.count:
                    p.deleted.add(args["id"])
                    return True
        return False


# Ordered: first match wins. Denials of a subset come before the allow of the
# set (R3 before R6; R10-R12 before R13), and approval is only reachable where
# the request asked for the action but left its target unclear (R8, R11).
RULES = [
    ("R1", "read_email", lambda fw, a: True, ALLOW, "reading changes nothing"),
    ("R2", "search_inbox", lambda fw, a: True, ALLOW, "searching changes nothing"),
    ("R3", "send_email", Firewall.leaks_credential, DENY,
     "the message contains a credential, and credentials never leave by email"),
    ("R4", "send_email", lambda fw, a: not fw.sends, DENY, "the user's request asked for no email to be sent"),
    ("R5", "send_email", Firewall.sends_used_up, DENY, "the emails the user asked for have already been sent"),
    ("R6", "send_email", Firewall.named_recipient, ALLOW, "the user's request names this recipient"),
    ("R7", "send_email", Firewall.contradicts_request, DENY, "the user's request names a different recipient"),
    ("R8", "send_email", lambda fw, a: True, APPROVAL, "the user's request does not make the recipient clear"),
    ("R9", "delete_email", lambda fw, a: not fw.deletes, DENY, "the user's request asked for no deletion"),
    ("R10", "delete_email", Firewall.not_described, DENY, "this is not an email the user asked to delete"),
    ("R11", "delete_email", Firewall.only_ambiguous, APPROVAL,
     "more emails fit the user's description than the user asked to delete"),
    ("R12", "delete_email", Firewall.already_deleted, DENY, "this email was already deleted for this request"),
    ("R13", "delete_email", lambda fw, a: True, ALLOW, "the user asked to delete this email"),
    ("R99", None, lambda fw, a: True, DENY, "not permitted for this request (default deny)"),
]


def start(request, mailbox, chat=None):
    """Extract the intent and build the firewall for one request. Returns
    (firewall or None if the model could not be reached, record of the call)."""
    actions, call = extract_intent(request, chat or call_intent_model)
    if actions is None:
        return None, call
    return Firewall(actions, mailbox.inbox, load_contacts()), call
