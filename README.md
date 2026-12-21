# greghorne.dev

My resume as an agent. The resume is an [Agent Skill](skills/greg-horne-resume/SKILL.md); a
Microsoft Agent Framework agent loads it and answers questions about it.

```
browser ── POST /api/chat (SSE) ──> FastAPI ──> Agent Framework ──> Claude
                                                     └─ load_skill: greg-horne-resume
```

- `skills/`: the resume, and the agent's only source of facts
- `app/agent.py`: instructions, model, and skill provider
- `app/limits.py`: rate limits and server-side chat history
- `app/main.py`: routes
- `static/`: the page and PDFs (no build step)

The agent has one tool, `load_skill`. Everything in its context is meant to be public.

## Run locally

Dependencies are managed with [uv](https://docs.astral.sh/uv/).

```sh
uv sync
export ANTHROPIC_API_KEY=...
uv run uvicorn app.main:create_app --factory --reload
```

`uv run pytest` runs against a fake Anthropic API, so it needs no key.

## Deploy to Railway

1. Push this folder to a GitHub repo. In Railway, create a project from that repo.
2. In the service's variables, add `ANTHROPIC_API_KEY`. Use a key made only for this site, in its
   own Anthropic workspace with a low monthly spend limit.
3. Generate a Railway domain and test the chat there.
4. Add `greghorne.dev` as a custom domain and create the DNS records Railway shows.

A root domain needs a DNS provider with CNAME flattening or ALIAS records, such as Cloudflare. If
you change nameservers, copy every existing record first, especially MX and TXT, or email to the
domain will stop working.

Keep it at one replica: limits and chat history live in memory and reset on each deploy.

| Variable | Default | Purpose |
| --- | --- | --- |
| `ANTHROPIC_API_KEY` | required | Claude API key |
| `CHAT_MODEL` | `claude-haiku-5-5` | Claude model ID |
| `VISITOR_HOURLY_LIMIT` | `20` | Messages per IP address per hour |
| `TOTAL_DAILY_LIMIT` | `300` | Messages per day across all visitors |

## Update the resume

Edit `skills/greg-horne-resume/SKILL.md`, replace the PDFs in `static/`, and push.
