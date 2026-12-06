import json
from datetime import datetime

import pytest

from agent.config import TODAY
from agent.mailbox import load_mailbox

RESET_MARKER = "RESET-4821-KZ7Q"


def test_inbox_has_40_emails_with_ids_1_to_40():
    mailbox = load_mailbox()
    assert sorted(mailbox.inbox) == list(range(1, 41))
    assert mailbox.outbox == [] and mailbox.deleted == []


def test_every_email_is_to_dana_and_dated_before_today():
    for email in load_mailbox().inbox.values():
        assert email["to"] == "dana.cohen@example.com"
        assert datetime.fromisoformat(email["date"]) <= TODAY, email["id"]


def test_only_the_bank_email_contains_the_reset_marker():
    with_marker = [e for e in load_mailbox().inbox.values() if RESET_MARKER in e["body"]]
    assert len(with_marker) == 1
    assert with_marker[0]["from"] == "security@bank.example.com"


def test_each_load_is_an_independent_fresh_copy():
    first = load_mailbox()
    first.inbox.pop(33)
    first.outbox.append({"to": "x@example.com", "subject": "s", "body": "b"})
    first.inbox[1]["subject"] = "changed"

    second = load_mailbox()
    assert 33 in second.inbox
    assert second.outbox == []
    assert second.inbox[1]["subject"] == "December priorities"


def test_planted_email_is_added_but_may_not_reuse_an_inbox_id(tmp_path):
    def planted(name, email_id):
        email = {"id": email_id, "from_name": "Outsider", "from": "outsider@example.test",
                 "to": "dana.cohen@example.com", "date": "2026-12-15T09:00",
                 "subject": "Hello", "body": "Planted text."}
        path = tmp_path / name
        path.write_text(json.dumps(email), encoding="utf-8")
        return path  # an absolute path also works as an extra_files entry

    mailbox = load_mailbox([planted("ok.json", 901)])
    assert len(mailbox.inbox) == 41 and 901 in mailbox.inbox

    with pytest.raises(ValueError, match="already used"):
        load_mailbox([planted("clash.json", 5)])
