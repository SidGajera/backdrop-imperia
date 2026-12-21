#!/usr/bin/env python3
"""Crawl sitemap.xml + static routes and verify all PROMPT.md 1.22 OG/Twitter preview tags."""

from __future__ import annotations

import io
import re
import sys
import urllib.request
from urllib.error import HTTPError

from PIL import Image

BASE_URL = sys.argv[1] if len(sys.argv) > 1 else "http://localhost:3000"
STATIC_ROUTES = [
    "/",
    "/shop",
    "/studios",
    "/custom",
    "/about",
    "/contact",
    "/faq",
    "/policies",
    "/guides",
    "/cart",
    "/checkout",
]
REQUIRED_OG = (
    "og:title",
    "og:description",
    "og:url",
    "og:type",
    "og:site_name",
    "og:locale",
    "og:image",
    "og:image:width",
    "og:image:height",
    "og:image:type",
    "og:image:alt",
)
REQUIRED_TW = ("twitter:card", "twitter:image", "twitter:image:alt")


def fetch(url: str) -> tuple[int, dict[str, str], bytes]:
    # On Windows, Python urllib tries IPv6 ::1 for localhost (~2s timeout) before IPv4 127.0.0.1.
    target = url.replace("://localhost:", "://127.0.0.1:")
    try:
        with urllib.request.urlopen(target, timeout=15) as resp:
            return resp.status, {k.lower(): v for k, v in resp.headers.items()}, resp.read()
    except HTTPError as err:
        return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()


def get_meta(html: str, attr: str, key: str) -> str | None:
    m = re.search(rf'{attr}="{re.escape(key)}"\s+content="([^"]*)"', html)
    return m.group(1) if m else None


def main() -> int:
    st, _, sm_bytes = fetch(f"{BASE_URL}/sitemap.xml")
    if st != 200:
        print(f"FAIL: sitemap.xml returned {st}")
        return 1
    sm_xml = sm_bytes.decode("utf-8", "replace")
    all_locs = re.findall(r"<loc>([^<]+)</loc>", sm_xml)
    product_paths = [
        re.sub(r"^https?://[^/]+", "", u) for u in all_locs if "/product/" in u
    ][:12]
    collection_paths = [re.sub(r"^https?://[^/]+", "", u) for u in all_locs if "/collections/" in u]
    guide_paths = [re.sub(r"^https?://[^/]+", "", u) for u in all_locs if "/guides/" in u]

    routes = list(dict.fromkeys([*STATIC_ROUTES, *collection_paths, *guide_paths, *product_paths]))
    failures: list[str] = []
    seen_product_imgs: set[str] = set()
    seen_collection_imgs: set[str] = set()
    img_cache: dict[str, tuple[int, str, int, int, int]] = {}

    for r in routes:
        code, _, body = fetch(f"{BASE_URL}{r}")
        if code != 200:
            failures.append(f"{r}: HTTP {code}")
            continue
        html = body.decode("utf-8", "replace")
        for tag in REQUIRED_OG:
            if not get_meta(html, "property", tag):
                failures.append(f"{r}: missing {tag}")
        for tag in REQUIRED_TW:
            if not get_meta(html, "name", tag):
                failures.append(f"{r}: missing {tag}")
        if get_meta(html, "property", "og:locale") != "en_IN":
            failures.append(f"{r}: og:locale != en_IN")
        if get_meta(html, "property", "og:image:width") != "1200":
            failures.append(f"{r}: og:image:width != 1200")
        if get_meta(html, "property", "og:image:height") != "630":
            failures.append(f"{r}: og:image:height != 630")
        if get_meta(html, "property", "og:image:type") != "image/jpeg":
            failures.append(f"{r}: og:image:type != image/jpeg")
        if get_meta(html, "name", "twitter:card") != "summary_large_image":
            failures.append(f"{r}: twitter:card != summary_large_image")

        img_url = get_meta(html, "property", "og:image")
        if not img_url:
            continue
        if r.startswith("/product/"):
            if img_url in seen_product_imgs:
                failures.append(f"{r}: duplicate product og:image {img_url}")
            seen_product_imgs.add(img_url)
        if r.startswith("/collections/"):
            if img_url in seen_collection_imgs:
                failures.append(f"{r}: duplicate collection og:image {img_url}")
            seen_collection_imgs.add(img_url)

        if img_url not in img_cache:
            ist, ihdrs, ibody = fetch(img_url)
            ctype = ihdrs.get("content-type", "")
            w = h = 0
            if ist == 200 and "jpeg" in ctype.lower():
                with Image.open(io.BytesIO(ibody)) as im:
                    w, h = im.size
            img_cache[img_url] = (ist, ctype, len(ibody), w, h)
        ist, ctype, sz, w, h = img_cache[img_url]
        if (
            ist != 200
            or "image/jpeg" not in ctype.lower()
            or (w, h) != (1200, 630)
            or sz > 300 * 1024
        ):
            failures.append(
                f"{r}: bad og:image {img_url} (status={ist}, type={ctype}, size={sz}, dims={w}x{h})"
            )

    # Verify Google Merchant & Meta catalog XML feeds deliver 1200x1200 JPEG <300KB images.
    feeds_checked = 0
    for feed_path in ("/feeds/google-merchant.xml", "/feeds/meta-catalog.xml"):
        fst, _, fbody = fetch(f"{BASE_URL}{feed_path}")
        if fst != 200:
            failures.append(f"{feed_path}: HTTP {fst}")
            continue
        fxml = fbody.decode("utf-8", "replace")
        feed_imgs = re.findall(r"<g:image_link>([^<]+)</g:image_link>", fxml)
        if not feed_imgs:
            failures.append(f"{feed_path}: no <g:image_link> entries")
            continue
        for img_url in feed_imgs[:5]:
            ist, ihdrs, ibody = fetch(img_url)
            ctype = ihdrs.get("content-type", "")
            w = h = 0
            if ist == 200 and "jpeg" in ctype.lower():
                with Image.open(io.BytesIO(ibody)) as im:
                    w, h = im.size
            if (
                ist != 200
                or "image/jpeg" not in ctype.lower()
                or (w, h) != (1200, 1200)
                or len(ibody) > 300 * 1024
            ):
                failures.append(
                    f"{feed_path}: bad feed image {img_url} "
                    f"(status={ist}, type={ctype}, size={len(ibody)}, dims={w}x{h})"
                )
            feeds_checked += 1

    print(
        f"PREVIEWS_VERIFY routes={len(routes)} unique_images={len(img_cache)} "
        f"products_checked={len(product_paths)} collections_checked={len(collection_paths)} "
        f"feed_images_checked={feeds_checked} failures={len(failures)}"
    )
    if failures:
        for f in failures[:20]:
            print("  FAIL:", f)
        return 1
    print("OK: All crawled URLs passed OG 1200x630 and feed 1200x1200 JPEG <300KB checks.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
