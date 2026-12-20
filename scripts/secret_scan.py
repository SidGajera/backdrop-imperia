#!/usr/bin/env python3
"""Lightweight repository secret scanner for local checks and pre-commit hooks."""

from pathlib import Path
import re

REPO_ROOT = Path(__file__).resolve().parents[1]

SKIP_DIRS = {
    ".git",
    "node_modules",
    ".next",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    ".ruff_cache",
    "coverage",
    "originals",
    "derived",
}

SKIP_FILES = {".env", "package-lock.json", "api.d.ts", "openapi.json", "secret_scan.py"}
SKIP_SUFFIXES = {".png", ".jpg", ".jpeg", ".webp", ".avif", ".ico", ".mp4", ".pdf", ".db", ".gz", ".gpg"}

PATTERNS = [
    ("Private key block", re.compile(r"-----BEGIN (RSA |EC |OPENSSH )?PRIVATE KEY-----")),
    ("AWS access key", re.compile(r"AKIA[0-9A-Z]{16}")),
    ("Razorpay live secret pattern", re.compile(r"rzp_live_[A-Za-z0-9]{10,}")),
    ("GitHub PAT", re.compile(r"gh[pousr]_[A-Za-z0-9]{30,}")),
    ("Slack token", re.compile(r"xox[baprs]-[A-Za-z0-9-]{16,}")),
]


def main() -> int:
    findings: list[str] = []
    for path in REPO_ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.name in SKIP_FILES or path.suffix.lower() in SKIP_SUFFIXES:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        for label, regex in PATTERNS:
            if regex.search(text):
                rel = path.relative_to(REPO_ROOT)
                findings.append(f"{rel}: matched {label}")

    if findings:
        print("SECRET SCAN FAILED:")
        for item in findings:
            print(f"  - {item}")
        return 1

    print("Secret scan passed (0 findings).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
