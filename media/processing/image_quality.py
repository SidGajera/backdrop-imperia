"""Pure-Pillow SSIM quality gate and single-format WebP encoder (PROMPT.md 1.19 & 1.23)."""

from __future__ import annotations

import base64
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

MAIN_MAX_WIDTH = 2560
THUMB_WIDTH = 480
BLUR_WIDTH = 20
DEFAULT_QUALITY = 90
QUALITY_LADDER = (90, 92, 95, 98, 100)
SSIM_THRESHOLD = 0.985

_C1 = (0.01 * 255.0) ** 2
_C2 = (0.03 * 255.0) ** 2


@dataclass(frozen=True)
class EncodedWebPResult:
    data: bytes
    width: int
    height: int
    quality: int
    ssim: float
    flagged: bool


def normalize_for_webp(image: Image.Image) -> Image.Image:
    """Apply EXIF orientation and return RGB/RGBA pixels with no metadata."""
    transposed = ImageOps.exif_transpose(image)
    if transposed.mode in ("RGBA", "LA") or (
        transposed.mode == "P" and "transparency" in transposed.info
    ):
        return transposed.convert("RGBA")
    return transposed.convert("RGB")


def compute_ssim(ref_img: Image.Image, test_img: Image.Image, block_size: int = 8) -> float:
    """Compute Wang et al. mean 8x8 windowed luminance SSIM in pure Python (zero extra deps)."""
    if ref_img.size != test_img.size:
        test_img = test_img.resize(ref_img.size, Image.Resampling.LANCZOS)

    # Cap analysis resolution to 512px max edge so encoding loops stay snappy (<30ms per check).
    w, h = ref_img.size
    max_edge = max(w, h)
    if max_edge > 512:
        scale = 512.0 / max_edge
        tw, th = max(block_size, int(w * scale)), max(block_size, int(h * scale))
        ref_l = ref_img.resize((tw, th), Image.Resampling.BILINEAR).convert("L")
        test_l = test_img.resize((tw, th), Image.Resampling.BILINEAR).convert("L")
    else:
        ref_l = ref_img.convert("L")
        test_l = test_img.convert("L")

    rw, rh = ref_l.size
    # Fallback to global SSIM on tiny images.
    if rw < block_size or rh < block_size:
        ra = ref_l.tobytes()
        ta = test_l.tobytes()
        n = len(ra)
        if n == 0:
            return 1.0
        mx = sum(ra) / n
        my = sum(ta) / n
        vx = sum((x - mx) ** 2 for x in ra) / n
        vy = sum((y - my) ** 2 for y in ta) / n
        cxy = sum((x - mx) * (y - my) for x, y in zip(ra, ta, strict=True)) / n
        num = (2 * mx * my + _C1) * (2 * cxy + _C2)
        den = (mx * mx + my * my + _C1) * (vx + vy + _C2)
        return float(max(0.0, min(1.0, num / den)))

    rb = ref_l.tobytes()
    tb = test_l.tobytes()
    n_blk = block_size * block_size
    total = 0.0
    blocks = 0
    for y0 in range(0, rh - block_size + 1, block_size):
        row_offsets = [y * rw for y in range(y0, y0 + block_size)]
        for x0 in range(0, rw - block_size + 1, block_size):
            sx = 0
            sy = 0
            sxx = 0
            syy = 0
            sxy = 0
            for ro in row_offsets:
                start = ro + x0
                for i in range(block_size):
                    vx_i = rb[start + i]
                    vy_i = tb[start + i]
                    sx += vx_i
                    sy += vy_i
                    sxx += vx_i * vx_i
                    syy += vy_i * vy_i
                    sxy += vx_i * vy_i
            mx = sx / n_blk
            my = sy / n_blk
            vx = max(0.0, sxx / n_blk - mx * mx)
            vy = max(0.0, syy / n_blk - my * my)
            cxy = sxy / n_blk - mx * my
            num = (2.0 * mx * my + _C1) * (2.0 * cxy + _C2)
            den = (mx * mx + my * my + _C1) * (vx + vy + _C2)
            total += num / den
            blocks += 1

    return float(max(0.0, min(1.0, total / blocks))) if blocks else 1.0


def encode_main_webp(
    src_image: Image.Image,
    *,
    max_width: int = MAIN_MAX_WIDTH,
    ssim_threshold: float = SSIM_THRESHOLD,
    quality_ladder: tuple[int, ...] = QUALITY_LADDER,
) -> EncodedWebPResult:
    """Encode main WebP at native width (capped at 2560, never upscaled) passing SSIM gate."""
    img = normalize_for_webp(src_image)
    if img.width > max_width:
        target_h = max(1, round(img.height * (max_width / img.width)))
        ref = img.resize((max_width, target_h), Image.Resampling.LANCZOS)
    else:
        ref = img

    best_bytes = b""
    best_q = quality_ladder[0]
    best_ssim = -1.0

    for q in quality_ladder:
        buf = BytesIO()
        ref.save(buf, format="WEBP", quality=q, method=6, exact=False)
        data = buf.getvalue()
        with Image.open(BytesIO(data)) as decoded:
            dec = decoded.convert(ref.mode)
            score = compute_ssim(ref, dec)
        if score > best_ssim:
            best_bytes = data
            best_q = q
            best_ssim = score
        if score >= ssim_threshold:
            return EncodedWebPResult(
                data=data,
                width=ref.width,
                height=ref.height,
                quality=q,
                ssim=round(score, 5),
                flagged=False,
            )

    return EncodedWebPResult(
        data=best_bytes,
        width=ref.width,
        height=ref.height,
        quality=best_q,
        ssim=round(best_ssim, 5),
        flagged=best_ssim < ssim_threshold,
    )


def encode_thumb_webp(
    src_image: Image.Image,
    *,
    thumb_width: int = THUMB_WIDTH,
    quality: int = 86,
) -> tuple[bytes, int, int]:
    """Encode single 480px thumb WebP (never upscaled)."""
    img = normalize_for_webp(src_image)
    if img.width > thumb_width:
        target_h = max(1, round(img.height * (thumb_width / img.width)))
        resized = img.resize((thumb_width, target_h), Image.Resampling.LANCZOS)
    else:
        resized = img
    buf = BytesIO()
    resized.save(buf, format="WEBP", quality=quality, method=6)
    return buf.getvalue(), resized.width, resized.height


def encode_blur_data_url(src_image: Image.Image) -> str:
    """Build inline base64 WebP blur placeholder stored in MySQL (no disk file)."""
    img = normalize_for_webp(src_image)
    ratio = img.height / img.width
    blur_h = max(1, round(BLUR_WIDTH * ratio))
    tiny = img.resize((BLUR_WIDTH, blur_h), Image.Resampling.LANCZOS)
    blurred = tiny.filter(ImageFilter.GaussianBlur(radius=1.2))
    buf = BytesIO()
    blurred.save(buf, format="WEBP", quality=50, method=4)
    encoded = base64.b64encode(buf.getvalue()).decode("ascii")
    return f"data:image/webp;base64,{encoded}"


def assert_single_delivery_format(keys: list[str]) -> None:
    """Refuse to write more than one delivery format for the same photo (PROMPT.md 1.23)."""
    delivery_exts: set[str] = set()
    for key in keys:
        low = key.lower()
        if "-og-1200w.jpg" in low or "-feed-1200w.jpg" in low or "/original/" in f"/{low}":
            continue
        ext = Path(low).suffix
        if ext:
            delivery_exts.add(ext)
    if delivery_exts - {".webp"}:
        raise ValueError(
            f"Single-format policy violation: disallowed delivery formats {sorted(delivery_exts)}"
        )


def atomic_write_bytes(target_path: Path, data: bytes) -> None:
    """Write via temp sibling file and atomic replace so half-written files never appear."""
    target_path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = target_path.with_suffix(target_path.suffix + ".tmp")
    tmp_path.write_bytes(data)
    tmp_path.replace(target_path)
