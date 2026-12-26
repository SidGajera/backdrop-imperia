#!/usr/bin/env python3
"""Deployment readiness check script for Backdrop Imperia (Vercel + cloud MySQL + R2).

Prints PASS or FAIL for each check and exits non-zero if any check fails:
1. Required env vars present (and no loopback URLs in strict production mode).
2. API reachable (/api/v1/health).
3. Database reachable (from /api/v1/health, plus TLS cipher from /api/v1/health/deep when token is set).
4. Media URL reachable (HEAD request to sample media URL from /api/v1/health/deep or --sample-media-url).
5. CORS header check for the storefront origin.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from urllib.parse import urlparse

LOOPBACK_HOSTS = {"localhost", ".".join(("127", "0", "0", "1")), "::1", "[::1]"}


def _report(name: str, ok: bool, detail: str) -> bool:
    status = "PASS" if ok else "FAIL"
    print(f"[{status}] {name}: {detail}")
    return ok


def _fetch_json(url: str, headers: dict[str, str] | None = None, timeout: int = 10) -> tuple[int, dict, dict[str, str]]:
    req = urllib.request.Request(url, headers=headers or {}, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read().decode("utf-8", errors="replace")
            resp_headers = {k.lower(): v for k, v in resp.headers.items()}
            return int(resp.status), (json.loads(raw) if raw else {}), resp_headers
    except urllib.error.HTTPError as exc:
        raw = exc.read().decode("utf-8", errors="replace")
        resp_headers = {k.lower(): v for k, v in exc.headers.items()}
        try:
            body = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            body = {"raw_status": int(exc.code)}
        return int(exc.code), body, resp_headers


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify deployment readiness (API, DB, Media, CORS, env).")
    parser.add_argument("--site-url", default=os.environ.get("SITE_URL") or os.environ.get("NEXT_PUBLIC_SITE_URL", ""))
    parser.add_argument("--api-url", default=os.environ.get("API_INTERNAL_URL") or os.environ.get("API_PUBLIC_URL", ""))
    parser.add_argument(
        "--media-base-url",
        default=os.environ.get("NEXT_PUBLIC_MEDIA_BASE_URL") or os.environ.get("MEDIA_BASE_URL", ""),
    )
    parser.add_argument("--health-token", default=os.environ.get("HEALTH_DEEP_TOKEN", ""))
    parser.add_argument("--sample-media-url", default="")
    parser.add_argument("--strict-prod", action="store_true")
    args = parser.parse_args()

    strict = args.strict_prod or os.environ.get("APP_ENV") == "production" or os.environ.get("VERCEL_ENV") == "production"
    site_url = args.site_url.strip().rstrip("/")
    api_url = args.api_url.strip().rstrip("/")
    media_base_url = args.media_base_url.strip().rstrip("/")

    all_ok = True

    # 1. Required env vars check
    missing = [
        name
        for name, val in (
            ("SITE_URL", site_url),
            ("API_URL", api_url),
            ("MEDIA_BASE_URL", media_base_url),
        )
        if not val
    ]
    if missing:
        all_ok &= _report("env_vars", False, f"Missing: {', '.join(missing)}")
    elif strict:
        bad_urls = []
        for name, val in (("SITE_URL", site_url), ("API_URL", api_url), ("MEDIA_BASE_URL", media_base_url)):
            parsed = urlparse(val)
            if parsed.scheme != "https":
                bad_urls.append(f"{name} must use https")
            if (parsed.hostname or "").lower() in LOOPBACK_HOSTS:
                bad_urls.append(f"{name} points to loopback")
        if bad_urls:
            all_ok &= _report("env_vars", False, "; ".join(bad_urls))
        else:
            all_ok &= _report("env_vars", True, "All required HTTPS public URLs set")
    else:
        all_ok &= _report("env_vars", True, "Required URLs set (non-strict mode)")

    if not api_url:
        return 1

    # 2. API reachable & 3. DB reachable
    health_data: dict = {}
    try:
        code, health_data, _ = _fetch_json(f"{api_url}/api/v1/health")
        api_ok = code == 200
        all_ok &= _report("api_reachable", api_ok, f"GET /api/v1/health -> HTTP {code}")
        db_state = str(health_data.get("database", "unknown"))
        all_ok &= _report("db_reachable", db_state == "ok", f"database={db_state}")
    except Exception as exc:
        all_ok &= _report("api_reachable", False, f"GET /api/v1/health failed ({type(exc).__name__})")
        all_ok &= _report("db_reachable", False, "skipped because API is unreachable")

    # 3b. Optional deep health check (DB TLS + sample media row + media HEAD)
    deep_sample_key: str | None = None
    if args.health_token.strip():
        try:
            code, deep_data, _ = _fetch_json(
                f"{api_url}/api/v1/health/deep",
                headers={"X-Health-Token": args.health_token.strip()},
            )
            checks = deep_data.get("checks", {})
            db_check = checks.get("database", {})
            media_row_check = checks.get("media_row", {})
            media_head_check = checks.get("media_url_head", {})
            deep_sample_key = media_row_check.get("sample_key")
            all_ok &= _report(
                "health_deep",
                code == 200,
                f"HTTP {code} db_tls={db_check.get('tls_active')} assets={media_row_check.get('asset_count')} media_head={media_head_check.get('status')}",
            )
        except Exception as exc:
            all_ok &= _report("health_deep", False, f"GET /api/v1/health/deep failed ({type(exc).__name__})")
    else:
        print("[INFO] health_deep: skipped (no --health-token / HEALTH_DEEP_TOKEN provided)")

    # 4. Media URL reachable
    sample_url = args.sample_media_url.strip()
    if not sample_url and deep_sample_key and media_base_url:
        sample_url = f"{media_base_url}/{deep_sample_key.lstrip('/')}"
    if sample_url:
        try:
            req = urllib.request.Request(sample_url, method="HEAD")
            with urllib.request.urlopen(req, timeout=8) as resp:
                ok = 200 <= int(resp.status) < 400
                all_ok &= _report("media_reachable", ok, f"HEAD {urlparse(sample_url).path} -> HTTP {resp.status}")
        except urllib.error.HTTPError as exc:
            all_ok &= _report("media_reachable", False, f"HEAD {urlparse(sample_url).path} -> HTTP {exc.code}")
        except Exception as exc:
            all_ok &= _report("media_reachable", False, f"HEAD media failed ({type(exc).__name__})")
    elif media_base_url:
        all_ok &= _report(
            "media_reachable",
            False,
            "No sample media URL available (pass --health-token or --sample-media-url)",
        )

    # 5. CORS check
    if site_url:
        try:
            req = urllib.request.Request(
                f"{api_url}/api/v1/health",
                headers={"Origin": site_url},
                method="GET",
            )
            with urllib.request.urlopen(req, timeout=8) as resp:
                acao = resp.headers.get("Access-Control-Allow-Origin", "")
                ok = acao == site_url
                all_ok &= _report(
                    "cors",
                    ok,
                    f"Access-Control-Allow-Origin={acao!r} (expected {site_url!r})",
                )
        except Exception as exc:
            all_ok &= _report("cors", False, f"CORS check failed ({type(exc).__name__})")
    else:
        all_ok &= _report("cors", False, "skipped (SITE_URL missing)")

    return 0 if all_ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
