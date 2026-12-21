#!/usr/bin/env python3
"""Fail CI/build if any rendered public page, API settings, email template, or invoice
contains an unfilled placeholder such as "[YOUR" or "[WRITE YOUR" (PROMPT.md 1.25 / 1.28).
"""

from __future__ import annotations

import argparse
import re
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PATTERNS = [
    re.compile(r"\[YOUR\b", re.IGNORECASE),
    re.compile(r"\[WRITE YOUR\b", re.IGNORECASE),
]

PUBLIC_ROUTES = [
    "/",
    "/shop",
    "/collections/newborn",
    "/cart",
    "/checkout",
    "/confirmed",
    "/studios",
    "/custom",
    "/about",
    "/contact",
    "/faq",
    "/policies",
    "/guides",
    "/planner",
    "/reviews",
    "/account/login",
]

TEMPLATE_PATHS = [
    ROOT / "api" / "app" / "services" / "invoice.py",
    ROOT / "api" / "app" / "services" / "notifications.py",
    ROOT / "api" / "app" / "integrations" / "customer_mail.py",
]


def _scan_text(label: str, text: str) -> list[str]:
    hits: list[str] = []
    for pat in PATTERNS:
        for m in pat.finditer(text):
            start = max(0, m.start() - 25)
            end = min(len(text), m.end() + 35)
            snippet = text[start:end].replace("\n", " ").strip()
            hits.append(f"{label}: {snippet}")
    return hits


def _fetch(url: str) -> str:
    safe_url = url.replace("://localhost:", "://127.0.0.1:")
    req = urllib.request.Request(safe_url, headers={"User-Agent": "check-no-dummy/1.0"})
    with urllib.request.urlopen(req, timeout=15) as resp:
        return resp.read().decode("utf-8", errors="ignore")


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify no placeholder text leaks to customers.")
    parser.add_argument("--web-url", default="http://127.0.0.1:3000")
    parser.add_argument("--api-url", default="http://127.0.0.1:8000")
    parser.add_argument("--static-only", action="store_true")
    args = parser.parse_args()

    findings: list[str] = []

    # 1. Check backend email & invoice templates
    for path in TEMPLATE_PATHS:
        if path.exists():
            findings.extend(_scan_text(str(path.relative_to(ROOT)), path.read_text(encoding="utf-8")))

    # 2. Check live rendered pages & public API settings
    if not args.static_only:
        try:
            settings_body = _fetch(f"{args.api_url.rstrip('/')}/api/v1/site-settings")
            findings.extend(_scan_text("API /api/v1/site-settings", settings_body))
        except Exception as exc:
            findings.append(f"API /api/v1/site-settings unreachable: {exc}")

        for route in PUBLIC_ROUTES:
            url = f"{args.web_url.rstrip('/')}{route}"
            try:
                html = _fetch(url)
                # Strip script/style contents only for clearer matches; scan full rendered body
                findings.extend(_scan_text(f"WEB {route}", html))
            except Exception as exc:
                findings.append(f"WEB {route} unreachable: {exc}")

    if findings:
        print(f"FAIL: check_no_dummy found {len(findings)} placeholder issue(s):")
        for f in findings[:40]:
            print(f"  - {f}")
        return 1

    print(
        "OK: check_no_dummy passed "
        f"({len(TEMPLATE_PATHS)} backend templates"
        + ("" if args.static_only else f" + {len(PUBLIC_ROUTES)} live pages + site-settings")
        + ", 0 placeholders found)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
