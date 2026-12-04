# Phase 10.2 Release Checklist

- [x] Demo `_ACTIVE_KEYS`, `_ACTIVE_SESSIONS`, `house-of-indya`, `fit_score=0.94`, and `/dev-files/` removed
- [x] `WidgetConfig`, `WidgetUploadReservation`, `WidgetAnalyticsEvent`, and `0062_widget_production_integration` added
- [x] Strict HTTPS origin validation + hashed session tokens (`wses_...`) implemented and unit tested
- [x] Private upload reservation, PIL byte/EXIF validation, signed URL retrieval, and honest `INSUFFICIENT_DATA` fit fallback unit tested
- [x] Browser widget v2 (`static/widget/v2/fashx-widget.js`) and `tests/fixtures/widget/merchant-product.html` created
- [ ] Run `alembic upgrade head; downgrade -1; upgrade head; alembic check` against PostgreSQL (`PENDING`)
- [ ] Wire `POST /widget/v1/tryon` to production VTO orchestration job creator for anonymous widget sessions (`PENDING`)
- [ ] Execute Playwright browser tests on verified HTTPS staging merchant domain (`PENDING`)
