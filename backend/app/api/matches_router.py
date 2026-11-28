"""交换匹配、全局图谱概览与维护检测路由（matches_router）。"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query

from app.api.deps import get_import_service, get_match_service, get_repo
from app.core.errors import ValidationAppError
from app.models.schemas import (
    DemoResetRequest,
    DemoScenarioRequest,
    IntegrityReport,
    MatchResponse,
)
from app.repositories.graph_repo import GraphRepository
from app.services.import_service import ImportService
from app.services.match_service import MatchService

router = APIRouter(tags=["交换匹配与图谱诊断"])


@router.get("/api/matches", response_model=MatchResponse)
def query_matches(
    listingId: str = Query(..., min_length=1, description="起点发布单编号"),
    size: int = Query(default=2, description="交换人数（仅支持 2 或 3）"),
    match_service: MatchService = Depends(get_match_service),
) -> MatchResponse:
    return match_service.find_cycles(listing_id=listingId, size=size)


@router.get("/api/graph/overview")
def get_graph_overview(
    import_service: ImportService = Depends(get_import_service),
) -> dict[str, Any]:
    return import_service.get_graph_overview()


@router.get("/api/health")
def health_check(repo: GraphRepository = Depends(get_repo)) -> dict[str, Any]:
    return repo.health_check()


@router.get("/api/admin/integrity", response_model=IntegrityReport)
def check_graph_integrity(
    import_service: ImportService = Depends(get_import_service),
) -> IntegrityReport:
    return import_service.check_integrity()


@router.post("/api/demo/reset")
def reset_demo_data(
    payload: DemoResetRequest,
    import_service: ImportService = Depends(get_import_service),
) -> dict[str, Any]:
    if not payload.force:
        raise ValidationAppError(
            "为防止误清空，重置演示数据必须显式传入 force=true",
            detail={"field": "force"},
        )
    return import_service.import_demo(reset=True)


@router.post("/api/demo/scenario")
def switch_demo_scenario(
    payload: DemoScenarioRequest,
    import_service: ImportService = Depends(get_import_service),
) -> dict[str, Any]:
    return import_service.apply_scenario(payload.scenario)
