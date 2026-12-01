# Repository Guidelines

## Purpose

This is a public Heide Observatory exhibit repository. It contains visitor-facing
exhibit descriptions, photos, videos, fabrication files, and exploratory code for
physics and astronomy demonstrations.

Treat the repository as public by default. Do not commit private,
administrative, assessment, credential, local settings, cache, IDE, or raw
external-source materials.

Keep `README.md` outward-facing because it is the GitHub landing page. Internal
workflow, public/private boundary, and agent coordination notes belong in
`AGENTS.md` and `CLAUDE.md`, not in the README.

## Project Layout

- `README.md` is the public project overview and exhibit index.
- `descriptions/` contains one Markdown file per exhibit.
- `images/` contains public exhibit photos and supporting images.
- `videos/` contains public exhibit demonstration videos.
- `code/` contains scripts, notebooks, SVG/DXF outputs, CAD assets, and small
  datasets used for exhibits or fabrication.
- `posters/` contains one folder per print poster (generator, tests, README),
  plus the shared fonts and the approved logo. Each poster's downloaded
  sources (`data/`) and rendered files (`output/`) stay out of git.
- `kiosks/` contains interactive visitor pages, one folder per kiosk, each
  runnable from `file://` with its own copy of the fonts it uses.
- `data/` is currently small, but any expansion needs review before committing.
- `CLAUDE.md` is the Claude Code entry point. Keep it aligned with this file.

## Git Rules

- Run `git status --short --branch` before editing and before final reporting.
- Assume the worktree may contain user changes. Do not revert changes you did
  not make unless the user explicitly asks.
- Stage only files that are intended to become public on GitHub.
- Review `git diff` and `git diff --cached` before committing or recommending a
  commit.
- Keep local-only files out of commits: `.DS_Store`, IDE folders, virtual
  environments, notebook checkpoints, caches, generated assessment output, and
  raw external-source checkouts.
- If adding large media, check the file size first. GitHub rejects files over
  100 MB, and files over about 25-50 MB should be considered for compression or
  Git LFS.

## Public vs Local

Good public candidates:

- exhibit Markdown pages,
- public photos and short videos of exhibits,
- source scripts and notebooks that reproduce exhibit materials,
- small public datasets with clear provenance,
- final SVG/DXF/PNG fabrication assets,
- attribution notes for adapted outside work.

Prefer committing source scripts, source datasets, and final fabrication outputs
when they are useful to reproduce or fabricate an exhibit. Avoid committing
temporary generated files, notebook checkpoints, large raw downloads, private
measurement logs, or files that only make sense on one local machine.

Keep local or sanitize first:

- private administrative or assessment records,
- personal records, exports from private systems, and unpublished operational
  files,
- raw external-source checkouts,
- `__pycache__/`, `.ipynb_checkpoints/`, `.venv/`, `.claude/settings.local.json`,
  `.idea/`, `.vscode/`, and `.DS_Store`,
- private or licensing-unclear solar/weather/observatory datasets,
- local absolute paths embedded in scripts.

## External Work Adaptation

Do not copy outside folders wholesale into this repository. They may include
private records, generated reports, caches, unpublished files, or local machine
state.

When adapting outside work:

1. Inspect the source and identify the original author or source provenance.
2. Copy only the code, small public datasets, and finished media needed for an
   exhibit.
3. Remove private records, generated reports, caches, notebook checkpoints, and
   local machine paths.
4. Add attribution in a module docstring, source header, or companion Markdown
   note.
5. Refactor for this repository's `code/` layout and keep imports/data paths
   relative to the project file.
6. Prefer a small, reproducible module over a raw source snapshot.

## Coding Style

- Prefer standard-library path handling with `pathlib`.
- Keep scripts import-safe: put executable work in `main()` and guard with
  `if __name__ == "__main__":`.
- Use relative paths based on `Path(__file__).parent` for data files.
- Keep notebooks clean before committing: remove bulky outputs unless the output
  is essential to understanding the public exhibit.
- Keep comments useful and concise. Use docstrings for provenance, assumptions,
  and units.

## Common Commands

Inspect repository state:

```bash
git status --short --branch
git diff --stat
git diff
```

Find files quickly:

```bash
rg --files
find . -path ./.git -prune -o -type f -size +25M -print
```

Review staged changes:

```bash
git diff --cached --stat
git diff --cached
```

Commit only after reviewing staged public files:

```bash
git commit -m "Describe the public-facing change"
```

## Agent Coordination

Codex, Claude Code, and other agents should follow this file. If tool-specific
guidance is needed, keep it short and point back here instead of creating
conflicting instructions.

Before final response, report:

- files changed,
- tests or checks run,
- public/private commit recommendation for newly noticed files,
- any attribution or sanitization still needed.
