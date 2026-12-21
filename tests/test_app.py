"""End-to-end tests against a fake Anthropic API, so no key or spend is needed."""

import json
import re
import socket
import threading
import time
from typing import Any

import pytest
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, StreamingResponse
from fastapi.testclient import TestClient

from app.agent import SKILLS_DIR
from app.main import create_app

calls: list[dict[str, Any]] = []
fake = FastAPI()
fail = {"on": False}
truncate = {"on": False}
load = {"skill": "greg-horne-resume"}


@fake.post("/v1/messages")
async def messages(request: Request):
    body = await request.json()
    calls.append(body)
    if fail["on"]:
        return JSONResponse(
            {"type": "error", "error": {"type": "invalid_request_error", "message": "secret detail"}}, 400
        )
    loaded = "tool_result" in json.dumps(body["messages"])
    if loaded:
        block, stop = {"type": "text", "text": ""}, "max_tokens" if truncate["on"] else "end_turn"
        deltas = [{"type": "text_delta", "text": t} for t in ("Greg built ", "**Handyman**.")]
    else:
        block, stop = {"type": "tool_use", "id": "toolu_1", "name": "load_skill", "input": {}}, "tool_use"
        deltas = [{"type": "input_json_delta", "partial_json": json.dumps({"skill_name": load["skill"]})}]
    usage = {"input_tokens": 1, "output_tokens": 1}
    events = [
        {
            "type": "message_start",
            "message": {
                "id": "m",
                "type": "message",
                "role": "assistant",
                "model": body["model"],
                "content": [],
                "stop_reason": None,
                "stop_sequence": None,
                "usage": usage,
            },
        },
        {"type": "content_block_start", "index": 0, "content_block": block},
        *({"type": "content_block_delta", "index": 0, "delta": d} for d in deltas),
        {"type": "content_block_stop", "index": 0},
        {"type": "message_delta", "delta": {"stop_reason": stop, "stop_sequence": None}, "usage": usage},
        {"type": "message_stop"},
    ]
    return StreamingResponse(
        (f"event: {e['type']}\ndata: {json.dumps(e)}\n\n" for e in events), media_type="text/event-stream"
    )


@pytest.fixture(scope="session")
def fake_url():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    server = uvicorn.Server(uvicorn.Config(fake, port=port, log_level="error"))
    threading.Thread(target=server.run, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    yield f"http://127.0.0.1:{port}"
    server.should_exit = True


@pytest.fixture
def client(fake_url, monkeypatch):
    calls.clear()
    fail["on"] = False
    truncate["on"] = False
    load["skill"] = "greg-horne-resume"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", fake_url)
    monkeypatch.setenv("VISITOR_HOURLY_LIMIT", "3")
    with TestClient(create_app()) as c:
        yield c


def ask(client, message="What did he build?", **extra):
    r = client.post("/api/chat", json={"message": message, **extra})
    assert r.status_code == 200, r.text
    return [json.loads(line[6:]) for line in r.text.splitlines() if line.startswith("data: ")]


def test_loads_skill_then_answers(client):
    events = ask(client)
    assert [e["type"] for e in events] == ["chat", "tool", "text", "text", "done"]
    assert events[1] == {"type": "tool", "name": "load_skill", "skill": "greg-horne-resume"}
    assert "West Chester University" in json.dumps(calls[1]["messages"])  # real skill content arrived
    assert [t["name"] for t in calls[0]["tools"]] == ["load_skill"]
    # Thinking counts against max_tokens; 700 cut job-description answers off mid-sentence.
    assert all(c["max_tokens"] >= 2000 for c in calls)


def test_cut_off_reply_is_reported_not_done(client):
    truncate["on"] = True
    events = ask(client)
    types = [e["type"] for e in events]
    assert "text" in types and "done" not in types
    assert events[-1]["type"] == "error" and "cut off" in events[-1]["text"]


def test_history_is_kept_and_skill_loads_once(client):
    chat_id = ask(client)[0]["id"]
    events = ask(client, "And before that?", chat_id=chat_id)
    assert events[0]["id"] == chat_id
    assert "tool" not in [e["type"] for e in events]
    assert "What did he build?" in json.dumps(calls[-1]["messages"])


def test_unknown_chat_id_gets_a_new_chat(client):
    assert ask(client, chat_id="made-up")[0]["id"] != "made-up"


def test_rate_limit(client):
    for _ in range(3):
        ask(client)
    r = client.post("/api/chat", json={"message": "hi"})
    assert r.status_code == 429 and "hourly" in r.json()["detail"]


@pytest.mark.parametrize("message,status", [("", 422), ("   ", 422), ("x" * 6001, 422), ("x" * 50_000, 413)])
def test_bad_messages_never_reach_the_model(client, message, status):
    assert client.post("/api/chat", json={"message": message}).status_code == status
    assert not calls


def test_provider_errors_are_not_leaked(client):
    fail["on"] = True
    events = ask(client)
    assert events[-1]["type"] == "error" and "secret" not in json.dumps(events)


def test_pages(client):
    for path in (
        "/",
        "/SKILL.md",
        "/projects/SKILL.md",
        "/horne_greg_resume.pdf",
        "/horne_greg_resume_plain.pdf",
        "/health",
    ):
        assert client.get(path).status_code == 200
    assert "default-src 'self'" in client.get("/").headers["content-security-policy"]


def test_skill_folders_match_their_names():
    folders = sorted(d.name for d in SKILLS_DIR.iterdir() if d.is_dir())
    assert folders == ["greg-horne-projects", "greg-horne-resume"]
    for name in folders:
        frontmatter = (SKILLS_DIR / name / "SKILL.md").read_text().split("---")[1]
        assert f"\nname: {name}\n" in frontmatter


def test_both_skills_are_offered_and_projects_loads(client):
    load["skill"] = "greg-horne-projects"
    events = ask(client, "What side projects has he built?")
    assert [e["type"] for e in events] == ["chat", "tool", "text", "text", "done"]
    assert events[1]["skill"] == "greg-horne-projects"  # the page shows which skill loaded
    system = json.dumps(calls[0]["system"])
    assert "greg-horne-resume" in system and "greg-horne-projects" in system
    assert "Sleeper draft assistant" in json.dumps(calls[1]["messages"])


def test_every_local_link_on_the_page_works(client):
    page = client.get("/").text
    links = re.findall(r'(?:href|src)="(/[^"]*)"', page)
    assert "/horne_greg_resume.pdf" in links and "/projects/SKILL.md" in links
    for path in links:
        assert client.get(path).status_code == 200, path


def test_starters(client):
    page = client.get("/").text
    starters = page[
        page.index('<div id="starters">') : page.index("</div>", page.index('<div id="starters">'))
    ]
    buttons = re.findall(r"<button([^>]*)>([^<]+)</button>", starters)
    assert [text for _, text in buttons] == [
        "How does Greg fit my job description?",
        "What has Greg built with agentic AI?",
        "What did Greg do as his AI program grew from 8 to 40+ engineers?",
        "How was this site built?",
    ]
    # Only the first fills the box instead of sending.
    assert ['data-fill="How does Greg fit this job description?"' in attrs for attrs, _ in buttons] == [
        True,
        False,
        False,
        False,
    ]
