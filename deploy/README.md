# MEDRAS deployment

## Local competition build

From the standalone app directory, run `docker compose up`. Default endpoints bind to loopback. The named data volume keeps SQLite, uploads, previews and the session secret server-side. No environment file or speech credentials are required for the default synthetic workflow.

## Vercel plus a persistent FastAPI host

Vercel account authentication was verified on the owner's Hobby team. FastAPI runs as a Vercel Function there. Vercel can also package OCI containers as Functions, with the platform's temporary filesystem. Deploying the current SQLite and upload directories to Functions would lose durability. [FastAPI on Vercel](https://vercel.com/docs/frameworks/backend/fastapi) · [Vercel Functions filesystem](https://vercel.com/docs/functions/runtimes#file-system-support) · [Vercel Docker deployment](https://vercel.com/kb/guide/does-vercel-support-docker-deployments)

Use an authorised persistent container host for FastAPI. The included `backend.compose.yaml` deploys a single backend bound to loopback on that host. Attach stable SSD storage with a private `MEDRAS_DATA_DIR` and use the host's HTTPS ingress. Keep the synthetic session secret and any private staging credentials in the backend host's secret store. Production mode uses isolated synthetic sessions, fixture-document loading, and disables arbitrary uploads and live paid provider calls. Maintain a separate isolated local/staging environment for upload and voice auditions.

Create the Vercel project from the verified repository using `frontend/` as the root. Set server-side `BACKEND_INTERNAL_URL` to the backend's public HTTPS origin and `MEDRAS_PUBLIC_ORIGIN` to the canonical frontend HTTPS origin. The proxy requires the production backend URL and returns non-cacheable responses. Configure the backend trusted origins to match exactly. Serve the backend over HTTPS with a private persistent mount.

Then exercise the app and run:

```sh
python -m assurance run --target deployment --profile release --url https://your-vercel-origin --browser
```

Verify routing, persistence across restart, demo isolation, source citations, and honest provider fallback. Public upload is intentionally limited to the synthetic loader in this release configuration. An existing paid backend or paid storage is not provisioned by these steps.
