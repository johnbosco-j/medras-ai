# Deployment and startup

## Verified local startup

From `medras-app/`:

```sh
docker compose up
```

No `.env`, API key, paid service, or external database is required. Frontend: `http://localhost:3000`; workspace: `/app`; backend health: `http://localhost:8000/health`; API docs: `http://localhost:8000/docs`. Local SQLite and uploaded documents persist in the named `medras_data` volume. Do not run `docker compose down -v` if local data must be retained.

The default provider values are `SPEECH_PROVIDER=none` and `LLM_PROVIDER=none`. Optional providers are configured only through a private local `.env` or an authorized deployment secret manager. Compose does not download model weights.

## Cloud deployment status

No cloud deployment has been prepared or tested. The Vercel CLI is not installed, so `vercel whoami` was unavailable. If Vercel is later authorized and installed, authenticate with:

```sh
vercel login
```

## Why Vercel-only is not a complete deployment

The Next.js frontend can be considered for Vercel, but a working deployment also needs:

- A separately hosted FastAPI backend with Tesseract/PDF dependencies and compatible request-size/time limits.
- A persistent database and private durable document/object storage; serverless local disk and SQLite files are not durable storage.
- A server-side proxy target using HTTPS, strict trusted-origin configuration, authenticated sessions, and no-store handling for sensitive responses.
- Server-side Sarvam secrets only if the owner authorizes paid speech; no secrets in `NEXT_PUBLIC_*`.
- Deletion, backup, retention, access-control, and incident-response behavior verified against the chosen services.

No hosting vendor or paid resource was selected, created, or billed. Do not deploy a frontend-only landing page as a functioning healthcare application. Keep local Compose as the only verified deployment until the owner chooses and authorizes compatible durable services.
