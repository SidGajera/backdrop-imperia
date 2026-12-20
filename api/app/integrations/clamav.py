"""ClamAV antivirus scan hook for uploaded media bytes (enabled with CLAMAV_SCAN=true)."""

import os
import shutil
import subprocess
import tempfile
from pathlib import Path


class MalwareDetectedError(RuntimeError):
    """Raised when ClamAV flags uploaded content or fails while required."""


def scan_bytes_with_clamav(data: bytes, filename: str = "upload.bin") -> str:
    if os.getenv("CLAMAV_SCAN", "false").lower() != "true":
        return "skipped_disabled"

    clamscan = shutil.which("clamscan")
    if not clamscan:
        raise MalwareDetectedError("CLAMAV_SCAN=true but `clamscan` binary is not installed.")

    suffix = Path(filename).suffix[:12] or ".bin"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)

    try:
        result = subprocess.run(
            [clamscan, "--no-summary", str(tmp_path)],
            capture_output=True,
            text=True,
            check=False,
            timeout=30,
        )
    finally:
        tmp_path.unlink(missing_ok=True)

    if result.returncode == 1:
        raise MalwareDetectedError(f"ClamAV flagged upload: {result.stdout.strip()}")
    if result.returncode != 0:
        raise MalwareDetectedError(f"ClamAV scan error: {result.stderr.strip()}")
    return "clean"
