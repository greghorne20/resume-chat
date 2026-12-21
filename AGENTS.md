# resume.greghorne.dev

Greg Horne's resume as a public chat agent. See README.md for layout, local setup, and deployment.

## Commands

- Setup: `make setup`
- Check: `make check` (ruff format check, ruff lint, ty, pytest; uses a fake Anthropic API, no key)
- Format: `make fmt`
- Run: `make run` (needs `ANTHROPIC_API_KEY`)
- Image: `make docker` (builds and checks `/health`)

## Rules

- This repo and everything in the agent's context are public. Never commit keys or `.env`.
- The skills in `skills/` (`greg-horne-resume` and `greg-horne-projects`) are the only source of
  facts about Greg. Never add or change a claim about him, there or in the UI, unless he supplies it.
- If a topic is missing from the resume, leave it out. Don't add notes, prompt rules, or comments
  that name what is missing.
- Each skill's folder name must match the `name` in its frontmatter; a test enforces this.
- The projects skill presents the side projects as small and simple. Keep it that way.
- The agent gets one tool, `load_skill`. `LoadOnlySkillsProvider` removes the framework's resource
  and script tools; a test enforces this.
- Model output is rendered as DOM text nodes, never as HTML.
- Limits and chat history are in memory, so keep one replica.
- Keep the frontend free of build steps and third-party requests (the CSP is `'self'` only).
- File names use underscores, never spaces. Exceptions: names a tool requires.
- Agent Framework's Anthropic package is a pinned beta. Rerun the tests after any upgrade.
- Use uv for dependencies and the venv (`uv add`, `uv lock`, `uv sync`). Don't use pip or
  requirements files. Commit `uv.lock`.
- Run `make check` before committing. CI runs the same steps and must stay green.
- ty treats every rule as an error. Fix the code rather than adding ignores; if an ignore is
  unavoidable, scope it to one rule on one line and say why.
- A push to `master` deploys to Railway once CI passes. Work on branches; never push to
  `master` without Greg's approval.
