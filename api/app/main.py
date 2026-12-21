from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.core.errors import register_exception_handlers
from app.core.monitoring import init_sentry
from app.middleware.security import SecurityMiddleware
from app.routers.account import router as account_router
from app.routers.admin import router as admin_router
from app.routers.admin_media import router as admin_media_router
from app.routers.admin_ops import public_settings_router
from app.routers.admin_ops import router as admin_ops_router
from app.routers.catalog import router as catalog_router
from app.routers.cms import admin_cms_router, public_cms_router
from app.routers.commerce import router as commerce_router
from app.routers.enquiries import router as enquiries_router
from app.routers.growth import router as growth_router
from app.routers.health import router as health_router
from app.routers.hero_slides import admin_hero_slides_router, public_hero_slides_router
from app.routers.marketing import router as marketing_router
from app.routers.media import router as media_router
from app.routers.redirects import router as redirects_router


def create_app() -> FastAPI:
    settings = get_settings()
    init_sentry(settings)
    docs_enabled = not settings.is_production

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        docs_url="/docs" if docs_enabled else None,
        redoc_url="/redoc" if docs_enabled else None,
        openapi_url="/openapi.json" if docs_enabled else None,
    )

    register_exception_handlers(application)

    application.add_middleware(SecurityMiddleware)
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Authorization",
            "Content-Type",
            "X-CSRF-Token",
            "X-Customer-CSRF-Token",
            "X-Request-ID",
        ],
        expose_headers=["X-Request-ID"],
    )

    application.include_router(health_router, prefix=settings.api_v1_prefix)
    application.include_router(account_router, prefix=settings.api_v1_prefix)
    application.include_router(marketing_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_media_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_ops_router, prefix=settings.api_v1_prefix)
    application.include_router(public_settings_router, prefix=settings.api_v1_prefix)
    application.include_router(catalog_router, prefix=settings.api_v1_prefix)
    application.include_router(public_cms_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_cms_router, prefix=settings.api_v1_prefix)
    application.include_router(public_hero_slides_router, prefix=settings.api_v1_prefix)
    application.include_router(admin_hero_slides_router, prefix=settings.api_v1_prefix)
    application.include_router(commerce_router, prefix=settings.api_v1_prefix)
    application.include_router(enquiries_router, prefix=settings.api_v1_prefix)
    application.include_router(growth_router, prefix=settings.api_v1_prefix)
    application.include_router(media_router, prefix=settings.api_v1_prefix)
    application.include_router(redirects_router, prefix=settings.api_v1_prefix)
    return application


app = create_app()
