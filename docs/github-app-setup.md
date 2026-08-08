# Phase 4 — GitHub Integration Setup

Two integration paths ship with the system. Use either or both.

| Path | When to use | Auth |
| --- | --- | --- |
| **Webhook service** | Always-on backend; posts reviews as a bot identity | GitHub App installation token |
| **GitHub Actions** | No hosted backend; review runs inside CI | Workflow `GITHUB_TOKEN` |

---

## Path A — GitHub App (webhook service)

### 1. Register the App

GitHub → **Settings → Developer settings → GitHub Apps → New GitHub App**.

- **Webhook URL:** `https://<your-host>/api/v1/webhook/github`
- **Webhook secret:** a long random string → set as `GITHUB_WEBHOOK_SECRET`.
- **Repository permissions:**
  - *Pull requests:* **Read & write** (post inline comments)
  - *Contents:* **Read** (fetch diffs)
- **Subscribe to events:** *Pull request*.

### 2. Collect credentials

- **App ID** → `GITHUB_APP_ID`.
- **Private key:** generate a `.pem`; set `GITHUB_APP_PRIVATE_KEY_PATH` to its path
  (or paste the contents `\n`-escaped into `GITHUB_APP_PRIVATE_KEY`).
- **Install** the App on your org/repos, then read the **Installation ID** from
  the installation URL (`.../installations/<id>`) → `GITHUB_APP_INSTALLATION_ID`.

### 3. Run

```bash
uvicorn app.main:app --port 8080
```

The backend verifies each webhook's HMAC signature, scrubs secrets, runs the
multi-agent review, and (after the HITL gate, if triggered) posts inline
comments. Installation tokens are minted and refreshed automatically by
`app/services/github_auth.py`.

---

## Path B — GitHub Actions (CI)

Copy `.github/workflows/ai-code-review.yml` into the target repository (already
present in this repo). It runs on every non-draft pull request.

### Required repository configuration

- **Secret** `LLM_API_KEY` — the GenAI Lab gateway key.
- **Variable** `LLM_BASE_URL` *(optional)* — defaults to `https://genailab.tcs.in/v1`.

`GITHUB_TOKEN` is provided automatically; the workflow grants it
`pull-requests: write` + `contents: read`. The CLI disables the HITL gate in CI
(headless) and posts findings directly.

### Gate merges on critical issues (optional)

Add `--fail-on-severity critical` to the CLI step so the check fails (blocking
merge) when a critical finding is present. Default is advisory-only.

> **Network note:** GitHub-hosted runners must be able to reach the LLM gateway
> and trust its TLS certificate. If the gateway sits behind a private/corporate
> CA, use a **self-hosted runner** on your network (the client already trusts
> the OS certificate store via `truststore`).

---

## Manual / local run

Review any PR without a webhook or Actions:

```bash
export GITHUB_TOKEN=ghp_xxx
export LLM_API_KEY=sk-xxx
python -m app.cli --repo owner/name --pr 42 --dry-run   # print only
python -m app.cli --repo owner/name --pr 42             # post comments
```
