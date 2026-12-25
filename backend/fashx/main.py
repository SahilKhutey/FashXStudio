import sys
from pathlib import Path
from typing import Any

# Ensure workspace packages and backend modules are discoverable
_repo_root = Path(__file__).resolve().parent.parent.parent
if str(_repo_root / "backend") not in sys.path:
    sys.path.insert(0, str(_repo_root / "backend"))
if str(_repo_root / "packages") not in sys.path:
    sys.path.insert(0, str(_repo_root / "packages"))

from fastapi import Depends, FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware

from fashx.catalog.router import router as catalog_router
from fashx.catalog.search.router import router as search_router
from fashx.catalog.size_charts.router import router as size_charts_router
from fashx.catalog.size_charts.router import systems_router as size_systems_router
from fashx.commerce_wardrobe.router import router as commerce_wardrobe_router
from fashx.config.router import router as config_router
from fashx.core.logging import configure_logging
from fashx.core.observability import ContextFilter, configure_sentry
from fashx.core.settings import get_settings
from fashx.features.router import router as features_router
from fashx.fit.router import router as fit_router
from fashx.gateway.errors import install_exception_handlers
from fashx.gateway.middleware import RequestContextMiddleware
from fashx.health.router import healthz_router
from fashx.health.router import router as health_router
from fashx.profile.fit_router import router as fit_profile_router
from fashx.profile.router import router as profile_router
from fashx.recommendation.feed_router import feed_router
from fashx.recommendation.router import router as recommendation_router
from fashx.tryon.router import router as tryon_router
from fashx.visual.router import router as visual_router


def create_app(settings: Any | None = None) -> FastAPI:
    if settings is None:
        settings = get_settings()
    if getattr(settings, "is_hosted", False):
        from fashx.core.release_config import validate_release_config

        validate_release_config(settings.to_release_config())
    configure_logging(settings.log_level)
    configure_sentry(settings)

    app = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        docs_url="/docs" if not settings.is_production else None,
        redoc_url="/redoc" if not settings.is_production else None,
        openapi_url="/openapi.json" if not settings.is_production else None,
    )

    from fashx.core.runtime import get_core_runtime
    from fashx.security.headers import SecurityHeadersMiddleware

    runtime = get_core_runtime()
    app.state.core_runtime = runtime

    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(RequestContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
        allow_headers=[
            "Accept",
            "Authorization",
            "Content-Type",
            "Idempotency-Key",
            "X-Merchant-ID",
            "X-Request-ID",
            "X-Tenant-ID",
            "X-Trace-ID",
            "X-Widget-Session",
        ],
    )

    import logging

    for handler in logging.getLogger().handlers:
        handler.addFilter(ContextFilter())

    install_exception_handlers(app)
    from fashx.account.router import router as account_router
    from fashx.api.v1.feedback import router as feedback_router
    from fashx.api.v1.me import router as me_router
    from fashx.api.v1.onboarding import router as onboarding_router
    from fashx.api.v1.ranking import admin_router as ranking_admin_router
    from fashx.api.v1.ranking import router as ranking_router
    from fashx.catalog.admin_router import router as admin_catalog_router
    from fashx.catalog.customer_router import customer_garment_router
    from fashx.catalog.errors import (
        CatalogAuthorizationError,
        catalog_authorization_error_handler,
    )
    from fashx.catalog.metrics.router import router as catalog_metrics_router
    from fashx.catalog.operations.router import router as catalog_operations_router
    from fashx.media.errors import MediaError, media_error_handler
    from fashx.media.router import router as media_router
    from fashx.security.deps import get_principal, require_role
    from fashx.security.errors import ApiError, api_error_handler

    app.add_exception_handler(ApiError, api_error_handler)
    app.add_exception_handler(MediaError, media_error_handler)
    app.add_exception_handler(CatalogAuthorizationError, catalog_authorization_error_handler)
    app.include_router(health_router)
    app.include_router(healthz_router)
    app.include_router(config_router, prefix="/api/v1")
    app.include_router(account_router, prefix="/api/v1")
    app.include_router(me_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(onboarding_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(features_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(fit_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(fit_profile_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(profile_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(media_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    from fashx.admin.router import router as admin_router

    app.include_router(admin_router, prefix="/api/v1")
    app.include_router(admin_catalog_router, prefix="/api/v1")
    app.include_router(catalog_operations_router, prefix="/api/v1")
    app.include_router(catalog_metrics_router, prefix="/api/v1")
    app.include_router(
        customer_garment_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    app.include_router(
        size_charts_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    app.include_router(
        size_systems_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    app.include_router(
        catalog_router, prefix="/api/v1", dependencies=[Depends(require_role("admin"))]
    )
    app.include_router(
        recommendation_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    app.include_router(ranking_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(feedback_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(
        ranking_admin_router, prefix="/api/v1", dependencies=[Depends(require_role("admin"))]
    )
    app.include_router(feed_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(tryon_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(
        commerce_wardrobe_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    if not settings.is_production:
        app.include_router(visual_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(
        search_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    try:
        from app.modules.customization.api.routes import router as customization_router
    except ModuleNotFoundError:
        from backend.app.modules.customization.api.routes import router as customization_router

    app.include_router(
        customization_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    from fashx.pilot.ops_router import router as pilot_ops_router
    from fashx.pilot.router import router as pilot_router

    app.include_router(pilot_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(pilot_router, dependencies=[Depends(get_principal)])
    app.include_router(pilot_ops_router, prefix="/api/v1")

    from fashx.b2b.tenants.router import (
        merchant_router as b2b_merchant_tenant_router,
    )
    from fashx.b2b.tenants.router import (
        platform_router as b2b_platform_merchant_router,
    )

    app.include_router(b2b_merchant_tenant_router, prefix="/api/v1")
    app.include_router(b2b_platform_merchant_router, prefix="/api/v1")

    from fashx.merchant_dashboard.router import router as merchant_dashboard_router

    app.include_router(merchant_dashboard_router, prefix="/api/v1")

    from fashx.api.v1.merchant_analytics import router as merchant_analytics_router
    from fashx.api.v1.merchant_commerce import router as merchant_commerce_router
    from fashx.api.v1.shopify_webhooks import router as shopify_webhooks_router

    app.include_router(merchant_analytics_router, prefix="/api/v1")
    app.include_router(merchant_commerce_router, prefix="/api/v1")
    app.include_router(shopify_webhooks_router, prefix="/api/v1")

    if settings.enable_b2b:
        from fashx.b2b.dashboard import router as b2b_merchant_router
        from fashx.b2b.widget import router as b2b_widget_router

        app.include_router(b2b_widget_router)
        app.include_router(b2b_merchant_router)
        app.include_router(b2b_merchant_router, prefix="/api/v1")

    if settings.env in ("dev", "test") and settings.storage_backend == "local":
        from pathlib import Path

        from fastapi import HTTPException
        from fastapi.responses import FileResponse

        from fashx.core.dependencies import get_storage

        dev_storage_root = Path(settings.local_storage_dir).resolve()
        DEV_MIME = {
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
            ".png": "image/png",
            ".webp": "image/webp",
        }

        @app.get("/dev-files/{file_path:path}", include_in_schema=False)
        def serve_dev_file(
            file_path: str,
            exp: int = 0,
            sig: str = "",
            storage: Any = Depends(get_storage),
        ) -> FileResponse:
            verify_fn = getattr(storage, "verify", None)
            if not verify_fn or not verify_fn(file_path, exp, sig):
                raise HTTPException(status_code=403, detail="Invalid or expired signature")
            root = Path(getattr(storage, "root", dev_storage_root)).resolve()
            p = (root / file_path).resolve()
            if root not in p.parents or not p.is_file() or p.suffix.lower() not in DEV_MIME:
                raise HTTPException(status_code=404, detail="File not found")
            return FileResponse(
                p, media_type=DEV_MIME[p.suffix.lower()], headers={"Cache-Control": "no-store"}
            )

        @app.put("/dev-files/{file_path:path}", include_in_schema=False)
        async def upload_dev_file(
            file_path: str,
            request: Request,
            exp: int = 0,
            sig: str = "",
            storage: Any = Depends(get_storage),
        ) -> Response:
            verify_fn = getattr(storage, "verify", None)
            if not verify_fn or not verify_fn(file_path, exp, sig):
                raise HTTPException(status_code=403, detail="Invalid or expired signature")
            root = Path(getattr(storage, "root", dev_storage_root)).resolve()
            p = (root / file_path).resolve()
            if root not in p.parents:
                raise HTTPException(status_code=404, detail="File not found")
            body = await request.body()
            content_type = request.headers.get("content-type", "application/octet-stream")
            storage.put(file_path, body, content_type=content_type)
            return Response(status_code=200)

    from fashx.api.v1.analytics import router as analytics_router
    from fashx.api.v1.cart import router as cart_router
    from fashx.api.v1.checkout import router as checkout_router
    from fashx.api.v1.commerce import router as commerce_router
    from fashx.api.v1.customer import router as customer_router
    from fashx.api.v1.fashion import router as fashion_router
    from fashx.api.v1.fulfillment import router as fulfillment_router
    from fashx.api.v1.inventory import router as inventory_router
    from fashx.api.v1.orders import router as orders_router
    from fashx.api.v1.payments import router as payments_router
    from fashx.api.v1.pricing import router as pricing_router
    from fashx.api.v1.promotions import router as promotions_router
    from fashx.api.v1.recommendations import router as recommendations_router
    from fashx.api.v1.returns import router as returns_router
    from fashx.api.v1.system import router as system_router
    from fashx.api.v1.trends import router as trends_router
    from fashx.core.bootstrap import register_core_services
    from fashx.core.errors import CoreError
    from fashx.integration.errors import core_error_handler

    app.add_exception_handler(CoreError, core_error_handler)
    register_core_services(runtime)
    app.include_router(fashion_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(commerce_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(customer_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(pricing_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(
        recommendations_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
    )
    app.include_router(trends_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(analytics_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
    app.include_router(system_router, prefix="/api/v1")

    import os

    enable_frozen = settings.enable_frozen or os.getenv("FASHX_ENABLE_FROZEN", "0") == "1"
    if enable_frozen:
        from fashx.visual.router import visual_shopping_frozen_router

        app.include_router(
            visual_shopping_frozen_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
        )
        app.include_router(
            inventory_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
        )
        app.include_router(
            promotions_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
        )
        app.include_router(cart_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
        app.include_router(checkout_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
        app.include_router(orders_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
        app.include_router(payments_router, prefix="/api/v1", dependencies=[Depends(get_principal)])
        app.include_router(
            fulfillment_router, prefix="/api/v1", dependencies=[Depends(get_principal)]
        )
        app.include_router(returns_router, prefix="/api/v1", dependencies=[Depends(get_principal)])

    @app.get("/", tags=["system"])
    async def root() -> dict[str, str]:
        return {"service": settings.app_name, "version": settings.app_version, "status": "ok"}

    return app


app = create_app()
