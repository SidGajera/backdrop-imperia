#!/usr/bin/env python3
"""CI guard for PROMPT.md 1.24:
1. Fails if any file under web/src calls fetch() directly outside the allowed transport files.
2. Fails if any React component calls .text() on a fetch response (risk of leaking raw API bodies).
"""

from __future__ import annotations

import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
WEB_SRC = REPO_ROOT / "web" / "src"

FETCH_ALLOWLIST = {
    "web/src/lib/api-client.ts",
    "web/src/lib/account-client.ts",
    "web/src/lib/admin-client.ts",
    "web/src/proxy.ts",
}

FETCH_RE = re.compile(r"(?<![A-Za-z0-9_])fetch\s*\(")
RESP_TEXT_RE = re.compile(r"\b(?:res|response|resp)\.text\s*\(")


def main() -> int:
    violations: list[str] = []
    for path in sorted(WEB_SRC.rglob("*")):
        if not path.is_file() or path.suffix not in {".ts", ".tsx", ".js", ".jsx"}:
            continue
        rel = path.relative_to(REPO_ROOT).as_posix()
        text = path.read_text(encoding="utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), start=1):
            stripped = line.strip()
            if stripped.startswith("//") or stripped.startswith("*"):
                continue
            if rel not in FETCH_ALLOWLIST and FETCH_RE.search(line):
                violations.append(
                    f"{rel}:{line_no}: direct fetch() outside api-client: {stripped[:90]}"
                )
            if rel.startswith("web/src/components/") and RESP_TEXT_RE.search(line):
                violations.append(f"{rel}:{line_no}: raw .text() in component: {stripped[:100]}")

    if violations:
        print("FAIL: Direct fetch / raw response .text() violations (PROMPT.md 1.24):")
        for v in violations:
            print(" ", v)
        return 1
    print(
        "OK: check_direct_fetch passed (0 direct fetch() calls, 0 raw .text() reads in components)."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
