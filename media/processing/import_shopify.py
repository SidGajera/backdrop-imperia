#!/usr/bin/env python3
"""Resumable, rate-limited, idempotent catalog + media importer (Part B.5).

Reads https://backdropimperia.com/products.json (all pages), downloads originals
into MEDIA_ROOT, generates responsive AVIF/WebP variants via process_media.py,
computes SHA-256 checksums for deduplication, creates/updates products using code
prefixes (XM=Christmas, KD/KB=Kids, BL/BA=Balloon, BD/BN=Birthday, LX=Luxury,
BH=Boho, CT=Curtain, VT=Vintage, WG=Wings, TX=Texture, MT=Maternity, JM=Janmashtami),
and populates media_assets, media_variants, and product_media using RELATIVE
storage_key paths only (never full URLs or third-party CDN URLs).

Usage:
    api/.venv/bin/python media/processing/import_shopify.py --limit 10
    api/.venv/bin/python media/processing/import_shopify.py --workers 6
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
API_SCRIPTS_DIR = REPO_ROOT / "api" / "scripts"
if str(API_SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(API_SCRIPTS_DIR))

import import_catalog  # noqa: E402


def main() -> int:
    # Delegate to the unified idempotent importer while writing failure logs into manifests.
    failures_log = REPO_ROOT / "media" / "manifests" / "import_failures.jsonl"
    failures_log.parent.mkdir(parents=True, exist_ok=True)
    rc = import_catalog.main()
    if rc != 0:
        failures_log.write_text(
            json.dumps({"exit_code": rc, "source": import_catalog.STORE_URL}) + "\n",
            encoding="utf-8",
        )
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
