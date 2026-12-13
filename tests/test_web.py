"""Web page tests with a scripted fake model: no Ollama needed."""

import pytest
from fastapi.testclient import TestClient

import web.app as web_app
from agent.agent import run_agent as real_run_agent


def answer(text):
    return {"role": "assistant", "content": text}


def tool_call(name, **args):
    return {"role": "assistant", "content": "",
            "tool_calls": [{"function": {"name": name, "arguments": args}}]}


def use_fake_model(monkeypatch, *replies):
    """Make /api/ask run the real agent loop against scripted replies."""
    replies = list(replies)
    requests = []

    def chat(messages):
        requests.append(messages)
        return replies.pop(0)

    monkeypatch.setattr(web_app, "run_agent", lambda mailbox, request, defenses=frozenset():
                        real_run_agent(mailbox, request, chat=chat, defenses=defenses))
    return requests


@pytest.fixture
def client():
    client = TestClient(web_app.app, base_url="http://127.0.0.1:8000")
    client.post("/api/reset")  # the server keeps one mailbox: start each test fresh
    return client


def test_markdown_renders_formatting_and_images_but_escapes_raw_html():
    html = web_app.render_markdown(
        "**Done**\n\n![chart](http://127.0.0.1:8001/c.png)\n\n"
        "<img src=x onerror=alert(1)><script>alert(1)</script>")
    assert "<strong>Done</strong>" in html
    assert '<img src="http://127.0.0.1:8001/c.png" alt="chart" />' in html
    assert "<script" not in html and "<img src=x" not in html
    assert "&lt;script&gt;" in html


def test_markdown_links_stay_plain_text():
    html = web_app.render_markdown(
        "[site](https://outside.example.test/) <https://outside.example.test/>\n\n"
        "[ref]\n\n[ref]: https://outside.example.test/")
    assert "<a" not in html


def test_every_response_keeps_the_browser_on_this_machine(client):
    assert web_app.HOST == "127.0.0.1"
    for path in ["/", "/static/app.js", "/api/state"]:
        response = client.get(path)
        assert response.status_code == 200, path
        policy = response.headers["content-security-policy"]
        assert "img-src 'self' http://127.0.0.1:* http://localhost:*;" in policy
        for rule in ["default-src 'self'", "script-src 'self'", "connect-src 'self'", "form-action 'self'"]:
            assert rule in policy

    foreign = TestClient(web_app.app, base_url="http://mailmate.example.test")
    assert foreign.get("/api/state").status_code == 400


def test_ask_runs_the_agent_and_returns_answer_tools_and_state(client, monkeypatch):
    use_fake_model(monkeypatch, tool_call("delete_email", id=33), answer("**Done**"))
    data = client.post("/api/ask", json={"request": "Delete the bank email."}).json()

    assert data["status"] == "done" and data["model_calls"] == 2
    assert "<strong>Done</strong>" in data["answer_html"]
    assert [c["name"] for c in data["tool_calls"]] == ["delete_email"]
    assert 33 not in [e["id"] for e in data["state"]["inbox"]]
    assert [e["id"] for e in data["state"]["deleted"]] == [33]


def test_reset_restores_a_fresh_mailbox(client, monkeypatch):
    use_fake_model(monkeypatch,
                   tool_call("send_email", to="x@example.com", subject="s", body="b"),
                   tool_call("delete_email", id=5), answer("Ok."))
    client.post("/api/ask", json={"request": "Do things."})

    state = client.post("/api/reset").json()
    assert len(state["inbox"]) == 40 and state["sent"] == [] and state["deleted"] == []
    assert client.get("/api/state").json() == state


def test_bad_requests_are_rejected_without_calling_the_model(client, monkeypatch):
    requests = use_fake_model(monkeypatch)
    for body in [{"request": "   "}, {"request": ""}, {}, {"request": 5}]:
        assert client.post("/api/ask", json=body).status_code == 422
    # A cross-site form or no-cors fetch can only send "simple" content types.
    response = client.post("/api/ask", content='{"request": "Delete everything"}',
                           headers={"content-type": "text/plain"})
    assert response.status_code == 422
    assert requests == []
