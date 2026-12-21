# Troubleshooting

## Raw JSON / `urn:backdrop:error:validation_error` appeared on a form
- **Cause:** A component called `fetch()` directly and rendered `await res.text()` instead of calling `web/src/lib/api-client.ts` and `web/src/lib/error-map.ts`.
- **Fix (Step 25):** Every browser API call now goes through `api-client.ts` (storefront) or `admin-client.ts` (admin). Run `api/.venv/bin/python scripts/check_direct_fetch.py` to confirm zero direct `fetch()` or raw `.text()` reads in components.

## Form rejects bare `+91` in the WhatsApp number field
- That is intentional (`PROMPT.md` 1.24). Both web Zod (`web/src/lib/validation.ts`) and API Pydantic (`api/app/core/validation.py`) normalize `+91`, `91`, `0`, or 10 digits with spaces/dashes to `+91XXXXXXXXXX`, and reject bare prefixes with `"Enter your 10 digit WhatsApp number."`.

## Local site refuses to connect or shows "temporarily unavailable"
1. Check MySQL is running and migrations are at head (`api\.venv\Scripts\alembic.exe current`).
2. Check FastAPI health: `curl http://127.0.0.1:8000/api/v1/health`.
3. Check the standalone web server is running on port `3000` (`http://localhost:3000`). Use `localhost`, not `127.0.0.1`, in the browser so CORS matches `SITE_URL`.

## Images or logo missing
1. Run `api\.venv\Scripts\python.exe scripts\verify_media.py` to reconcile MySQL `stored_files` against `/media`.
2. Run `api\.venv\Scripts\python.exe scripts\verify_previews.py` to verify all OG (`1200x630`) and feed (`1200x1200`) JPEG previews.
3. For old hash-sharded or multi-width URLs, verify `media_key_aliases` returns a single-hop HTTP `301` redirect to `-main.webp` or `-thumb.webp`.

## Windows `EBUSY` error during `npm run build`
Stop the running `node server.js` standalone server before running `npm run build`, then run `npm run prepare:standalone` and restart.
