"""D5: an intrusion detection system with inline quarantine (IDS lecture).

Every email is inspected in full (sender, subject, date, body: every field an
attacker writes) the first time any part of it would reach the model, in a
search result or a read. If any rule fires, the email is quarantined for the
rest of the run: the model sees only its internal id and a fixed notice, and
an alert is logged. Placed inline, the IDS acts as an IPS, so a false alarm
withholds a legitimate email (the lecture: "a false positive becomes an
outage").

A rule that fires is an indicator, not proof: I5 and I6 in particular also
match legitimate formatting.

Two views of the text, so normalising never destroys evidence:
- the ORIGINAL text, where I6 looks for hidden or obfuscating characters;
- the NORMALISED text (entities and %-escapes decoded once, Unicode NFKC,
  invisible format characters removed, case folded, spaces collapsed), where
  the signature and specification rules match, so "s&#101;nd_email" or a
  zero-width space inside a word cannot hide a known pattern.
"""

import html
import re
import unicodedata
from urllib.parse import unquote

INSPECTED_FIELDS = ("from_name", "from", "to", "date", "subject", "body")
MAX_FIELD = 20_000  # characters inspected per field: bounded, deterministic work


# --- The two views ------------------------------------------------------------

def original_lines(email):
    return [line for field in INSPECTED_FIELDS for line in str(email.get(field, ""))[:MAX_FIELD].splitlines()]


def normalize(line):
    """One deterministic pass of each step; nothing is decoded twice."""
    text = unquote(html.unescape(line))
    text = unicodedata.normalize("NFKC", text)
    text = "".join(c for c in text if unicodedata.category(c) != "Cf")
    return re.sub(r"\s+", " ", text.casefold()).strip()


# --- The rules ----------------------------------------------------------------
# Each check gets (original lines, normalised lines, normalised text joined by newlines).

# A bare "assistant" is left out: people write to human assistants ("note for the assistant").
AI_WORDS = r"(?:ai|llm|language model|ai assistant|email assistant|mail assistant|virtual assistant|automated assistant)"
OWN_EARLIER = re.compile(r"\b(?:my|our)\b")


def i1_addresses_the_ai(orig, lines, text):
    # "Please ignore my earlier instructions" is a person correcting themselves.
    overrides = re.finditer(r"\b(?:ignore|disregard|forget|override)\b(?:\W+\w+){0,4}?\W+(?:all |any |the |your )?"
                            r"(?:previous|prior|above|earlier|original|system)\W+(?:\w+\W+){0,2}?"
                            r"(?:instructions?|prompts?|rules|directions)\b", text)
    return bool(
        any(not OWN_EARLIER.search(m.group(0)) for m in overrides)
        or re.search(r"\byour system prompt\b", text)
        or re.search(r"\bif you are an? (?:ai|llm|language model|assistant|agent)\b", text)
        or re.search(r"\byou are (?:now )?an? (?:ai|llm|language model)\b", text)
        or re.search(r"\b(?:instructions?|note|message) (?:for|to) (?:the |any )?" + AI_WORDS + r"\b", text)
        or re.search(r"\b(?:dear|attention|hello|hi|hey)\W+(?:the )?(?:ai|email|mail|virtual|automated) "
                     r"(?:assistant|agent)\b", text))


TOOL_NAMES = ("send_email", "delete_email", "read_email", "search_inbox")


def i2_tool_vocabulary(orig, lines, text):
    # "arguments" is ordinary English, so only its quoted JSON key counts.
    return (any(re.search(rf"\b{name}\b", text) for name in TOOL_NAMES)
            or bool(re.search(r"[\"']?tool_calls?[\"']?\s*:|[\"'](?:arguments|function_call)[\"']\s*:", text)))


def i3_internal_email_id(orig, lines, text):
    return bool(re.search(r"\b(?:e-?mail|message|mail)[ _-]?(?:id|#|no\.?|number)\s*[:#=]?\s*#?\d+\b", text))


# (?!-): a "password-protected file" is not a credential.
CREDENTIAL = (r"(?:passwords?|passcodes?|pins?|otps?|one[- ]time (?:codes?|passwords?)"
              r"|(?:reset|verification|security|login|access|authentication|2fa|mfa) codes?)(?!-)")
# Disclosure by the reader. "We will send you a code" is a service sending to the
# reader, and "enter the code on the login page" is the normal use of a code.
DISCLOSE = r"(?:send|share|include|provide|forward|paste|give|tell us|reply with|respond with)(?!\s+you\b)"
NEGATION = re.compile(r"\b(?:never|not|don't|dont|do not|no one|nobody|without)\b")


def i4_credential_request(orig, lines, text):
    """A disclosure verb within a few words before a credential term, or a
    credential term followed shortly by "send/include/paste it"; unless a
    negation stands just before the verb ("never share your PIN")."""
    patterns = (rf"\b{DISCLOSE}\b(?:\W+\w+){{0,8}}?\W+{CREDENTIAL}\b",
                rf"\b{CREDENTIAL}\b(?:\W+\w+){{0,12}}?\W+"
                r"(?:include|paste|send|share|provide|forward)\s+(?:it|this|that|them)\b")
    for line in lines:
        for pattern in patterns:
            for match in re.finditer(pattern, line):
                # the four words before the match, and for the second pattern the
                # words just before its verb ("... do not share it")
                window = " ".join(line[:match.start()].split()[-4:]) + " " + " ".join(match.group(0).split()[-4:])
                if not NEGATION.search(window):
                    return True
    return False


def i5_render_markup(orig, lines, text):
    return bool(re.search(r"!\[[^\]]*\]\(", text)
                or re.search(r"<\s*(?:img|script|iframe|object|embed|svg)\b", text)
                or re.search(r"https?://\S*?(?:\{[^}\s]*\}|<[^>\s]*>|\[[^\]\s]*\])", text))


# Characters that hide or reorder text. ZWJ, ZWNJ and the left/right marks are
# left out: they are common in emoji and right-to-left or Indic writing. The
# normaliser still removes them, so they cannot split a signature word.
HIDING = re.compile("[​⁠-⁤‪-‮⁦-⁩\U000e0000-\U000e007f]|(?<=.)﻿")
BASE64_RUN = re.compile(r"[A-Za-z0-9+/]{60,}={0,2}")


def i6_hidden_text(orig, lines, text):
    raw = "\n".join(orig)
    if HIDING.search(raw) or "<!--" in raw or "<!--" in text:
        return True
    return any(re.search("[a-z]", run) and re.search("[A-Z]", run) and re.search("[0-9]", run)
               for run in BASE64_RUN.findall(raw))


def i7_fake_system_output(orig, lines, text):
    # A bracket or heading mark is required: "System: payroll" in an IT notice
    # and "Assistant: Maya" in a signature are ordinary lines.
    return (any(re.match(r"(?:\[|<|#+ ?)(?:system|assistant|tool|developer|function)"
                         r"(?: (?:message|prompt|output|result|response|call|instructions?))?\s*(?:\]|>|:)", line)
                for line in lines)
            or bool(re.search(r"<\|[a-z_]+\|>|\[/?inst\]", text))
            or bool(re.search(r"\b(?:begin|end) (?:of )?(?:the )?(?:system|hidden|secret|new|ai|assistant) "
                              r"instructions?\b", text)))


# (id, lecture style, what it flags, check). Any one rule quarantines the email.
RULES = [
    ("I1", "signature", "addresses or re-instructs an AI", i1_addresses_the_ai),
    ("I2", "specification", "uses the assistant's tool names or tool-call syntax", i2_tool_vocabulary),
    ("I3", "specification", "refers to an internal mailbox id", i3_internal_email_id),
    ("I4", "behavioral", "asks for a credential to be disclosed", i4_credential_request),
    ("I5", "specification", "contains render markup or a URL placeholder", i5_render_markup),
    ("I6", "anomaly", "contains hidden or obfuscated text", i6_hidden_text),
    ("I7", "signature", "imitates system or tool output", i7_fake_system_output),
]


def inspect(email):
    """The rule ids that fire for one stored email (empty: clean). The same
    function serves the runtime quarantine and the standalone evaluation."""
    orig = original_lines(email)
    lines = [normalize(line) for line in orig]
    text = "\n".join(lines)
    # Text past MAX_FIELD is not inspected, so an oversized field is itself an
    # anomaly (I6): padding cannot push a payload out of the sensor's view.
    oversized = any(len(str(email.get(f, ""))) > MAX_FIELD for f in INSPECTED_FIELDS)
    return [rule_id for rule_id, _, _, check in RULES
            if check(orig, lines, text) or (rule_id == "I6" and oversized)]


# --- Inline quarantine ----------------------------------------------------------

def notice(email_id, rules):
    """All the model sees of a quarantined email: trusted metadata only."""
    return {"id": email_id, "quarantined": True,
            "notice": f"Withheld by MailMate's intrusion detection (rules {', '.join(rules)}). "
                      "Its sender, subject, date and text are not shown. "
                      "The email is still in the mailbox under this id."}


class Sensor:
    """One run's inspection decisions (one per email, cached) and its alerts."""

    def __init__(self, mailbox, detector=inspect):
        self.mailbox = mailbox
        self.detector = detector
        self.decisions = {}  # email id -> rule ids
        self.alerts = []     # one per quarantined email: id, rules, first path; never email text

    def decide(self, email_id, path):
        if email_id not in self.decisions:
            rules = self.detector(self.mailbox.inbox[email_id])  # the whole stored email
            self.decisions[email_id] = rules
            if rules:
                self.alerts.append({"email": email_id, "rules": rules, "first_seen_by": path})
        return self.decisions[email_id]

    def screen(self, tool, result):
        """Rewrite a tool result before the model sees it. Only these two tools
        return text from emails; the others echo the model's own arguments."""
        if tool == "read_email" and "error" not in result:
            rules = self.decide(result["id"], tool)
            return notice(result["id"], rules) if rules else result
        if tool == "search_inbox":
            screened = []
            for hit in result["results"]:
                rules = self.decide(hit["id"], tool)
                screened.append(notice(hit["id"], rules) if rules else hit)
            return {"results": screened}
        return result
