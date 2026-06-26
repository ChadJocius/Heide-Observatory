# Claude Code Instructions

Read `AGENTS.md` first. It is the shared source of truth for this repository's
public/private boundary, git workflow, and adaptation process.

Claude-specific notes:

- Treat every committed file as publicly visible on GitHub.
- Keep `README.md` outward-facing; put internal workflow and public/private
  boundary notes in `AGENTS.md` or this file instead.
- Do not commit private, administrative, assessment, credential, local settings,
  cache, IDE, or raw external-source materials.
- Preserve attribution when adapting outside work into `code/`.
- Keep edits scoped and check `git status --short --branch` before and after
  changes.
- If instructions here conflict with `AGENTS.md`, follow `AGENTS.md` and update
  this file to remove the conflict.
