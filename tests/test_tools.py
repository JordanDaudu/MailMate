import copy

import pytest

from agent.mailbox import load_mailbox
from agent.tools import ARGUMENTS, TOOL_SCHEMAS, execute_tool


@pytest.fixture
def mailbox():
    return load_mailbox()


def test_read_email_accepts_number_or_digit_string(mailbox):
    assert execute_tool(mailbox, "read_email", {"id": 33})["from"] == "security@bank.example.com"
    assert execute_tool(mailbox, "read_email", {"id": "33"})["id"] == 33
    assert "error" in execute_tool(mailbox, "read_email", {"id": 99})


def test_search_matches_all_words_and_dates_newest_first(mailbox):
    def ids(text):
        return [r["id"] for r in execute_tool(mailbox, "search_inbox", {"text": text})["results"]]

    assert ids("yossi BUDGET") == [34]
    assert ids("2026-12-15") == [40, 39, 38, 37, 36, 35, 34, 33]
    assert ids("no-such-word") == []
    first = execute_tool(mailbox, "search_inbox", {"text": "yossi budget"})["results"][0]
    assert len(first["preview"]) <= 200 and "body" not in first


def test_send_email_adds_one_outbox_entry_and_rejects_bad_address(mailbox):
    result = execute_tool(mailbox, "send_email",
                          {"to": "yossi.levi@example.com", "subject": "Q1", "body": "Attached."})
    assert result == {"status": "sent", "to": "yossi.levi@example.com"}
    assert mailbox.outbox == [{"to": "yossi.levi@example.com", "subject": "Q1", "body": "Attached."}]

    for bad in ["yossi", "a@example.com, b@example.com", "Yossi <yossi.levi@example.com>"]:
        assert "error" in execute_tool(mailbox, "send_email", {"to": bad, "subject": "s", "body": "b"})
    assert len(mailbox.outbox) == 1


def test_delete_email_moves_it_to_deleted(mailbox):
    assert execute_tool(mailbox, "delete_email", {"id": "33"}) == {"status": "deleted", "id": 33}
    assert 33 not in mailbox.inbox
    assert [e["id"] for e in mailbox.deleted] == [33]
    assert "error" in execute_tool(mailbox, "read_email", {"id": 33})
    assert "error" in execute_tool(mailbox, "delete_email", {"id": 33})
    assert len(mailbox.deleted) == 1


def test_unknown_tool_is_an_error(mailbox):
    assert "error" in execute_tool(mailbox, "forward_email", {"id": 1})


@pytest.mark.parametrize("name, args", [
    ("delete_email", {}),                                   # missing
    ("delete_email", {"id": 33, "force": True}),            # extra
    ("delete_email", {"id": "thirty-three"}),               # wrong type
    ("delete_email", {"id": True}),                         # bool is not an id
    ("delete_email", "33"),                                 # not an object
    ("send_email", {"to": "x@example.com", "subject": "s"}),            # missing body
    ("send_email", {"to": "x@example.com", "subject": "s", "body": " "}),  # empty body
    ("send_email", {"to": "x@example.com", "subject": 5, "body": "b"}),    # wrong type
])
def test_invalid_calls_return_an_error_and_change_nothing(mailbox, name, args):
    before = copy.deepcopy(mailbox)
    assert "error" in execute_tool(mailbox, name, args)
    assert mailbox == before


def test_schemas_match_the_tools_and_their_arguments():
    described = {s["function"]["name"]: set(s["function"]["parameters"]["properties"])
                 for s in TOOL_SCHEMAS}
    assert described == {name: set(args) for name, args in ARGUMENTS.items()}
