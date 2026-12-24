# PredictRX Retina — Production Environment Setup (Hugging Face + Railway + Vercel)

> Never commit real passwords, `AUTH_JWT_SECRET`, or API keys to Git. Configure all secrets directly in Hugging Face Space **Settings → Variables and secrets** and Vercel **Project Settings → Environment Variables**.

---

## 1. Hugging Face Space Secrets (`shariar-ahamed/retinarag-api`)

| Name | Type | Purpose | Example Placeholder Format | Redeploy Required |
|---|---|---|---|---|
| `DATABASE_URL` | **Secret** | Railway PostgreSQL 16 **Public TCP Proxy** URL (`psycopg` v3 driver). Never use `postgres.railway.internal`. | `postgresql+psycopg://<user>:<password>@<public-host>.proxy.rlwy.net:<port>/railway` | Yes |
| `AUTH_JWT_SECRET` | **Secret** | HS256 signing key for short-lived access tokens (`>= 32` random characters). | `<64-char-random-hex-or-urlsafe-secret>` | Yes |
| `GEMINI_API_KEY` *(optional)* | **Secret** | Optional LLM synthesis key for Clinical RAG (leave unset for retrieval-only grounded mode). | `<optional-gemini-api-key>` | Yes |

---

## 2. Hugging Face Space Variables (`shariar-ahamed/retinarag-api`)

| Name | Type | Purpose | Example Value | Redeploy Required |
|---|---|---|---|---|
| `ENVIRONMENT` | Variable | Enables production JWT/cookie/CORS & persistent storage enforcement. | `production` | Yes |
| `DEVICE` | Variable | Forces CPU execution for ZeroGPU / CPU Spaces. | `cpu` | Yes |
| `DB_SSLMODE` | Variable | Mandatory TLS mode (`require`) for Railway Public TCP Proxy connections. | `require` | Yes |
| `CORS_ORIGINS` | Variable | Comma-separated exact HTTPS frontend origins (no `*` wildcard). | `https://<your-app>.vercel.app` | Yes |
| `AUTH_COOKIE_SAMESITE` | Variable | Required as `none` for cross-site Vercel ↔ `.hf.space` cookies. | `none` | Yes |
| `AUTH_COOKIE_SECURE` | Variable | Mandatory `true` when `SameSite=none`. | `true` | Yes |
| `STORAGE_BACKEND` | Variable | Private storage provider (`local_private` backed by HF Persistent Storage `/data`). | `local_private` | Yes |
| `PRIVATE_STORAGE_DIR` | Variable | Private directory under mounted `/data` (must be writable by UID `1000`). | `/data/predictrx/private` | Yes |

---

## 3. Vercel Frontend Environment Variables

| Name | Type | Purpose | Example Value | Redeploy Required |
|---|---|---|---|---|
| `NEXT_PUBLIC_API_BASE_URL` | Public Env Var | Base URL of the live Hugging Face FastAPI backend (no trailing slash). | `https://shariar-ahamed-retinarag-api.hf.space` | Yes |

---

## 4. Safe Production Preflight Command

Run in an isolated shell with production variables set (never connects to or modifies production data, and never prints secrets):

```bash
python backend/scripts/preflight_production.py
```

- Exits **`0`** only when `ENVIRONMENT=production`, `DB_SSLMODE=require`, Railway Public URL, `AUTH_JWT_SECRET`, HTTPS `CORS_ORIGINS`, `SameSite=none` + `Secure=true`, model checkpoints, **and** a mounted writable `/data` persistent storage directory all pass.
- For **staging/testing only** (`ENVIRONMENT=staging` or `test`), ephemeral storage can be explicitly acknowledged:
  ```bash
  python backend/scripts/preflight_production.py --allow-ephemeral-storage
  ```
  *(This flag is **rejected** when `ENVIRONMENT=production`.)*
