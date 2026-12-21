"""resume.greghorne.dev: a static page and a streaming chat endpoint."""

import asyncio
import json
import logging
import os
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, Response, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .agent import SKILLS_DIR, build_agent
from .limits import Chat, ChatStore, RateLimiter

STATIC = Path(__file__).parent.parent / "static"
MAX_BODY_BYTES = 40_000
MAX_TURNS = 15
REPLY_TIMEOUT_SECONDS = 60
SKILL_NAMES = frozenset(d.name for d in SKILLS_DIR.iterdir() if d.is_dir())
CONTACT = "You can reach Greg at greg@greghorne.dev."
CUT_OFF = f"That answer was cut off. Try a narrower question. {CONTACT}"

log = logging.getLogger("resume")


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=6_000)  # room for a job description
    chat_id: str | None = Field(default=None, max_length=64)


@dataclass
class ToolCall:
    name: str = ""
    arguments: str = ""

    def skill(self) -> str:
        """The skill a load_skill call asked for, if it names one that exists."""
        try:
            name = json.loads(self.arguments).get("skill_name")
        except (ValueError, AttributeError):
            return ""
        return name if isinstance(name, str) and name in SKILL_NAMES else ""


def sse(**event: str) -> str:
    return f"data: {json.dumps(event)}\n\n"


def visitor_id(request: Request) -> str:
    # Railway's proxy sets X-Real-IP. Anywhere else the header is untrusted.
    if os.getenv("RAILWAY_ENVIRONMENT_NAME", "") and (ip := request.headers.get("x-real-ip", "")):
        return ip
    return request.client.host if request.client else "unknown"


def create_app() -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    agent = build_agent()
    chats = ChatStore()
    limiter = RateLimiter(
        per_visitor_hour=int(os.getenv("VISITOR_HOURLY_LIMIT", "20")),
        total_day=int(os.getenv("TOTAL_DAILY_LIMIT", "300")),
    )

    @app.middleware("http")
    async def security_headers(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'"
        )
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    async def reply(chat_id: str, chat: Chat, message: str) -> AsyncIterator[str]:
        yield sse(type="chat", id=chat_id)
        async with chat.lock:
            try:
                finish_reason = None
                tool_calls: dict[str, ToolCall] = {}  # call_id -> name and streamed arguments
                async with asyncio.timeout(REPLY_TIMEOUT_SECONDS):
                    async for update in agent.run(message, stream=True, session=chat.session):
                        for content in update.contents:
                            if content.call_id is None:
                                continue
                            if content.type == "function_call":
                                # The first chunk carries the name; later chunks carry argument text.
                                call = tool_calls.setdefault(content.call_id, ToolCall())
                                call.name = content.name or call.name
                                if isinstance(content.arguments, str):
                                    call.arguments += content.arguments
                            elif content.type == "function_result" and content.call_id in tool_calls:
                                call = tool_calls.pop(content.call_id)
                                yield sse(type="tool", name=call.name, skill=call.skill())
                        if update.text:
                            yield sse(type="text", text=update.text)
                        finish_reason = update.finish_reason or finish_reason
                if finish_reason == "length":  # hit max_tokens: say so instead of stopping mid-sentence
                    log.warning("Reply cut off at max_tokens")
                    yield sse(type="error", text=CUT_OFF)
                else:
                    yield sse(type="done")
            except Exception as error:  # the visitor gets a safe message; details go to the log
                log.error("Agent run failed: %s", type(error).__name__, exc_info=error)
                yield sse(type="error", text=f"Something went wrong on my end. {CONTACT}")

    @app.post("/api/chat")
    async def chat_endpoint(request: Request) -> StreamingResponse:
        length = request.headers.get("content-length", "")
        if not length.isdigit() or int(length) > MAX_BODY_BYTES:
            raise HTTPException(413, "That message is too long.")
        try:
            body = ChatRequest.model_validate_json(await request.body())
        except ValueError:
            raise HTTPException(422, "Messages must be 1 to 6,000 characters.") from None
        if not body.message.strip():
            raise HTTPException(422, "Messages must be 1 to 6,000 characters.")
        if (refused := limiter.check(visitor_id(request))) is not None:
            raise HTTPException(429, f"{refused} {CONTACT}")
        chat_id, chat = chats.get_or_create(body.chat_id)
        if chat.turns >= MAX_TURNS:
            raise HTTPException(429, f"This conversation is at its limit. {CONTACT}")
        chat.turns += 1
        return StreamingResponse(
            reply(chat_id, chat, body.message.strip()),
            media_type="text/event-stream",
            headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"},
        )

    @app.get("/health")
    async def health() -> dict[str, str]:
        return {"status": "ok"}

    def skill_file(name: str) -> FileResponse:
        return FileResponse(SKILLS_DIR / name / "SKILL.md", media_type="text/markdown; charset=utf-8")

    @app.get("/SKILL.md")
    async def resume_skill() -> FileResponse:
        return skill_file("greg-horne-resume")

    @app.get("/projects/SKILL.md")
    async def projects_skill() -> FileResponse:
        return skill_file("greg-horne-projects")

    app.mount("/", StaticFiles(directory=STATIC, html=True))
    return app
