# AIApply Lite

A personal, **local-first** job-search assistant inspired by aiapply.co — built to
run on your own PC with no per-use cost and full privacy.

## Features

- **My CV** — **upload a PDF** (or paste text); it's parsed (skills, title, years) and saved locally.
- **Job Search + Fit Score** — search real listings, optionally **filtered by country or
  region** (e.g. `Germany`, `UK`, `Europe`), and get a 0–100 match score per job
  (semantic similarity via embeddings + hard-skill keyword overlap), with a "what matched /
  what's missing" breakdown.
- **Company Deep-Dive** — what a company does, its history, products, tech stack and recent news.
- **Success Roadmap** — a personalized gap analysis + 30/60/90-day plan to land and succeed
  in a specific role at a specific company.
- **Apply kit** — per job: a tailored resume + cover letter (downloadable), an **auto-fill field
  pack** (name, email, phone, links, "why this role") to paste into any ATS, and an
  **"Open application page"** button to the employer's own form.
- **Applications tracker** — save jobs and move them through `Saved → Applied → Interviewing →
  Offer / Rejected`, with the tailored documents and notes kept per application.
- **Email sync (Gmail, read-only)** — scan your inbox, match emails to tracked applications by
  company, and detect status changes (application received, interview invite, offer, rejection).
  Proposed updates are shown for you to confirm before anything is changed; nothing is ever sent.
  See "Gmail sync setup" below.

Everything runs against a **local Ollama** model by default, so there are no API keys or costs.

> **Note on auto-apply:** this tool intentionally does **not** auto-submit applications to
> LinkedIn/Indeed etc. — that violates their terms of service. It's a "prepare & assist" tool:
> it generates your documents and pre-fills the answers, then you submit on the employer's site.

## Requirements

- Python 3.10+
- [Ollama](https://ollama.com/) running locally with:
  ```bash
  ollama pull qwen2.5:3b          # generation
  ollama pull nomic-embed-text    # embeddings
  ```

## Setup

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # optional; sensible defaults otherwise
```

## Run

```bash
streamlit run aiapply_lite/app.py
# open http://localhost:8501
```

## Configuration

All optional — see `.env.example`. Highlights:

| Variable | Purpose | Default |
|---|---|---|
| `AIAPPLY_LLM_MODEL` | Ollama generation model | `qwen2.5:3b` |
| `AIAPPLY_EMBED_MODEL` | Ollama embedding model | `nomic-embed-text` |
| `AIAPPLY_JOB_SOURCES` | `remotive,remoteok,adzuna,mock` | `remotive,remoteok` |
| `ADZUNA_APP_ID` / `ADZUNA_APP_KEY` | enable the Adzuna source | _(unset)_ |
| `TAVILY_API_KEY` | live web context for company research | _(unset)_ |
| `GMAIL_CREDENTIALS_PATH` | OAuth client file for Gmail sync | `aiapply_lite/data/gmail_credentials.json` |
| `GMAIL_TOKEN_PATH` | cached OAuth token (auto-created) | `aiapply_lite/data/gmail_token.json` |
| `GMAIL_QUERY` | Gmail search used when scanning | `newer_than:90d category:primary` |
| `GMAIL_MAX_RESULTS` | max messages scanned per sync | `50` |

Without keys the app still works: keyless job sources + the LLM's own knowledge for
company research. Every feature degrades gracefully if Ollama is offline.

## Email sync setup (optional, read-only)

The **Applications** tab can scan your inbox and detect status changes. Two backends are supported;
pick whichever you prefer. Both are **read-only** — the app can never send, modify, or delete mail —
and every detected change is shown for you to confirm before the tracker is updated.

### Option A — IMAP + App Password (simplest, no Google Cloud)

Recommended. Uses only Python's standard library.

1. Enable **2-Step Verification** on your Google account.
2. Create an **App Password** at https://myaccount.google.com/apppasswords (choose "Mail").
3. Put these in your `.env` (Gmail's IMAP host is the default):
   ```bash
   IMAP_USER=you@gmail.com
   IMAP_PASSWORD=your-16-char-app-password
   ```
4. In the app open **Applications → Sync from email → Scan inbox**.

> A normal account password will **not** work — Google blocks it. You must use an App Password
> (which requires 2-Step Verification). Any IMAP mailbox works via `IMAP_HOST` / `IMAP_PORT`.

### Option B — Gmail API + OAuth (no password stored)

1. In [Google Cloud Console](https://console.cloud.google.com/) create (or pick) a project.
2. **APIs & Services → Library →** enable the **Gmail API**.
3. **APIs & Services → OAuth consent screen →** choose *External*, fill the basics, and add your
   own Google address under **Test users**.
4. **APIs & Services → Credentials → Create credentials → OAuth client ID →** application type
   **Desktop app**. Download the JSON.
5. Save it as `aiapply_lite/data/gmail_credentials.json` (or set `GMAIL_CREDENTIALS_PATH`) and
   `pip install google-api-python-client google-auth-oauthlib google-auth-httplib2`.
6. In the app open **Applications → Sync from email → Scan inbox**. The first scan opens a browser
   for one-time consent (scope `gmail.readonly`); the token is cached locally afterwards.

If both are configured, IMAP takes precedence.

## Development

```bash
pip install -r requirements-dev.txt
ruff check . && ruff format --check .
mypy aiapply_lite
pytest -q
```
