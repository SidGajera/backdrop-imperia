# Backdrop Imperia

Custom e-commerce platform (no Shopify, no Docker). Code and media are separate on purpose.

```
backdrop-imperia/
  PROMPT.md        master prompt for the coding agent
  design/          screens (PNG) and design tokens: the visual source of truth
  docs/            architecture, local setup, deployment, SEO, security, marketing, media
  web/             Next.js frontend (TypeScript, Tailwind)
  api/             Python FastAPI backend (SQLAlchemy, Alembic) on MySQL
  media/           media pipeline and storage config. Files live outside git (local folder or S3 + CDN)
  scripts/         native setup and dev runner scripts (setup.sh/.ps1, dev.sh/.ps1)
  infra/           systemd services, nginx config, MySQL backup/restore, deploy script, CI
  .env.example
```

## Why media is separate
Images and videos are large and grow forever. In local dev they are stored in a configurable folder outside the code tree (default `../media-storage`) and served via the API. In production they live in S3-compatible object storage behind a CDN on their own subdomain (`media.backdropimperia.com`). MySQL stores only keys and metadata.

## Start (native, no containers)
1. Install Node (LTS), Python (latest stable), and MySQL 8.4 natively. See [docs/LOCAL_SETUP.md](docs/LOCAL_SETUP.md).
2. Run `scripts/setup.ps1` (Windows) or `./scripts/setup.sh` (macOS/Linux).
3. Run `scripts/dev.ps1` (Windows) or `./scripts/dev.sh` (macOS/Linux) to start API and web together.
4. Put real photos into `media/originals` (never committed), then run the media processing script.

## Order of work
Foundation, API, media pipeline, frontend, SEO/security/marketing hardening, QA and launch.
