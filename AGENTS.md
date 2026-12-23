# Shared agent instructions

## Project guardrails

- This is a Thai-language CLI assistant for Nan Technical College, built around local Ollama and a retrieval-augmented knowledge base. Preserve the CLI workflow unless a task explicitly changes it.
- Use official public sources only. Do not log in, submit forms, access student/staff records, or collect data from authenticated pages. Keep crawler allowlists, robots.txt checks, rate limits, and exclusions intact. Do not run a live crawl unless the user explicitly asks.
- Treat `school_facts.py` as the single source of truth for direct school facts and the generated `knowledge/school_site_directory.md`. After changing it, run `python build_knowledge.py`, then `python build_knowledge.py --check`.
- Keep `knowledge/` source-attributed. Mark dates for time-sensitive information and do not invent admissions dates, fees, office hours, or menu routes.
- Keep user-specific configuration in local `config.json`; use `config.example.json` as the tracked template. Never commit `data/`, logs, indexes, credentials, or private user records.
- Preserve PII redaction, source citations, and cautious behavior when evidence is missing.

## v0 and Claude Code collaboration

- Work from the same GitHub repository, but use separate task branches: `v0/<topic>` for v0 and `claude/<topic>` for Claude Code.
- Do not edit the same branch or worktree concurrently. Before starting, inspect the current branch and uncommitted changes; preserve work you did not create.
- Keep changes focused, commit only intended files, and integrate through pull requests. Do not push directly to the default branch or rewrite shared branch history.
- Read the latest changes from the other agent before continuing; resolve conflicts explicitly rather than overwriting either version.

## Verification

- Run `python -m unittest discover -s tests` for code changes.
- Run `python eval.py` when changing answer routing, school facts, or retrieval behavior.
- Run `python build_knowledge.py --check` after editing the generated school directory.
- Use `python index.py --dry` to inspect chunk preparation without calling Ollama. Do not claim the live vector index was rebuilt unless Ollama completed the operation.
