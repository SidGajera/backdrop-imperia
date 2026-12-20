#!/usr/bin/env python3
"""Fail CI if the WhatsApp digits appear anywhere in source outside site-config.ts."""

from __future__ import annotations

import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = (REPO_ROOT / "web" / "src", REPO_ROOT / "api" / "app")
ALLOWLIST = {
    "web/src/lib/site-config.ts",
}
NUMBER_RE = re.compile(r"91[\s-]?98185[\s-]?35326|98185[\s-]?35326")
EXTENSIONS = {".ts", ".tsx", ".js", ".jsx", ".mjs", ".py"}


def main() -> int:
    hits: list[str] = []
    for base in SCAN_DIRS:
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            if not p.is_file() or p.suffix not in EXTENSIONS:
                continue
            rel = p.relative_to(REPO_ROOT).as_posix()
            if rel in ALLOWLIST:
                continue
            text = p.read_text(encoding="utf-8", errors="replace")
            for idx, line in enumerate(text.splitlines(), start=1):
                if NUMBER_RE.search(line):
                    hits.append(f"{rel}:{idx}: {line.strip()[:120]}")
    if hits:
        print("FAIL: WhatsApp number found outside web/src/lib/site-config.ts:")
        for h in hits:
            print(" ", h)
        return 1
    print("OK: check_whatsapp_number passed (number lives only in web/src/lib/site-config.ts).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
