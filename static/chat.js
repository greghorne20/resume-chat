const $ = (id) => document.getElementById(id);
const log = $("log"), form = $("form"), input = $("message"), send = $("send");
let chatId = null, busy = false;

function add(tag, className, parent, text = "") {
  const node = document.createElement(tag);
  if (className) node.className = className;
  node.textContent = text;
  parent.append(node);
  return node;
}

// Renders bold and "- " bullets as DOM nodes. Model output never becomes HTML.
function inline(node, text) {
  text.split(/\*\*(.+?)\*\*/).forEach((part, i) => {
    if (i % 2) add("strong", "", node, part);
    else node.append(part);
  });
}
function render(node, text) {
  node.replaceChildren();
  let list = null;
  for (const line of text.split("\n")) {
    const bullet = line.match(/^\s*[-*]\s+(.*)/);
    if (bullet) inline(add("li", "", (list ??= add("ul", "", node))), bullet[1]);
    else if (line.trim()) { list = null; inline(add("p", "", node), line); }
  }
}

function resize() {
  input.style.height = "auto";
  input.style.height = `${input.scrollHeight + 2}px`;
}
function follow() {
  const gap = document.documentElement.scrollHeight - innerHeight - scrollY;
  if (gap < 160) scrollTo(0, document.documentElement.scrollHeight);
}

async function ask(message) {
  if (busy || !message.trim()) return;
  busy = send.disabled = true;
  $("intro").hidden = true;
  add("div", "msg you", log, message.trim());
  const box = add("div", "msg agent", log);
  const trace = add("div", "trace", box, "thinking…");
  const body = add("div", "", box);
  scrollTo(0, document.documentElement.scrollHeight);
  let text = "", loaded = "", finished = false;
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message, chat_id: chatId }),
    });
    if (!response.ok) {
      const detail = (await response.json().catch(() => ({}))).detail;
      throw new Error(typeof detail === "string" ? detail : "");
    }
    const reader = response.body.pipeThrough(new TextDecoderStream()).getReader();
    let buffer = "";
    for (;;) {
      const { value, done } = await reader.read();
      if (done) break;
      buffer += value;
      const events = buffer.split("\n\n");
      buffer = events.pop();
      for (const raw of events) {
        const event = JSON.parse(raw.slice(6));
        if (event.type === "chat") chatId = event.id;
        if (event.type === "tool") {
          loaded = event.name === "load_skill" ? "loaded skill: greg-horne-resume" : event.name;
          trace.textContent = loaded;
          if (text) text += "\n";
        }
        if (event.type === "text") {
          trace.textContent = loaded;
          text += event.text;
          render(body, text);
        }
        if (event.type === "error") throw new Error(event.text);
        if (event.type === "done") finished = true;
        follow();
      }
    }
    if (!finished || !text) throw new Error("");
  } catch (error) {
    trace.textContent = loaded;
    const known = error instanceof TypeError ? "" : error.message;
    add("p", "", box, known || "The connection dropped. Please try again, or email greg@greghorne.dev.");
    follow();
  } finally {
    busy = send.disabled = false;
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  if (busy) return;
  const message = input.value;
  input.value = "";
  resize();
  ask(message);
});
input.addEventListener("input", resize);
input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey && !event.isComposing && matchMedia("(pointer: fine)").matches) {
    event.preventDefault();
    form.requestSubmit();
  }
});
$("starters").addEventListener("click", (event) => {
  if (event.target.matches("button")) ask(event.target.textContent);
});
