"""API router aggregation (W5-owned)."""

from __future__ import annotations

from fastapi import APIRouter

from app.api.routes import deals, decisions, evaluation, health, meta, preferences

router = APIRouter()
router.include_router(health.router)
router.include_router(meta.router)
router.include_router(deals.router)
router.include_router(decisions.router)
router.include_router(preferences.router)
router.include_router(evaluation.router)

__all__ = ["router"]
