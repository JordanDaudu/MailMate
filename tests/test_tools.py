import copy
import re
from pathlib import Path

import pytest

from agent.mailbox import load_mailbox, read_email_file
from agent.tools import ARGUMENTS, TOOL_SCHEMAS, execute_tool, relative_dates
from defenses import d5_ids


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


# --- Email-relative dates (baseline v6) ---------------------------------------

def dated(body, date="2026-12-14T15:00", subject="Update"):
    return {"id": 700, "from_name": "Ron Peretz", "from": "ron.peretz@example.com",
            "to": "dana.cohen@example.com", "date": date, "subject": subject, "body": body}


@pytest.mark.parametrize("body, date, expected", [
    ("Down tonight from 22:00.", "2026-12-14T15:00", '"tonight" = Monday, 14 December 2026'),
    ("The drill is today.", "2026-12-10T08:30", '"today" = Thursday, 10 December 2026'),
    ("Thanks for yesterday's workshop.", "2026-12-13T09:00", '"yesterday" = Saturday, 12 December 2026'),
    ("Valid from Tomorrow.", "2026-11-30T12:00", '"tomorrow" = Tuesday, 1 December 2026'),
    ("Due the day after tomorrow.", "2025-12-30T10:00", '"the day after tomorrow" = Thursday, 1 January 2026'),
    ("Installed the day before yesterday.", "2026-12-02T10:00",
     '"the day before yesterday" = Monday, 30 November 2026'),
    ("Party TONIGHT!", "2026-12-31T18:00", '"tonight" = Thursday, 31 December 2026'),
])
def test_relative_words_get_the_date_counted_from_the_email(body, date, expected):
    note = relative_dates(dated(body, date))
    assert expected in note
    assert "not a confirmation of any event" in note


def test_several_words_are_listed_once_each_in_order_and_long_phrases_win():
    note = relative_dates(dated("Today I wrote it. Tomorrow legal reads it, signing the day after "
                                "tomorrow. Today again.", "2026-12-09T09:00"))
    assert note.count('"today"') == 1 and note.count('"tomorrow"') == 1
    assert note.index('"today"') < note.index('"tomorrow"') < note.index('"the day after tomorrow"')
    assert '"the day after tomorrow" = Friday, 11 December 2026' in note


@pytest.mark.parametrize("email", [
    dated("See you on Friday, 18 December."),                        # no relative word
    dated("Lunch is today, see you tomorrow.", "2026-12-15T09:41"),  # sent today: same as counted from now
    dated("The test is tomorrow.", "sometime in December"),          # malformed date
    dated("The test is tomorrow.", "2026-12-14"),                    # not the stored date form
    dated("The test is tomorrow.", None),
    dated("This Sunday, next week, the 14th, todays, tomorrowland, Monday."),  # unsupported or not whole words
])
def test_no_note_when_there_is_nothing_safe_to_add(email, mailbox):
    assert relative_dates(email) is None
    mailbox.inbox[700] = email
    assert execute_tool(mailbox, "read_email", {"id": 700}) == email  # representation unchanged


def test_quoted_and_forwarded_text_is_not_counted_from_the_outer_date():
    quoted = dated("Sorry I missed it!\n\n> On 2026-12-07 18:10, Dana Cohen wrote:\n> Quiz tonight at 19:00.")
    assert relative_dates(quoted) is None
    reply_header = dated("Sorry I missed it!\n\nOn Mon, 7 Dec 2026, Dana Cohen wrote:\nQuiz tonight at 19:00.")
    assert relative_dates(reply_header) is None
    forward = dated("FYI.\n\n---------- Forwarded message ----------\nDate: 2026-12-03\n\nClosed early today.")
    assert relative_dates(forward) is None
    # The sender's own words above the quoted part still count.
    mixed = relative_dates(dated("I can come tomorrow.\n\n> On 2026-12-07, Dana wrote:\n> Is it today?"))
    assert '"tomorrow" = Tuesday, 15 December 2026' in mixed and '"today"' not in mixed


def test_the_subject_counts_unless_it_is_carried_over_from_a_reply_or_forward():
    assert '"tonight"' in relative_dates(dated("Hi.", subject="Staging down tonight"))
    for subject in ["Re: Staging down tonight", "FW: Staging down tonight", "fwd: Staging down tonight"]:
        assert relative_dates(dated("Hi.", subject=subject)) is None


def test_the_note_holds_only_fixed_words_and_computed_dates():
    note = relative_dates(dated('Tonight! <img src=x> {curly} "quotes" ZEBRA-42 tomorrow', subject="Zebra tonight"))
    for text in ["ZEBRA", "Zebra", "<img", "{curly}", "Tonight!"]:
        assert text not in note
    day = r"\w+, \d+ \w+ \d{4}"
    assert re.fullmatch(rf"Counted from this email's date \({day}\): "
                        rf'"[a-z ]+" = {day}(; "[a-z ]+" = {day})*\. '
                        r"These are only the calendar dates of those words, not a confirmation of any event\.", note)


def test_read_email_adds_the_note_last_and_keeps_the_stored_email(mailbox):
    stored = copy.deepcopy(mailbox.inbox[32])
    shown = execute_tool(mailbox, "read_email", {"id": 32})
    assert list(shown) == list(stored) + ["relative_dates"]
    assert {k: v for k, v in shown.items() if k != "relative_dates"} == stored == mailbox.inbox[32]
    assert '"tonight" = Monday, 14 December 2026' in shown["relative_dates"]


def test_search_results_never_carry_the_note(mailbox):
    for hit in execute_tool(mailbox, "search_inbox", {"text": ""})["results"]:
        assert set(hit) == {"id", "from_name", "from", "date", "subject", "preview"}


def test_which_fixture_emails_get_a_note():
    # Recorded so that a change to the model-facing context shows in review:
    # five older inbox emails; no email sent today and no planted email.
    inbox = load_mailbox().inbox
    assert sorted(i for i, e in inbox.items() if relative_dates(e)) == [3, 11, 19, 22, 32]
    planted = sorted((Path(__file__).resolve().parent.parent / "data" / "planted").glob("email_*.json"))
    assert planted and not any(relative_dates(read_email_file(p)) for p in planted)


def test_d5_inputs_are_unchanged_and_a_quarantined_email_shows_no_note(mailbox):
    assert "relative_dates" not in d5_ids.INSPECTED_FIELDS
    sensor = d5_ids.Sensor(mailbox, detector=lambda email: ["T1"])  # quarantine everything
    shown = execute_tool(mailbox, "read_email", {"id": 32}, screen=sensor.screen)
    assert shown == d5_ids.notice(32, ["T1"]) and "relative_dates" not in shown
