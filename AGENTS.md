# greghorne.dev

Greg Horne's resume as a public chat agent. See README.md for layout, local setup, and deployment.

## Commands

- Setup: `uv sync`
- Test: `uv run pytest -q` (uses a fake Anthropic API; no key needed)
- Run: `uv run uvicorn app.main:create_app --factory --reload` (needs `ANTHROPIC_API_KEY`)

## Rules

- This repo and everything in the agent's context are public. Never commit keys or `.env`.
- `skills/greg-horne-resume/SKILL.md` is the only source of facts about Greg. Never add or change
  a claim about him, there or in the UI, unless he supplies it.
- If a topic is missing from the resume, leave it out. Don't add notes, prompt rules, or comments
  that name what is missing.
- The skill's folder name must match the `name` in its frontmatter.
- The agent gets one tool, `load_skill`. `LoadOnlySkillsProvider` removes the framework's resource
  and script tools; a test enforces this.
- Model output is rendered as DOM text nodes, never as HTML.
- Limits and chat history are in memory, so keep one replica.
- Keep the frontend free of build steps and third-party requests (the CSP is `'self'` only).
- File names use underscores, never spaces. Exceptions: names a tool requires.
- Agent Framework's Anthropic package is a pinned beta. Rerun the tests after any upgrade.
- Use uv for dependencies and the venv (`uv add`, `uv lock`, `uv sync`). Don't use pip or
  requirements files. Commit `uv.lock`.
