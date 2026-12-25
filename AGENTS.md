# Project Rules (`AGENTS.md`)

> Universal project-wide rules for AI agents. Keep this file concise and high-signal.
> Add stack- or domain-specific rules later under `.agents/rules/*.md`.

## 1. Communication & Language

- **User communication**: Respond to the user in **Vietnamese** (unless the user explicitly switches language).
- **Repository artifacts**: Write all rules, memory files (`.agents/memory/`), code, comments, and technical docs in clear, concise **English**.

## 2. Strict Portability & Zero-Hardcode Policy

This repository must run cleanly on **any machine** right after `git clone`.

- **No hardcoded paths**: Never hardcode absolute filesystem paths (e.g., `C:\...`, `D:\...`, `/Users/...`, `/home/...`), machine usernames, or OS-specific path separators. Always resolve paths dynamically relative to the project root or runtime entry point using cross-platform path utilities.
- **No hardcoded network addresses or environment values**: Never hardcode IP addresses, hostnames, ports, API endpoints, or machine-specific settings in source code, scripts, or tests.
- **No hardcoded secrets**: Never commit or hardcode API keys, tokens, passwords, or credentials anywhere (including code, configs, docs, or memory files).
- **Externalized configuration**: Read all environment-dependent values and secrets from environment variables or untracked local config files (e.g., `.env`). Whenever a new environment variable or config key is introduced, document it with a safe placeholder in `.env.example` (committed).
- **Cross-platform compatibility**: Prefer cross-platform commands, APIs, and line-ending handling compatible with Windows, macOS, and Linux. Flag any unavoidable OS-specific requirement explicitly.

## 3. Project Memory Protocol (`.agents/memory/`)

Persistent project context lives in `.agents/memory/` and is committed to Git so every clone and session shares the same baseline:

- `.agents/memory/project-overview.md` — High-level project overview, goals, structure, and stack (loaded automatically as baseline context; keep under ~100 lines).
- `.agents/memory/decisions.md` — Key architectural and design decisions (read on demand).
- `.agents/memory/progress.md` — Current status, completed milestones, and next steps (read on demand).

### Read & Update Rules

- **Read**: Treat `project-overview.md` as baseline context at the start of every session. Read `decisions.md` and `progress.md` whenever planning, implementing features, or needing historical context.
- **Update**: Automatically update the relevant memory file(s) after significant milestones, structural changes, or confirmed design decisions, and briefly summarize what was recorded in your reply to the user.
- **Hygiene**: Keep entries bulleted, factual, concise, and 100% machine-agnostic (no local paths, no secrets, no machine state). Prune or merge outdated entries to keep context lean.

## 4. Engineering & AI Workflow Guardrails

- **Clarify before major changes**: When requirements are ambiguous, involve architectural trade-offs, or have broad impact, briefly present options with a recommendation and wait for confirmation before editing.
- **Keep it minimal (YAGNI / KISS)**: Only add files, dependencies, and abstractions that are genuinely needed. Avoid unrequested refactoring outside the task scope.
- **Verify before reporting done**: Before concluding a task, verify syntax/behavior, confirm all paths are relative/cross-platform, and double-check that no hardcoded addresses or secrets were introduced.
- **Clean repository hygiene**: Never commit `.env`, secrets, caches, logs, build artifacts, or OS/IDE junk. Keep `.gitignore` updated as new tools or frameworks are added.

---

## Baseline Project Context

@[Project Overview](.agents/memory/project-overview.md)
