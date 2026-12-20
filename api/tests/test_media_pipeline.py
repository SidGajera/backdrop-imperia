import sys
from pathlib import Path
from unittest.mock import patch

import pytest
from alembic import command
from alembic.config import Config
from app.integrations.storage import LocalStorageAdapter
from app.main import create_app
from fastapi.testclient import TestClient
from PIL import Image, TiffImagePlugin
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

REPO_ROOT = Path(__file__).resolve().parents[2]
PROCESSING_DIR = REPO_ROOT / "media" / "processing"
if str(PROCESSING_DIR) not in sys.path:
    sys.path.insert(0, str(PROCESSING_DIR))

from process_media import (  # noqa: E402
    _has_gps_exif,
    process_file,
    sniff_mime,
)


def _create_jpeg_with_gps(target: Path, size: tuple[int, int] = (1400, 900)) -> None:
    img = Image.new("RGB", size, color=(200, 185, 165))
    rational = TiffImagePlugin.IFDRational
    exif = Image.Exif()
    exif[34853] = {
        1: "N",
        2: (rational(21, 1), rational(10, 1), rational(12, 1)),
        3: "E",
        4: (rational(72, 1), rational(50, 1), rational(0, 1)),
    }
    img.save(target, format="JPEG", exif=exif.tobytes(), quality=90)


def test_sniff_mime_rejects_disguised_file(tmp_path: Path) -> None:
    fake_jpg = tmp_path / "malicious.jpg"
    fake_jpg.write_bytes(b"not really an image at all")
    with pytest.raises(ValueError, match="Unsupported or unrecognized"):
        sniff_mime(fake_jpg)


def test_process_image_strips_gps_and_generates_all_variants(tmp_path: Path) -> None:
    src = tmp_path / "sample-backdrop.jpg"
    _create_jpeg_with_gps(src)

    with Image.open(src) as original:
        assert _has_gps_exif(original) is True

    storage = LocalStorageAdapter(
        root_dir=tmp_path / "storage",
        public_base_url="http://testserver/api/v1/media/files",
        upload_endpoint_url="http://testserver/api/v1/media/upload",
        signing_secret="test-secret",
    )
    manifest = process_file(
        source_path=src,
        derived_root=tmp_path / "derived",
        manifest_root=tmp_path / "manifests",
        storage=storage,
        max_image_bytes=25 * 1024 * 1024,
        max_video_bytes=200 * 1024 * 1024,
        register_db=False,
    )

    assert manifest["exif_gps_detected_and_stripped"] is True
    assert manifest["blur_data_url"].startswith("data:image/webp;base64,")
    assert set(manifest["variants"].keys()) == {"320", "640", "960", "1280", "1920"}

    for slot in ("320", "640", "960", "1280", "1920"):
        webp_key = manifest["variants"][slot]["webp"]["key"]
        avif_key = manifest["variants"][slot]["avif"]["key"]
        assert storage.exists(webp_key)
        assert storage.exists(avif_key)
        with Image.open(storage.resolve_path(webp_key)) as derived_webp:
            assert _has_gps_exif(derived_webp) is False

    assert (tmp_path / "manifests" / f"{manifest['asset_id']}.json").is_file()


def test_signed_upload_and_register_endpoints(
    alembic_config: Config,
    sqlite_engine: Engine,
    tmp_path: Path,
) -> None:
    command.upgrade(alembic_config, "head")
    storage = LocalStorageAdapter(
        root_dir=tmp_path / "storage",
        public_base_url="http://testserver/api/v1/media/files",
        upload_endpoint_url="http://testserver/api/v1/media/upload",
        signing_secret="test-secret",
    )

    app = create_app()

    def override_get_db() -> object:
        with Session(sqlite_engine) as session:
            yield session

    from app.core.database import get_db

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app)

    with patch("app.routers.media.get_storage_adapter", return_value=storage):
        bad_mime = client.post(
            "/api/v1/media/signed-upload",
            json={
                "asset_type": "images",
                "variant": "original",
                "ext": "svg",
                "content_type": "image/svg+xml",
                "max_bytes": 1024,
            },
        )
        assert bad_mime.status_code == 415

        signed = client.post(
            "/api/v1/media/signed-upload",
            json={
                "asset_type": "images",
                "asset_id": "abc12345",
                "variant": "1280",
                "ext": "webp",
                "content_type": "image/webp",
                "max_bytes": 50000,
            },
        )
        assert signed.status_code == 200
        signed_body = signed.json()
        assert signed_body["driver"] == "local"
        assert signed_body["object_key"].endswith("/abc12345/1280.webp")

        reg = client.post(
            "/api/v1/media/register",
            json={
                "object_key": signed_body["object_key"],
                "asset_type": "image",
                "mime_type": "image/webp",
                "width": 1280,
                "height": 960,
                "alt_text": "Test backdrop",
                "status": "ready",
            },
        )
        assert reg.status_code == 201
        asset_id = reg.json()["id"]

        reg_again = client.post(
            "/api/v1/media/register",
            json={
                "object_key": signed_body["object_key"],
                "asset_type": "image",
                "mime_type": "image/webp",
                "width": 1280,
                "height": 960,
                "alt_text": "Updated alt text",
                "status": "ready",
            },
        )
        assert reg_again.status_code == 201
        assert reg_again.json()["id"] == asset_id
        assert reg_again.json()["alt_text"] == "Updated alt text"

        listing = client.get("/api/v1/media/assets")
        assert listing.status_code == 200
        assert len(listing.json()) == 1

        single = client.get(f"/api/v1/media/assets/{asset_id}")
        assert single.status_code == 200
        assert single.json()["id"] == asset_id
