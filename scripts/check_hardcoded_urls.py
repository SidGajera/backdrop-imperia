#!/usr/bin/env python3
"""Fail CI on hardcoded URLs, base-URL concatenation outside dedicated URL files,
or secrets placed in NEXT_PUBLIC_* variables.

Checks:
1. Hardcoded literals (`http://`, `https://`, `localhost`, `127.0.0.1`, `backdropimperia.com`)
   in `api/app` and `web/src` outside config/protocol allowlist and tests.
2. Direct base-URL concatenation outside `api/app/core/urls.py` and `web/src/lib/urls.ts`.
3. Any `NEXT_PUBLIC_*` env name containing `SECRET`, `KEY`, `TOKEN`, or `PASSWORD`.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

SCAN_DIRS = (
    REPO_ROOT / "api" / "app",
    REPO_ROOT / "web" / "src",
)

SOURCE_EXTENSIONS = {".py", ".ts", ".tsx", ".js", ".jsx", ".mjs"}

ALLOWLIST_REL_PATHS = {
    "api/app/core/config.py",
    "api/app/core/urls.py",
    "web/src/lib/env.ts",
    "web/src/lib/urls.ts",
    # Protocol URI identifiers (schema.org, Google Merchant xmlns:g)
    "web/src/lib/seo.ts",
    "web/src/lib/product-feed.ts",
    "web/src/app/(info)/faq/page.tsx",
    "web/src/lib/media-loader.ts",
    "api/app/integrations/storage.py",
    "web/src/app/sitemap.ts",
    "web/src/app/robots.ts",
}

DEDICATED_URL_FILES = {
    "api/app/core/urls.py",
    "web/src/lib/urls.ts",
}

FORBIDDEN_URL_PATTERNS = (
    re.compile(r"http://"),
    re.compile(r"https://"),
    re.compile(r"\blocalhost\b"),
    re.compile(r"127\.0\.0\.1"),
    re.compile(r"backdropimperia\.com"),
)

# Disallow concatenating base URL variables directly outside the two dedicated URL files.
BASE_CONCAT_PATTERNS = (
    re.compile(r"\b(?:media_base_url|NEXT_PUBLIC_MEDIA_BASE_URL|NEXT_PUBLIC_SITE_URL)\s*\+"),
    re.compile(r"\$\{\s*(?:media_base_url|NEXT_PUBLIC_MEDIA_BASE_URL|site_url)\s*\}/"),
    re.compile(r"\{\s*settings\.(?:media_base_url|site_url|api_public_url|admin_url)[^}]*\}/"),
)

NEXT_PUBLIC_SECRET_RE = re.compile(
    r"\b(NEXT_PUBLIC_[A-Z0-9_]*(?:SECRET|KEY|TOKEN|PASSWORD)[A-Z0-9_]*)\b"
)

ENV_FILES = (
    REPO_ROOT / ".env.example",
    REPO_ROOT / ".env.development",
    REPO_ROOT / ".env.staging",
    REPO_ROOT / ".env.production",
)


def is_comment_line(line: str) -> bool:
    stripped = line.strip()
    return stripped.startswith(("#", "//", "*", "/*"))


def scan_urls_and_concats() -> list[str]:
    findings: list[str] = []
    for base_dir in SCAN_DIRS:
        if not base_dir.is_dir():
            continue
        for file_path in sorted(base_dir.rglob("*")):
            if not file_path.is_file() or file_path.suffix not in SOURCE_EXTENSIONS:
                continue
            rel = file_path.relative_to(REPO_ROOT).as_posix()
            if rel.endswith((".test.ts", ".test.tsx", ".spec.ts")):
                continue
            text = file_path.read_text(encoding="utf-8", errors="replace")
            for idx, line in enumerate(text.splitlines(), start=1):
                if is_comment_line(line):
                    continue
                if rel not in ALLOWLIST_REL_PATHS:
                    for pat in FORBIDDEN_URL_PATTERNS:
                        if pat.search(line):
                            findings.append(f"URL [{pat.pattern}] {rel}:{idx}: {line.strip()[:120]}")
                if rel not in DEDICATED_URL_FILES:
                    for pat in BASE_CONCAT_PATTERNS:
                        if pat.search(line):
                            findings.append(
                                f"BASE_URL_CONCAT {rel}:{idx}: {line.strip()[:120]}"
                            )
    return findings


def scan_next_public_secrets() -> list[str]:
    findings: list[str] = []
    files_to_check: list[Path] = [p for p in ENV_FILES if p.is_file()]
    for base_dir in SCAN_DIRS:
        if base_dir.is_dir():
            files_to_check.extend(
                p for p in sorted(base_dir.rglob("*")) if p.is_file() and p.suffix in SOURCE_EXTENSIONS
            )

    for file_path in files_to_check:
        rel = file_path.relative_to(REPO_ROOT).as_posix()
        text = file_path.read_text(encoding="utf-8", errors="replace")
        for idx, line in enumerate(text.splitlines(), start=1):
            if is_comment_line(line):
                continue
            for match in NEXT_PUBLIC_SECRET_RE.finditer(line):
                findings.append(f"NEXT_PUBLIC_SECRET {rel}:{idx}: {match.group(1)}")
    return findings


def main() -> int:
    findings = scan_urls_and_concats() + scan_next_public_secrets()
    if findings:
        print(f"FAIL: Found {len(findings)} violation(s):")
        for item in findings:
            print(" ", item)
        return 1
    print(
        "OK: check-hardcoded-urls passed "
        "(0 hardcoded URLs, 0 base URL concatenations outside dedicated URL files, "
        "0 secret-like NEXT_PUBLIC_ vars)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
