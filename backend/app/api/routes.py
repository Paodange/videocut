"""Top-level API router."""

from fastapi import APIRouter

from app.api.v1.analysis import router as analysis_router
from app.api.v1.assets import router as assets_router
from app.api.v1.clips import router as clips_router
from app.api.v1.edit_versions import router as edit_versions_router
from app.api.v1.health import router as health_router
from app.api.v1.optimization_reports import router as optimization_reports_router
from app.api.v1.performance import router as performance_router
from app.api.v1.runtime import router as runtime_router
from app.api.v1.style_profiles import router as style_profiles_router

api_router = APIRouter()
api_router.include_router(health_router, tags=["health"])
api_router.include_router(assets_router, prefix="/assets", tags=["assets"])
api_router.include_router(analysis_router, prefix="/analysis", tags=["analysis"])
api_router.include_router(clips_router, prefix="/clips", tags=["clips"])
api_router.include_router(edit_versions_router, prefix="/edit-versions", tags=["edit-versions"])
api_router.include_router(
    optimization_reports_router,
    prefix="/optimization-reports",
    tags=["optimization-reports"],
)
api_router.include_router(performance_router, prefix="/performance", tags=["performance"])
api_router.include_router(runtime_router, prefix="/runtime", tags=["runtime"])
api_router.include_router(style_profiles_router, prefix="/style-profiles", tags=["style-profiles"])
