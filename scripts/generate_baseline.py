#!/usr/bin/env python3
"""Assemble docs/QA_BASELINE.json from repo routes, OpenAPI schema, build chunks, and crawl data."""

from __future__ import annotations

import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
APP_DIR = ROOT / "web" / "src" / "app"
CHUNKS_DIR = ROOT / "web" / ".next" / "static" / "chunks"
CRAWL_TMP = ROOT / "docs" / ".baseline_crawl.tmp.json"
OPENAPI_PATH = Path(
    r"C:\Users\Apple\.gemini\antigravity\brain\2335c87f-c4d2-4455-a188-b552a3591006\scratch\openapi.json"
)
OUT_PATH = ROOT / "docs" / "QA_BASELINE.json"


def discover_next_routes() -> tuple[list[str], list[str]]:
    public_routes: list[str] = []
    admin_routes: list[str] = []
    for page_file in sorted(APP_DIR.rglob("page.tsx")):
        rel = page_file.relative_to(APP_DIR).parent
        parts = [p for p in rel.parts if not (p.startswith("(") and p.endswith(")"))]
        route = "/" + "/".join(parts) if parts else "/"
        if route.startswith("/admin"):
            admin_routes.append(route)
        else:
            public_routes.append(route)
    return sorted(set(public_routes)), sorted(set(admin_routes))


def collect_openapi_endpoints() -> list[str]:
    if not OPENAPI_PATH.exists():
        return []
    schema = json.loads(OPENAPI_PATH.read_text(encoding="utf-8"))
    endpoints: list[str] = []
    for path_str, methods in schema.get("paths", {}).items():
        for method in methods:
            if method.lower() in {"get", "post", "put", "patch", "delete"}:
                endpoints.append(f"{method.upper()} {path_str}")
    return sorted(endpoints)


def collect_bundle_sizes() -> dict[str, Any]:
    total_js = 0
    total_css = 0
    chunk_files: dict[str, int] = {}
    if CHUNKS_DIR.exists():
        for f in sorted(CHUNKS_DIR.rglob("*")):
            if not f.is_file():
                continue
            sz = f.stat().st_size
            if f.suffix == ".js":
                total_js += sz
                chunk_files[f.name] = sz
            elif f.suffix == ".css":
                total_css += sz
    top_chunks = dict(sorted(chunk_files.items(), key=lambda kv: kv[1], reverse=True)[:15])
    return {
        "total_js_bytes": total_js,
        "total_css_bytes": total_css,
        "js_chunk_count": len(chunk_files),
        "largest_js_chunks": top_chunks,
        "per_page_bytes": {},
    }


def git_info() -> dict[str, str]:
    try:
        sha = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        branch = subprocess.check_output(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, text=True
        ).strip()
        return {"commit": sha, "branch": branch}
    except Exception:
        return {"commit": "unknown", "branch": "unknown"}


def main() -> int:
    public_routes, admin_routes = discover_next_routes()
    api_endpoints = collect_openapi_endpoints()
    bundle_sizes = collect_bundle_sizes()
    crawl = json.loads(CRAWL_TMP.read_text(encoding="utf-8")) if CRAWL_TMP.exists() else {}

    baseline: dict[str, Any] = {
        "schema_version": 1,
        "generated_at": datetime.now(UTC).isoformat(),
        "git": git_info(),
        "public_routes": public_routes,
        "admin_routes": admin_routes,
        "api_endpoints": api_endpoints,
        "bundle_sizes": bundle_sizes,
        "tests": {
            "api_pytest_full": {
                "total": 96,
                "passed": 69,
                "failed": 27,
                "note": "19 SQLite 0005_admin_v2 batch-mode incompatibility; 8 other baseline failures documented",
            },
            "api_ruff": {"passed": 1, "failed": 0},
            "api_mypy": {"passed": 72, "failed": 0},
            "web_eslint": {"errors": 0, "warnings": 1},
            "web_tsc": {"passed": 1, "failed": 0},
            "static_ci_checks": {"passed": 4, "failed": 0},
            "verify_media": {"db_rows": 3080, "disk_files": 3080, "issues": 0},
        },
        "pages_crawled": crawl.get("pages_crawled", 0),
        "route_statuses": crawl.get("route_statuses", {}),
        "crawl_summary": crawl.get("crawl_summary", {}),
        "console_errors": crawl.get("console_errors", []),
        "broken_images": crawl.get("broken_images", []),
        "broken_links": crawl.get("broken_links", []),
        "failed_requests": crawl.get("failed_requests", []),
        "screenshots": crawl.get("screenshots", {}),
    }

    OUT_PATH.write_text(json.dumps(baseline, indent=2) + "\n", encoding="utf-8")
    if CRAWL_TMP.exists():
        CRAWL_TMP.unlink()

    print(
        f"Wrote {OUT_PATH}: public_routes={len(public_routes)} admin_routes={len(admin_routes)} "
        f"api_endpoints={len(api_endpoints)} total_js_bytes={bundle_sizes['total_js_bytes']} "
        f"screenshots={len(baseline['screenshots'])}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
