from pathlib import Path
from unittest.mock import patch
from urllib.parse import urlparse

import pytest
from alembic import command
from alembic.config import Config
from app.core.config import Settings
from app.integrations.storage import (
    LocalStorageAdapter,
    S3StorageAdapter,
    StorageError,
    build_storage_adapter,
    normalize_object_key,
)
from app.main import create_app
from fastapi.testclient import TestClient
from scripts.seed import seed_collections
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def test_normalize_object_key_blocks_traversal() -> None:
    assert normalize_object_key("media/images/2026/12/abc/640.webp") == (
        "media/images/2026/12/abc/640.webp"
    )
    with pytest.raises(StorageError):
        normalize_object_key("../secret.txt")
    with pytest.raises(StorageError):
        normalize_object_key("media/../../etc/passwd")
    with pytest.raises(StorageError):
        normalize_object_key("")


def test_local_storage_signed_upload_and_serve(tmp_path: Path) -> None:
    storage_dir = tmp_path / "media-storage"
    adapter = LocalStorageAdapter(
        root_dir=storage_dir,
        public_base_url="http://testserver/api/v1/media/files",
        upload_endpoint_url="http://testserver/api/v1/media/upload",
        signing_secret="test-secret-key",
    )
    spec = adapter.create_signed_upload(
        object_key="images/2026/12/test/sample.txt",
        content_type="text/plain",
        max_bytes=1024,
        expires_in_seconds=300,
    )
    assert spec.driver == "local"
    assert spec.method == "PUT"

    app = create_app()
    client = TestClient(app)
    parsed = urlparse(spec.upload_url)
    path_and_query = f"{parsed.path}?{parsed.query}"

    with patch("app.routers.media.get_storage_adapter", return_value=adapter):
        upload_resp = client.put(
            path_and_query,
            content=b"backdrop-imperia-test",
            headers=spec.headers,
        )
        assert upload_resp.status_code == 201
        assert adapter.exists("images/2026/12/test/sample.txt")

        bad_resp = client.put(
            path_and_query.replace("sig=", "sig=0"),
            content=b"tampered",
            headers=spec.headers,
        )
        assert bad_resp.status_code == 403

        get_resp = client.get("/api/v1/media/files/images/2026/12/test/sample.txt")
        assert get_resp.status_code == 200
        assert get_resp.content == b"backdrop-imperia-test"
        assert "immutable" in get_resp.headers["cache-control"]


def test_build_storage_adapter_selects_driver(tmp_path: Path) -> None:
    local_settings = Settings(
        media_storage_driver="local",
        media_local_root=str(tmp_path / "local"),
    )
    s3_settings = Settings(
        media_storage_driver="s3",
        s3_bucket="test-bucket",
        media_cdn_url="https://media.backdropimperia.com",
    )
    assert isinstance(build_storage_adapter(local_settings), LocalStorageAdapter)
    assert isinstance(build_storage_adapter(s3_settings), S3StorageAdapter)


def test_seed_collections_is_idempotent(alembic_config: Config, sqlite_engine: Engine) -> None:
    command.upgrade(alembic_config, "head")
    with Session(sqlite_engine) as session:
        first_count = seed_collections(session)
        second_count = seed_collections(session)

    assert first_count == 5
    assert second_count == 0
