"""发布单与品类字典路由（listings_router）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, status

from app.api.deps import get_current_student, get_listing_service
from app.models.schemas import (
    CategoryView,
    ListingCreateRequest,
    ListingStatusRequest,
    ListingUpdateRequest,
    ListingView,
    PaginatedListingsResponse,
    StudentView,
)
from app.services.listing_service import ListingService

router = APIRouter(tags=["集市与发布管理"])


@router.get("/api/categories", response_model=list[CategoryView])
def list_categories(
    listing_service: ListingService = Depends(get_listing_service),
) -> list[CategoryView]:
    return listing_service.list_categories()


@router.get("/api/listings", response_model=PaginatedListingsResponse)
def list_market_listings(
    category: str | None = Query(default=None, description="提供品类编码"),
    wantCategory: str | None = Query(default=None, description="期望品类编码"),
    q: str | None = Query(default=None, description="标题或描述关键词"),
    sort: str = Query(default="new", description="排序方式：new 或 title"),
    page: int = Query(default=1, description="页码，从 1 开始"),
    size: int = Query(default=12, description="每页条数，1..50"),
    listing_service: ListingService = Depends(get_listing_service),
) -> PaginatedListingsResponse:
    return listing_service.list_market(
        category=category,
        want_category=wantCategory,
        q=q,
        sort=sort,
        page=page,
        size=size,
    )


@router.get("/api/listings/mine", response_model=PaginatedListingsResponse)
def list_my_listings(
    page: int = Query(default=1),
    size: int = Query(default=20),
    current_student: StudentView = Depends(get_current_student),
    listing_service: ListingService = Depends(get_listing_service),
) -> PaginatedListingsResponse:
    return listing_service.list_mine(student_id=current_student.id, page=page, size=size)


@router.get("/api/listings/{listing_id}", response_model=ListingView)
def get_listing_detail(
    listing_id: str,
    listing_service: ListingService = Depends(get_listing_service),
) -> ListingView:
    return listing_service.get_detail(listing_id)


@router.post("/api/listings", response_model=ListingView, status_code=status.HTTP_201_CREATED)
def create_listing(
    payload: ListingCreateRequest,
    current_student: StudentView = Depends(get_current_student),
    listing_service: ListingService = Depends(get_listing_service),
) -> ListingView:
    # 始终从已校验的会话中取发布者 ID，完全忽略客户端可能夹带的 owner 字段
    return listing_service.create_listing(current_student.id, payload)


@router.put("/api/listings/{listing_id}", response_model=ListingView)
def update_listing(
    listing_id: str,
    payload: ListingUpdateRequest,
    current_student: StudentView = Depends(get_current_student),
    listing_service: ListingService = Depends(get_listing_service),
) -> ListingView:
    return listing_service.update_listing(listing_id, current_student.id, payload)


@router.post("/api/listings/{listing_id}/status", response_model=ListingView)
def change_listing_status(
    listing_id: str,
    payload: ListingStatusRequest,
    current_student: StudentView = Depends(get_current_student),
    listing_service: ListingService = Depends(get_listing_service),
) -> ListingView:
    return listing_service.change_status(listing_id, current_student.id, payload.status)
