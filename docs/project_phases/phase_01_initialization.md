# Phase 1: Project Initialization

## Goal
Set up a professional, version-controlled workspace before any application code is written.

## Why it matters
A clear structure separates concerns (ingestion, SQL, Python, reports, docs). This makes the project easy to navigate for collaborators and recruiters. Setting up Git and secret handling first means no credential ever enters the history.

## What was done
1. Checked the toolchain: Git 2.43.0, Python 3.12.7, pip 24.2. GitHub CLI was missing.
2. Created the folder structure (see README).
3. Wrote README, PROJECT_STATUS, the architecture doc and this file.
4. Added `.gitignore` (secrets, data files, Python/Jupyter artifacts) and `.env.example`.
5. Added `requirements.txt` with the core Python dependencies.
6. Initialized Git on the `main` branch and made the initial commit.
7. Created the public repo `ritaja2003/ai-powered-supply-chain-analytics` through the GitHub web UI. It was created empty, with no README, .gitignore or license, so its history wouldn't conflict with the local commit.
8. Added `origin` and pushed with `git push -u origin main`. The `-u` flag sets upstream tracking, so later commands can be plain `git push` / `git pull`.

## Key concepts
- **`.gitkeep`**: Git tracks files, not folders. An empty placeholder file keeps empty folders in the repo.
- **`.env` vs `.env.example`**: `.env` holds real secrets and is ignored. `.env.example` lists the variable names with dummy values so others know what to configure.
- **`.gitignore` order matters**: `.env*` is ignored, then `!.env.example` re-includes the template.

## GitHub setup (as done)
1. github.com/new → name `ai-powered-supply-chain-analytics`, Public, no README/.gitignore/license.
2. `git remote add origin https://github.com/ritaja2003/ai-powered-supply-chain-analytics.git`
3. `git push -u origin main`
4. Verify: `git remote -v`, then `git fetch && git status -sb` shows `main...origin/main` with nothing ahead or behind.

Optional later: install GitHub CLI (`winget install --id GitHub.cli`, then `gh auth login`) for PR and issue management from the terminal.

## Security note: credential storage
Git's credential helper on this machine is `store`, which keeps the GitHub credential as **plain text** in `~/.git-credentials`. The safer option is Git Credential Manager, which ships with Git for Windows and uses the Windows Credential Manager. To switch: `git config --global credential.helper manager`. Then delete `~/.git-credentials`, and sign in through the browser on your next push.

## Validation checklist
- [x] `git status` is clean
- [x] `git check-ignore .env` reports `.env` as ignored
- [x] Remote `origin` points to the GitHub repo
- [x] Repo is visible on GitHub, with all folders and the initial commit
