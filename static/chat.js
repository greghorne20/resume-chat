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

// Renders a small Markdown subset as DOM nodes; model output never becomes HTML.
// Inline: `code`, **bold**, *italic* or _italic_, and links. Blocks: paragraphs, "- " and
// "1. " lists. Anything else (headings, tables, raw HTML) stays plain text.
const INLINE =
  /`([^`\n]+)`|\*\*(.+?)\*\*|(?<![\w*])\*([^*\s](?:[^*\n]*[^*\s])?)\*(?![\w*])|(?<![\w_])_([^_\s](?:[^_\n]*[^_\s])?)_(?![\w_])|\[([^\]\n]+)\]\(([^\s)]+)\)|(https:\/\/[^\s<>()\]]*[^\s<>()\].,;:!?'"])|\b(greg@greghorne\.dev)\b/g;

// Only Greg's own pages are clickable. Any other URL stays text, so a pasted job post can't
// get the agent to put a live link on this site.
function allowed(target) {
  let url;
  try { url = new URL(target); } catch { return null; }
  if (url.username || url.password) return null;
  if (url.protocol === "mailto:") return url.pathname.toLowerCase() === "greg@greghorne.dev" ? url.href : null;
  if (url.protocol !== "https:") return null;
  if (url.hostname === "resume.greghorne.dev") return url.href;
  if (url.hostname === "github.com" && /^\/greghorne20(\/|$)/.test(url.pathname)) return url.href;
  return null;
}

function link(node, label, target, original) {
  const href = allowed(target);
  if (!href) return node.append(original);
  const a = add("a", "", node, label);
  a.href = href;
  a.rel = "noopener noreferrer nofollow";
  if (href.startsWith("https:")) a.target = "_blank";
}

function inline(node, text) {
  let last = 0;
  for (const m of text.matchAll(INLINE)) {
    const [all, code, bold, star, under, label, target, url, email] = m;
    node.append(text.slice(last, m.index));
    last = m.index + all.length;
    if (code !== undefined) add("code", "", node, code);
    else if (bold !== undefined) inline(add("strong", "", node), bold);
    else if ((star ?? under) !== undefined) inline(add("em", "", node), star ?? under);
    else if (label !== undefined) link(node, label, target, all);
    else if (url !== undefined) link(node, url, url, all);
    else link(node, email, `mailto:${email}`, all);
  }
  node.append(text.slice(last));
}

function render(node, text) {
  node.replaceChildren();
  let list = null;
  for (const line of text.split("\n")) {
    const bullet = line.match(/^\s*[-*•]\s+(.*)/);
    const numbered = line.match(/^\s*(\d{1,3})[.)]\s+(.*)/);
    if (bullet || numbered) {
      const kind = bullet ? "UL" : "OL";
      if (list?.tagName !== kind) {
        list = add(kind.toLowerCase(), "", node);
        if (numbered && numbered[1] !== "1") list.start = Number(numbered[1]);
      }
      inline(add("li", "", list), bullet ? bullet[1] : numbered[2]);
    } else if (line.trim()) {
      list = null;
      inline(add("p", "", node), line);
    }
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
  const skills = [];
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
          if (event.name === "load_skill") {
            if (event.skill && !skills.includes(event.skill)) skills.push(event.skill);
            loaded = skills.length ? `loaded ${skills.length > 1 ? "skills" : "skill"}: ${skills.join(", ")}` : "loaded skill";
          } else loaded = event.name;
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
// Nav menus are <details>: one open at a time, and a click elsewhere or Escape closes them.
const menus = [...document.querySelectorAll("nav details")];
for (const menu of menus) {
  menu.addEventListener("toggle", () => {
    if (menu.open) for (const other of menus) if (other !== menu) other.open = false;
  });
}
document.addEventListener("click", (event) => {
  for (const menu of menus) if (!menu.contains(event.target)) menu.open = false;
});
document.addEventListener("keydown", (event) => {
  if (event.key !== "Escape") return;
  for (const menu of menus) {
    if (menu.open) { menu.open = false; menu.querySelector("summary").focus(); }
  }
});

// A starter with data-fill puts a prompt in the box for the visitor to finish (a pasted job
// description); the others send their text straight away.
$("starters").addEventListener("click", (event) => {
  const button = event.target.closest("button");
  if (!button) return;
  const fill = button.dataset.fill;
  if (fill === undefined) return ask(button.textContent);
  input.value = `${fill}\n\n`;
  resize();
  input.focus();
  input.setSelectionRange(input.value.length, input.value.length);
});
