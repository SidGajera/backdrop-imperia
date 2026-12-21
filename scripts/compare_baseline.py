#!/usr/bin/env python3
"""Compare a fresh QA baseline JSON against docs/QA_BASELINE.json (PROMPT.md 1.29).

Fails (exit code 1) on:
- Any lost public route, admin route, or API endpoint
- Any newly failing test count or drop in passing tests
- Any new console error, broken image, or broken link
- Any JS bundle growth > 10%
- Any unexpected screenshot hash change (when pixel-hash diff is enabled)
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any


def _load(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def compare_baselines(
    baseline: dict[str, Any],
    current: dict[str, Any],
    *,
    bundle_growth_limit_pct: float = 10.0,
    check_screenshots: bool = True,
) -> list[str]:
    failures: list[str] = []

    # 1. Routes & endpoints must never disappear
    for section in ("public_routes", "admin_routes", "api_endpoints"):
        base_set = set(baseline.get(section, []))
        curr_set = set(current.get(section, []))
        lost = sorted(base_set - curr_set)
        if lost:
            failures.append(f"Lost {section} ({len(lost)}): {lost[:10]}")

    # 2. Test counts: no newly failing tests, no drop in passing tests
    b_tests = baseline.get("tests", {})
    c_tests = current.get("tests", {})
    for suite in sorted(set(b_tests.keys()) | set(c_tests.keys())):
        bt = b_tests.get(suite, {})
        ct = c_tests.get(suite, {})
        if isinstance(bt, dict) and isinstance(ct, dict):
            b_pass = int(bt.get("passed", 0))
            c_pass = int(ct.get("passed", 0))
            b_fail = int(bt.get("failed", 0))
            c_fail = int(ct.get("failed", 0))
            if c_fail > b_fail:
                failures.append(f"Test regression in {suite}: failed {b_fail} -> {c_fail}")
            if c_pass < b_pass:
                failures.append(f"Test regression in {suite}: passed {b_pass} -> {c_pass}")

    # 3. Runtime crawl quality: no new console errors, broken images, or broken links
    for metric in ("console_errors", "broken_images", "broken_links"):
        b_val = int(baseline.get("crawl_summary", {}).get(metric, 0))
        c_val = int(current.get("crawl_summary", {}).get(metric, 0))
        if c_val > b_val:
            failures.append(f"Crawl regression: {metric} increased {b_val} -> {c_val}")

    # 4. JS bundle growth limit (default 10%)
    b_total = int(baseline.get("bundle_sizes", {}).get("total_js_bytes", 0))
    c_total = int(current.get("bundle_sizes", {}).get("total_js_bytes", 0))
    if b_total > 0:
        growth_pct = ((c_total - b_total) / b_total) * 100.0
        if growth_pct > bundle_growth_limit_pct:
            failures.append(
                f"Total JS bundle grew {growth_pct:.2f}% "
                f"({b_total} -> {c_total} bytes, limit {bundle_growth_limit_pct:.1f}%)"
            )

    b_pages = baseline.get("bundle_sizes", {}).get("per_page_bytes", {})
    c_pages = current.get("bundle_sizes", {}).get("per_page_bytes", {})
    for route, b_sz in b_pages.items():
        if route in c_pages and b_sz > 0:
            pct = ((c_pages[route] - b_sz) / b_sz) * 100.0
            if pct > bundle_growth_limit_pct:
                failures.append(
                    f"Page bundle {route} grew {pct:.2f}% ({b_sz} -> {c_pages[route]} bytes)"
                )

    # 5. Screenshots (flag unexpected sha256 changes if byte diff > 2%)
    if check_screenshots:
        b_shots = baseline.get("screenshots", {})
        c_shots = current.get("screenshots", {})
        for name, b_meta in b_shots.items():
            c_meta = c_shots.get(name)
            if not c_meta:
                failures.append(f"Missing baseline screenshot: {name}")
                continue
            b_bytes = int(b_meta.get("bytes", 0))
            c_bytes = int(c_meta.get("bytes", 0))
            if b_meta.get("sha256") != c_meta.get("sha256") and b_bytes > 0:
                delta_pct = abs(c_bytes - b_bytes) / b_bytes * 100.0
                if delta_pct > 2.0:
                    failures.append(
                        f"Screenshot changed significantly for {name}: "
                        f"{b_bytes} -> {c_bytes} bytes ({delta_pct:.2f}%)"
                    )

    return failures


def main() -> int:
    parser = argparse.ArgumentParser(description="Compare QA baseline snapshots.")
    parser.add_argument(
        "--baseline",
        default="docs/QA_BASELINE.json",
        help="Path to baseline JSON (default: docs/QA_BASELINE.json)",
    )
    parser.add_argument(
        "--current",
        required=True,
        help="Path to current run JSON to compare against baseline",
    )
    parser.add_argument(
        "--bundle-limit",
        type=float,
        default=10.0,
        help="Max allowed JS bundle growth percentage (default: 10.0)",
    )
    parser.add_argument(
        "--skip-screenshots",
        action="store_true",
        help="Skip screenshot byte-delta check",
    )
    args = parser.parse_args()

    baseline_path = Path(args.baseline)
    current_path = Path(args.current)
    if not baseline_path.exists():
        print(f"ERROR: baseline file not found: {baseline_path}", file=sys.stderr)
        return 2
    if not current_path.exists():
        print(f"ERROR: current file not found: {current_path}", file=sys.stderr)
        return 2

    failures = compare_baselines(
        _load(baseline_path),
        _load(current_path),
        bundle_growth_limit_pct=args.bundle_limit,
        check_screenshots=not args.skip_screenshots,
    )
    if failures:
        print(f"BASELINE REGRESSION FAILED ({len(failures)} issue(s)):")
        for item in failures:
            print(f"  - {item}")
        return 1

    print("OK: compare_baseline passed (0 regressions).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
