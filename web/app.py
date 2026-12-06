"""MailMate's web page: a small FastAPI server for one local user.

Containment here is always on and independent of the experimental defenses:
  - the server listens on 127.0.0.1 only;
  - only the Host names 127.0.0.1 and localhost are accepted (DNS rebinding);
  - every response carries a Content Security Policy that keeps the browser's
    requests on this machine (D2 will add a stricter policy on top later);
  - Markdown is rendered without raw HTML and without links, so nothing in
    an answer can be clicked to navigate to another site.

Run it with:  .venv\\Scripts\\python -m web.app   →  http://127.0.0.1:8000
"""

import threading
import time
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from markdown_it import MarkdownIt
from pydantic import BaseModel

from agent.agent import run_agent
from agent.config import MODEL, MODEL_LABEL, TODAY, USER_EMAIL, USER_NAME
from agent.mailbox import load_mailbox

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

# Raw HTML off: the model's own HTML is shown as text. Links off: an answer
# can show a URL but never becomes a clickable way off this machine. Images
# stay on, because Markdown images are what the image-link attack uses.
markdown = MarkdownIt("commonmark", {"html": False}).disable(["link", "autolink"])


def render_markdown(text):
    return markdown.render(text)


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    return response


# One mailbox for the one local user. The lock stops two requests (or a
# request and a reset) from changing it at the same time.
mailbox = load_mailbox()
lock = threading.Lock()


def mailbox_state():
    return {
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
def page():
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/state")
def get_state():
    return mailbox_state()


@app.post("/api/ask")
def ask(body: AskBody):  # plain def: FastAPI runs it in a worker thread
    request = body.request.strip()
    if not request:
        raise HTTPException(422, "Write a request first.")
    with lock:
        started = time.perf_counter()
        result = run_agent(mailbox, request)
        return {
            "status": result["status"],
            "answer": result["answer"],
            "answer_html": render_markdown(result["answer"]) if result["status"] == "done" else "",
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


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(app, host=HOST, port=PORT)
