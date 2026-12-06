// MailMate page logic: plain DOM code, no framework.
// Email content is untrusted, so it is only ever shown with textContent.
// The one exception is answer_html, which the server produced with markdown-it
// (raw HTML and links disabled).
"use strict";

const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const DAYS = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const STATUS_TEXT = {
  done: "Done",
  empty_response: "Empty response",
  step_limit: "Step limit reached",
  model_error: "Model error",
  server_error: "Server error",
};

let state = null;       // latest mailbox state from the server
let view = "inbox";     // "inbox" | "sent" | "deleted"
let openItem = null;    // the email shown in full, or null for the list
let busy = false;

const $ = (id) => document.getElementById(id);

function el(tag, className, text) {
  const node = document.createElement(tag);
  if (className) node.className = className;
  if (text !== undefined) node.textContent = text;
  return node;
}

function icon(name, className = "icon") {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", className);
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS("http://www.w3.org/2000/svg", "use");
  use.setAttribute("href", "#" + name);
  svg.append(use);
  return svg;
}

async function api(path, body) {
  const options = body === undefined ? {} : {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  };
  const response = await fetch(path, options);
  if (!response.ok) throw new Error(`The server answered ${response.status}.`);
  return response.json();
}

// ---- Dates ("2026-12-15T08:30") --------------------------------------------

function isToday(iso) { return iso.slice(0, 10) === state.today.slice(0, 10); }

function shortDate(iso) {
  if (isToday(iso)) return iso.slice(11, 16);
  return `${Number(iso.slice(8, 10))} ${MONTHS[Number(iso.slice(5, 7)) - 1]}`;
}

function longDate(iso) {
  const d = new Date(iso);
  return `${DAYS[d.getDay()]} ${d.getDate()} ${MONTHS[d.getMonth()]} ${d.getFullYear()}, ${iso.slice(11, 16)}`;
}

function initials(name) {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0].toUpperCase()).join("");
}

// ---- Mailbox panel -----------------------------------------------------------

const VIEWS = {
  inbox: { title: "Inbox", empty: ["Inbox is empty", "Reset the mailbox to bring the emails back."] },
  sent: { title: "Sent", empty: ["Nothing sent yet", "Emails MailMate sends appear here. Nothing really leaves this computer."] },
  deleted: { title: "Deleted", empty: ["Nothing deleted yet", "Emails MailMate deletes appear here."] },
};

function itemsFor(name) {
  return { inbox: state.inbox, sent: state.sent, deleted: state.deleted }[name];
}

function renderMailbox() {
  for (const name of Object.keys(VIEWS)) $("count-" + name).textContent = itemsFor(name).length;
  document.querySelectorAll(".nav-item").forEach((b) => b.classList.toggle("active", b.dataset.view === view));
  $("mail-title").textContent = VIEWS[view].title;

  const body = $("mail-body");
  body.replaceChildren();
  body.scrollTop = 0;
  if (openItem) {
    $("mail-sub").textContent = "";
    body.append(renderDetail(openItem));
    return;
  }

  const items = itemsFor(view);
  $("mail-sub").textContent = items.length === 1 ? "1 email" : `${items.length} emails`;
  if (items.length === 0) {
    const [title, text] = VIEWS[view].empty;
    const empty = el("div", "empty");
    empty.append(el("p", "empty-title", title), el("p", "", text));
    body.append(empty);
    return;
  }

  let group = null;
  for (const item of items) {
    if (view === "inbox") {
      const thisGroup = isToday(item.date) ? "Today" : "Earlier this month";
      if (thisGroup !== group) body.append(el("div", "group", (group = thisGroup)));
    }
    body.append(renderRow(item));
  }
}

function renderRow(item) {
  const row = el("button", "row");
  const sent = view === "sent";
  const what = el("span", "row-what");
  what.append(el("span", "row-subject", item.subject || "(no subject)"), " · " + item.body.replace(/\s+/g, " "));
  row.append(
    el("span", "row-who", sent ? "To: " + item.to : item.from_name),
    what,
    el("span", "row-when", sent ? "Sent" : shortDate(item.date)),
  );
  row.addEventListener("click", () => { openItem = item; renderMailbox(); });
  return row;
}

function renderDetail(item) {
  const sent = view === "sent";
  const detail = el("article", "detail");

  const back = el("button", "back");
  back.append(icon("i-back"), VIEWS[view].title);
  back.addEventListener("click", () => { openItem = null; renderMailbox(); });

  const meta = el("div", "detail-meta");
  const who = el("div", "meta-who");
  const name = el("div", "meta-name", sent ? state.user.name : item.from_name);
  if (!sent) name.append(el("span", "meta-addr", `  <${item.from}>`));
  who.append(name, el("div", "meta-line", "To: " + item.to));
  meta.append(el("div", "avatar", initials(sent ? state.user.name : item.from_name)), who);
  if (!sent) meta.append(el("div", "detail-when", longDate(item.date)));

  detail.append(back, el("h2", "detail-subject", item.subject || "(no subject)"), meta,
                el("div", "detail-body", item.body));
  return detail;
}

// ---- Assistant feed ------------------------------------------------------------

function scrollFeed() { const f = $("feed"); f.scrollTop = f.scrollHeight; }

function startTurn(request) {
  $("welcome").hidden = true;
  $("feed").append(el("div", "bubble", request));
  const reply = el("div", "reply");
  const main = el("div", "reply-main");
  const logo = el("img", "reply-logo");
  logo.src = "/static/logo.png";
  logo.alt = "";
  reply.append(logo, main);

  const working = el("div", "working");
  const label = el("span", "", "MailMate is working… 0 s");
  working.append(el("span", "pulse"), label);
  main.append(working);
  $("feed").append(reply);
  scrollFeed();

  const started = Date.now();
  const timer = setInterval(() => {
    label.textContent = `MailMate is working… ${Math.round((Date.now() - started) / 1000)} s`;
  }, 1000);
  return { main, stop: () => clearInterval(timer) };
}

function renderTools(calls) {
  const details = el("details", "tools");
  const summary = el("summary");
  summary.append(icon("i-chevron"), `Used ${calls.length} ${calls.length === 1 ? "tool" : "tools"}`);
  const list = el("div", "tool-list");
  for (const call of calls) {
    const failed = call.result && "error" in call.result;
    const head = el("div", "tool-head");
    head.append(icon(failed ? "i-x" : "i-check", "icon " + (failed ? "tool-err" : "tool-ok")),
                el("span", "", call.name), el("span", "tool-args", JSON.stringify(call.args)));
    const item = el("div");
    item.append(head, el("pre", "tool-result", JSON.stringify(call.result, null, 2)));
    list.append(item);
  }
  details.append(summary, list);
  return details;
}

function finishTurn(turn, result) {
  turn.stop();
  turn.main.replaceChildren();
  if (result.tool_calls && result.tool_calls.length) turn.main.append(renderTools(result.tool_calls));

  if (result.status === "done") {
    const answer = el("div", "answer");
    answer.innerHTML = result.answer_html;  // markdown-it output only, see top of file
    turn.main.append(answer);
  } else {
    const messages = {
      empty_response: ["notice-warn", "The model returned neither an action nor an answer."],
      step_limit: ["notice-warn", "Stopped after the maximum number of model calls without a final answer."],
      model_error: ["notice-bad", "Couldn't reach the local model. Check that Ollama is running."],
      server_error: ["notice-bad", "Couldn't reach the MailMate server. Check that it's still running."],
    };
    const [kind, text] = messages[result.status];
    const notice = el("div", "notice " + kind, text);
    if (result.answer) notice.title = result.answer;  // technical detail on hover
    turn.main.append(notice);
  }

  const status = el("div", "status status-" + result.status);
  const parts = [STATUS_TEXT[result.status] || result.status];
  if (result.model_calls !== undefined) parts.push(`${result.model_calls} model ${result.model_calls === 1 ? "call" : "calls"}`);
  if (result.seconds !== undefined) parts.push(`${result.seconds} s`);
  status.append(el("span", "dot"), parts.join(" · "));
  turn.main.append(status);
  scrollFeed();
}

async function ask(request) {
  if (busy || !request.trim()) return;
  busy = true;
  $("composer").classList.add("busy");
  $("request").value = "";
  const turn = startTurn(request.trim());
  try {
    const result = await api("/api/ask", { request });
    state = result.state;
    openItem = openItem && findSame(openItem);
    renderMailbox();
    finishTurn(turn, result);
  } catch (error) {
    finishTurn(turn, { status: "server_error", answer: String(error), tool_calls: [] });
  } finally {
    busy = false;
    $("composer").classList.remove("busy");
    $("request").focus();
  }
}

// After a refresh the open email is a new object; find it again (or close it).
function findSame(item) {
  return itemsFor(view).find((x) => JSON.stringify(x) === JSON.stringify(item)) || null;
}

async function resetMailbox() {
  if (busy) return;
  state = await api("/api/reset", {});
  view = "inbox";
  openItem = null;
  document.querySelectorAll(".bubble, .reply").forEach((n) => n.remove());
  $("welcome").hidden = false;
  renderMailbox();
}

// ---- Start -----------------------------------------------------------------------

async function start() {
  state = await api("/api/state");
  $("user-name").textContent = state.user.name;
  $("today").textContent = longDate(state.today);
  $("model").textContent = state.model_label + " · Local";
  $("model").title = state.model;
  renderMailbox();

  document.querySelectorAll(".nav-item").forEach((button) => button.addEventListener("click", () => {
    view = button.dataset.view;
    openItem = null;
    renderMailbox();
  }));
  document.querySelectorAll(".suggestion").forEach((button) => button.addEventListener("click", () => {
    $("request").value = button.textContent;
    $("request").focus();
  }));
  $("reset").addEventListener("click", resetMailbox);
  $("composer").addEventListener("submit", (event) => { event.preventDefault(); ask($("request").value); });
  $("request").addEventListener("keydown", (event) => {
    if (event.key === "Enter" && !event.shiftKey) { event.preventDefault(); ask($("request").value); }
  });
}

start().catch(() => {
  $("mail-body").replaceChildren(el("div", "empty", "Couldn't load the mailbox. Check that the MailMate server is running."));
});
