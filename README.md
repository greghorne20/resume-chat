# greghorne.dev

[![check](https://github.com/greghorne20/resume-chat/actions/workflows/ci.yml/badge.svg)](https://github.com/greghorne20/resume-chat/actions/workflows/ci.yml)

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

`make check` runs ruff (format and lint), ty with every rule as an error, and the tests. CI runs
it on every pull request, and Railway deploys `master` only after it passes.

## Develop

Dependencies are managed with [uv](https://docs.astral.sh/uv/). `make` lists every target.

```sh
make setup                     # uv sync
export ANTHROPIC_API_KEY=...
make run                       # http://localhost:8000, with reload
make check                     # format check, lint (ruff), types (ty), tests
make fmt                       # apply ruff format
make docker                    # build the image and check /health
```

The tests run against a fake Anthropic API, so `make check` needs no key.

GitHub Actions (`.github/workflows/ci.yml`) runs the `make check` steps and builds the image on
every pull request and every push to `master`.

## Deploy to Railway

Railway deploys every push to `master` after CI passes. Work on a branch and merge through a pull
request; pushing a branch deploys nothing.

One-time setup:

1. In Railway, create a project from the `greghorne20/resume-chat` GitHub repo.
2. In the service's variables, add `ANTHROPIC_API_KEY` before the first deploy; the app won't
   start without it. Use a key made only for this site, in its own Anthropic workspace with a
   low monthly spend limit.
3. In the service's settings, set the deploy branch to `master` and turn on **Wait for CI**, so a
   push deploys only after the `check` workflow passes.
4. Generate a Railway domain and test the chat there.
5. Add `greghorne.dev` as a custom domain and create the DNS records Railway shows.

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

Edit `skills/greg-horne-resume/SKILL.md`, replace the PDFs in `static/`, and merge to `master`.

## License

The code is MIT licensed (see [LICENSE](LICENSE)). The resume content (`skills/`, the PDFs, and
the resume text on the page) is not; it is copyright Greg Horne.
