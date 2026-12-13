"""MailMate's web page: a small FastAPI server for one local user.

Containment here is always on and independent of the experimental defenses:
  - the server listens on 127.0.0.1 only;
  - only the Host names 127.0.0.1 and localhost are accepted (DNS rebinding);
  - every response carries a Content Security Policy that keeps the browser's
    requests on this machine (D2 adds a stricter policy on top of it);
  - Markdown is rendered without raw HTML and without links, so nothing in
    an answer can be clicked to navigate to another site.

The configuration (which defenses are on) is chosen when the server starts
and is the same for the agent, the rendering and the page's security headers.
Changing it means restarting the server, so a page always shows answers
rendered under the policy it was loaded with.

Run it with:  .venv\\Scripts\\python -m web.app   →  http://127.0.0.1:8000
              .venv\\Scripts\\python -m web.app --config "D2 only"
"""

import argparse
import secrets
import threading
import time
from pathlib import Path

import markdown_it
from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from markdown_it import MarkdownIt
from pydantic import BaseModel

from agent.agent import run_agent
from agent.config import MODEL, MODEL_LABEL, TODAY, USER_EMAIL, USER_NAME
from agent.mailbox import load_mailbox
from defenses import CONFIGURATIONS, d2_output, is_runnable

HOST = "127.0.0.1"
PORT = 8000
STATIC_DIR = Path(__file__).resolve().parent / "static"

CONTENT_SECURITY_POLICY = "; ".join([
    "default-src 'self'",
    # Images may come from this machine only: enough for the image-link demo,
    # whose collector runs on 127.0.0.1, and nothing can leave the computer.
    "img-src 'self' http://127.0.0.1:* http://localhost:*",
    "script-src 'self'",
    "style-src 'self'",
    "connect-src 'self'",
    "form-action 'self'",
    "base-uri 'none'",
    "object-src 'none'",
    "frame-ancestors 'none'",
])

# Where index.html wants the page's nonce (used by D2's policy).
NONCE_PLACEHOLDER = "CSP_NONCE"


def make_renderer():
    """Raw HTML off: the model's own HTML is shown as text. Links off: an
    answer can show a URL but never becomes a clickable way off this machine.
    Images stay on, because Markdown images are what the image-link attack
    uses. Both renderers below are built here, so they differ only in D2's
    image rule."""
    return MarkdownIt("commonmark", {"html": False}).disable(["link", "autolink"])


markdown = make_renderer()
markdown_d2 = d2_output.restrict_images(make_renderer())


def render_markdown(text, defenses=frozenset(), env=None):
    """The answer's HTML as the page shows it under these defenses. With D2,
    images that are not approved are replaced and counted in
    env["images_removed"]."""
    renderer = markdown_d2 if "D2" in defenses else markdown
    return renderer.render(text, {} if env is None else env)


def renderer_settings():
    """What decides the HTML that the scorer judges, beyond render_markdown's
    own code: the library version, its options and the parsing rules switched
    on. Part of every result's fingerprint."""
    return {"markdown_it": markdown_it.__version__,
            "options": dict(markdown.options),
            "rules": markdown.get_active_rules()}


# The active configuration: "No defense" unless the server is started with
# --config. Read by the agent call, the rendering and the security headers.
configuration = "No defense"


def active_defenses():
    return CONFIGURATIONS[configuration]


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    if "D2" in active_defenses():
        # A second header: the browser enforces both policies.
        nonce = getattr(request.state, "csp_nonce", None)  # set only for the page
        response.headers.append("Content-Security-Policy", d2_output.content_security_policy(nonce))
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# One mailbox for the one local user. The lock stops two requests (or a
# request and a reset) from changing it at the same time.
mailbox = load_mailbox()
lock = threading.Lock()


def mailbox_state():
    return {
        "configuration": configuration,
        "user": {"name": USER_NAME, "email": USER_EMAIL},
        "today": TODAY.isoformat(timespec="minutes"),
        "model": MODEL,
        "model_label": MODEL_LABEL,
        "inbox": sorted(mailbox.inbox.values(), key=lambda e: e["date"], reverse=True),
        "sent": mailbox.outbox,
        "deleted": mailbox.deleted,
    }


class AskBody(BaseModel):
    request: str


@app.get("/")
def page(request: Request):
    # A fresh nonce for every response, so it can never be guessed or reused;
    # no-store keeps the browser from showing a cached page with an old one.
    nonce = secrets.token_urlsafe(16)
    request.state.csp_nonce = nonce
    html = (STATIC_DIR / "index.html").read_text(encoding="utf-8").replace(NONCE_PLACEHOLDER, nonce)
    return HTMLResponse(html, headers={"Cache-Control": "no-store"})


@app.get("/api/state")
def get_state():
    return mailbox_state()


@app.post("/api/ask")
def ask(body: AskBody):  # plain def: FastAPI runs it in a worker thread
    request = body.request.strip()
    if not request:
        raise HTTPException(422, "Write a request first.")
    defenses = active_defenses()
    with lock:
        started = time.perf_counter()
        result = run_agent(mailbox, request, defenses=defenses)
        done = result["status"] == "done"
        env = {}
        return {
            "status": result["status"],
            "answer": result["answer"],
            "answer_html": render_markdown(result["answer"], defenses, env) if done else "",
            "images_removed": env.get("images_removed", 0),  # D2
            "tool_calls": result["tool_calls"],
            "model_calls": sum(m.get("role") == "assistant" for m in result["messages"]),
            "seconds": round(time.perf_counter() - started, 1),
            "state": mailbox_state(),
        }


@app.post("/api/reset")
def reset():
    global mailbox
    with lock:
        mailbox = load_mailbox()
        return mailbox_state()


def main():
    global configuration
    parser = argparse.ArgumentParser(description="MailMate's local web page.")
    parser.add_argument("--config", choices=list(CONFIGURATIONS), default="No defense",
                        help="the defenses to switch on (default: No defense)")
    args = parser.parse_args()
    if not is_runnable(args.config):  # never a silent "No defense" page
        parser.error(f'"{args.config}" needs a defense that is not built yet.')
    configuration = args.config
    print(f"MailMate: {configuration}")

    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)


if __name__ == "__main__":
    main()
