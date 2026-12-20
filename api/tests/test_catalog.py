from collections.abc import Generator

from alembic import command
from alembic.config import Config
from app.core.database import get_db
from app.main import create_app
from fastapi.testclient import TestClient
from scripts.seed import seed_collections, seed_products
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session


def _make_catalog_client(alembic_config: Config, sqlite_engine: Engine) -> TestClient:
    command.upgrade(alembic_config, "head")
    with Session(sqlite_engine) as session:
        seed_collections(session)
        seed_products(session)

    app = create_app()

    def override_get_db() -> Generator[Session, None, None]:
        with Session(sqlite_engine) as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    return TestClient(app)


def test_seed_products_is_idempotent(alembic_config: Config, sqlite_engine: Engine) -> None:
    command.upgrade(alembic_config, "head")
    with Session(sqlite_engine) as session:
        c1 = seed_collections(session)
        p1, v1 = seed_products(session)
        c2 = seed_collections(session)
        p2, v2 = seed_products(session)

    assert c1 == 5
    assert p1 == 12
    assert v1 == 48
    assert (c2, p2, v2) == (0, 0, 0)


def test_collections_list_and_detail(alembic_config: Config, sqlite_engine: Engine) -> None:
    client = _make_catalog_client(alembic_config, sqlite_engine)

    res = client.get("/api/v1/collections")
    assert res.status_code == 200
    cols = res.json()
    slugs = [c["slug"] for c in cols]
    assert {"newborn", "birthday", "maternity", "festival", "studio"}.issubset(slugs)

    birthday = next(c for c in cols if c["slug"] == "birthday")
    assert birthday["product_count"] == 7

    detail = client.get("/api/v1/collections/newborn")
    assert detail.status_code == 200
    assert detail.json()["slug"] == "newborn"
    assert detail.json()["product_count"] == 1

    missing = client.get("/api/v1/collections/does-not-exist")
    assert missing.status_code == 404


def test_products_list_pagination_and_facets(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client = _make_catalog_client(alembic_config, sqlite_engine)

    page1 = client.get("/api/v1/products?page=1&page_size=5")
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 12
    assert body1["page"] == 1
    assert body1["page_size"] == 5
    assert body1["total_pages"] == 3
    assert len(body1["items"]) == 5
    assert body1["items"][0]["primary_media"] is None
    assert len(body1["facets"]["occasions"]) >= 4
    assert len(body1["facets"]["styles"]) >= 3
    assert len(body1["facets"]["sizes"]) == 4

    page3 = client.get("/api/v1/products?page=3&page_size=5")
    assert page3.status_code == 200
    assert len(page3.json()["items"]) == 2


def test_products_filters_and_invalid_price(
    alembic_config: Config,
    sqlite_engine: Engine,
) -> None:
    client = _make_catalog_client(alembic_config, sqlite_engine)

    by_occasion = client.get("/api/v1/products?occasion=festival")
    assert by_occasion.status_code == 200
    assert by_occasion.json()["total"] == 2

    by_style = client.get("/api/v1/products?style=pastel")
    assert by_style.status_code == 200
    assert by_style.json()["total"] == 4

    by_collection = client.get("/api/v1/products?collection=maternity")
    assert by_collection.status_code == 200
    assert by_collection.json()["total"] == 2

    by_size = client.get("/api/v1/products?size=8x10")
    assert by_size.status_code == 200
    assert by_size.json()["total"] == 12

    by_price = client.get("/api/v1/products?min_price_paise=140000&max_price_paise=170000")
    assert by_price.status_code == 200
    slugs = {item["slug"] for item in by_price.json()["items"]}
    assert slugs == {"beach-day", "festive-marigold-arch"}

    bad_range = client.get("/api/v1/products?min_price_paise=200000&max_price_paise=100000")
    assert bad_range.status_code == 422

    empty = client.get("/api/v1/products?occasion=nonexistent")
    assert empty.status_code == 200
    assert empty.json()["total"] == 0
    assert empty.json()["items"] == []


def test_products_search_and_sort(alembic_config: Config, sqlite_engine: Engine) -> None:
    client = _make_catalog_client(alembic_config, sqlite_engine)

    search = client.get("/api/v1/products?q=jungle")
    assert search.status_code == 200
    assert search.json()["total"] == 1
    assert search.json()["items"][0]["slug"] == "jungle-safari"

    desc = client.get("/api/v1/products?sort=price_desc&page_size=12")
    prices_desc = [item["starting_price_paise"] for item in desc.json()["items"]]
    assert prices_desc == sorted(prices_desc, reverse=True)

    asc = client.get("/api/v1/products?sort=price_asc&page_size=12")
    prices_asc = [item["starting_price_paise"] for item in asc.json()["items"]]
    assert prices_asc == sorted(prices_asc)

    alpha = client.get("/api/v1/products?sort=name_asc&page_size=12")
    names = [item["name"] for item in alpha.json()["items"]]
    assert names == sorted(names)


def test_product_detail_and_not_found(alembic_config: Config, sqlite_engine: Engine) -> None:
    client = _make_catalog_client(alembic_config, sqlite_engine)

    res = client.get("/api/v1/products/jungle-safari")
    assert res.status_code == 200
    body = res.json()
    assert body["name"] == "Jungle Safari"
    assert [v["size_label"] for v in body["variants"]] == [
        "5 x 7 ft",
        "6 x 8 ft",
        "8 x 8 ft",
        "8 x 10 ft",
    ]
    assert body["review_summary"] == {"review_count": 0, "average_rating": None}
    assert len(body["related"]) == 3
    assert all(r["slug"] != "jungle-safari" for r in body["related"])

    missing = client.get("/api/v1/products/no-such-backdrop")
    assert missing.status_code == 404
