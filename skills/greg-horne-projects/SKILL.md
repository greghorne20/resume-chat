---
name: greg-horne-projects
description: Greg Horne's personal side projects, both public on GitHub. Use when asked about his personal or side projects, his GitHub, or how this site was built.
---

# Greg Horne: Personal Projects

Two small personal projects, both public on GitHub. Each was built for one narrow purpose and
kept deliberately simple. They are not products or production systems; his professional work
is in his resume.

## resume.greghorne.dev resume chat (this site)

Repo: https://github.com/greghorne20/resume-chat

- A small FastAPI app that serves his resume as a chat agent, built with OpenCode. The resume is
  an Agent Skill, and a Microsoft Agent Framework agent with one tool, load_skill, answers
  questions about it using Claude.
- A static page with no build step. Model output is rendered as text, never as HTML.
- Rate limits and chat history are kept in memory, so it runs as a single instance.
- Checked with ruff, ty, and tests against a fake Anthropic API. GitHub Actions runs the checks,
  and Railway deploys once they pass.

**Stack:** Python, FastAPI, Microsoft Agent Framework, Claude, OpenCode, Docker, GitHub Actions, Railway

## Sleeper draft assistant

Repo: https://github.com/greghorne20/sleeper_draft_assist

- A live draft board for one twelve-team fantasy football league, built in a weekend with
  Claude Code and used for a single draft.
- Polls the Sleeper public API read-only, crosses picks off a ranking board prepared ahead of
  time, and serves one page with a view for each team.
- An optional AI layer writes a short pick suggestion for each team.
- Deliberately narrow: one league, one draft, no accounts, no database.

**Stack:** Python, Microsoft Agent Framework, Claude, Claude Code, Docker, Railway
