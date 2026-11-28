"""发布管理与集市浏览服务（ListingService）。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

from neo4j import ManagedTransaction

from app.core.errors import (
    ForbiddenError,
    NotFoundError,
    StateConflictError,
    ValidationAppError,
)
from app.core.lock import GraphLock
from app.models.schemas import (
    CategoryView,
    ListingCreateRequest,
    ListingStatus,
    ListingUpdateRequest,
    ListingView,
    PaginatedListingsResponse,
)
from app.repositories.graph_repo import GraphRepository

ALLOWED_SORTS = {"new", "title"}


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def to_listing_view(row: dict[str, Any], cat_map: dict[str, str]) -> ListingView:
    offer = str(row["offerCategory"])
    want = str(row["wantCategory"])
    return ListingView(
        id=str(row["id"]),
        title=str(row["title"]),
        description=str(row.get("description") or ""),
        offerCategory=offer,
        offerCategoryName=cat_map.get(offer, offer),
        wantCategory=want,
        wantCategoryName=cat_map.get(want, want),
        status=row["status"],  # type: ignore[arg-type]
        ownerId=str(row["ownerId"]),
        ownerName=str(row["ownerName"]),
        ownerStudentNo=str(row["ownerStudentNo"]),
        createdAt=str(row["createdAt"]),
        updatedAt=str(row["updatedAt"]),
        outDegree=int(row.get("outDegree") or 0),
        inDegree=int(row.get("inDegree") or 0),
    )


class ListingService:
    """负责品类字典查询、集市浏览、发布单 CRUD、所有权校验及同事务关系重建。"""

    def __init__(self, repo: GraphRepository, lock: GraphLock) -> None:
        self._repo = repo
        self._lock = lock

    def list_categories(self) -> list[CategoryView]:
        def _tx(tx: ManagedTransaction) -> list[dict[str, object]]:
            return self._repo.list_categories(tx)

        with self._lock.read_lock():
            rows = self._repo.execute_read(_tx)
        return [CategoryView(**r) for r in rows]  # type: ignore[arg-type]

    def list_market(
        self,
        *,
        category: str | None = None,
        want_category: str | None = None,
        q: str | None = None,
        sort: str = "new",
        page: int = 1,
        size: int = 12,
    ) -> PaginatedListingsResponse:
        if sort not in ALLOWED_SORTS:
            raise ValidationAppError(
                "排序参数不合法，仅支持 new 或 title",
                detail={"field": "sort", "allowed": sorted(ALLOWED_SORTS)},
            )
        if page < 1:
            raise ValidationAppError("页码必须大于等于 1", detail={"field": "page"})
        if size < 1 or size > 50:
            raise ValidationAppError("每页条数须在 1 到 50 之间", detail={"field": "size"})

        def _tx(tx: ManagedTransaction) -> PaginatedListingsResponse:
            cat_map = self._repo.get_category_map(tx)
            if category and category not in cat_map:
                raise ValidationAppError(
                    f"提供品类编码 {category} 不在字典中",
                    detail={"field": "category"},
                )
            if want_category and want_category not in cat_map:
                raise ValidationAppError(
                    f"期望品类编码 {want_category} 不在字典中",
                    detail={"field": "wantCategory"},
                )
            rows, total = self._repo.list_market_listings(
                tx,
                category=category,
                want_category=want_category,
                q=q,
                sort=sort,
                page=page,
                size=size,
            )
            return PaginatedListingsResponse(
                items=[to_listing_view(r, cat_map) for r in rows],
                total=total,
                page=page,
                size=size,
            )

        with self._lock.read_lock():
            return self._repo.execute_read(_tx)

    def list_mine(
        self,
        *,
        student_id: str,
        page: int = 1,
        size: int = 20,
    ) -> PaginatedListingsResponse:
        if page < 1:
            raise ValidationAppError("页码必须大于等于 1", detail={"field": "page"})
        if size < 1 or size > 50:
            raise ValidationAppError("每页条数须在 1 到 50 之间", detail={"field": "size"})

        def _tx(tx: ManagedTransaction) -> PaginatedListingsResponse:
            cat_map = self._repo.get_category_map(tx)
            rows, total = self._repo.list_my_listings(
                tx, student_id=student_id, page=page, size=size
            )
            return PaginatedListingsResponse(
                items=[to_listing_view(r, cat_map) for r in rows],
                total=total,
                page=page,
                size=size,
            )

        with self._lock.read_lock():
            return self._repo.execute_read(_tx)

    def get_detail(self, listing_id: str) -> ListingView:
        def _tx(tx: ManagedTransaction) -> ListingView:
            cat_map = self._repo.get_category_map(tx)
            row = self._repo.get_listing_by_id(tx, listing_id)
            if row is None:
                raise NotFoundError("该发布单不存在")
            return to_listing_view(row, cat_map)

        with self._lock.read_lock():
            return self._repo.execute_read(_tx)

    def create_listing(self, owner_id: str, req: ListingCreateRequest) -> ListingView:
        now = utc_now_iso()
        listing_id = f"L-{uuid.uuid4().hex[:8].upper()}"

        def _tx(tx: ManagedTransaction) -> ListingView:
            cat_map = self._repo.get_category_map(tx)
            self._validate_categories(req.offerCategory, req.wantCategory, cat_map)
            self._repo.create_listing(
                tx,
                {
                    "id": listing_id,
                    "title": req.title,
                    "description": req.description,
                    "offerCategory": req.offerCategory,
                    "wantCategory": req.wantCategory,
                    "status": "ON_SHELF",
                    "createdAt": now,
                    "updatedAt": now,
                },
                owner_id=owner_id,
            )
            self._repo.rebuild_listing_edges(tx, listing_id, now)
            fresh = self._repo.get_listing_by_id(tx, listing_id)
            assert fresh is not None
            return to_listing_view(fresh, cat_map)

        with self._lock.write_lock():
            return self._repo.execute_write(_tx)

    def update_listing(
        self, listing_id: str, current_student_id: str, req: ListingUpdateRequest
    ) -> ListingView:
        now = utc_now_iso()

        def _tx(tx: ManagedTransaction) -> ListingView:
            cat_map = self._repo.get_category_map(tx)
            self._validate_categories(req.offerCategory, req.wantCategory, cat_map)
            existing = self._repo.get_listing_by_id(tx, listing_id)
            if existing is None:
                raise NotFoundError("该发布单不存在")
            if str(existing["ownerId"]) != current_student_id:
                raise ForbiddenError("只能修改自己发布的内容")
            self._repo.update_listing(
                tx,
                listing_id=listing_id,
                title=req.title,
                description=req.description,
                offer_category=req.offerCategory,
                want_category=req.wantCategory,
                updated_at=now,
            )
            self._repo.rebuild_listing_edges(tx, listing_id, now)
            fresh = self._repo.get_listing_by_id(tx, listing_id)
            assert fresh is not None
            return to_listing_view(fresh, cat_map)

        with self._lock.write_lock():
            return self._repo.execute_write(_tx)

    def change_status(
        self, listing_id: str, current_student_id: str, target_status: ListingStatus
    ) -> ListingView:
        now = utc_now_iso()

        def _tx(tx: ManagedTransaction) -> ListingView:
            cat_map = self._repo.get_category_map(tx)
            existing = self._repo.get_listing_by_id(tx, listing_id)
            if existing is None:
                raise NotFoundError("该发布单不存在")
            if str(existing["ownerId"]) != current_student_id:
                raise ForbiddenError("只能修改自己发布的内容")
            if existing["status"] == target_status:
                msg = "该发布已经下架" if target_status == "OFF_SHELF" else "该发布已经在架"
                raise StateConflictError(msg)
            self._repo.update_listing_status(tx, listing_id, target_status, now)
            self._repo.rebuild_listing_edges(tx, listing_id, now)
            fresh = self._repo.get_listing_by_id(tx, listing_id)
            assert fresh is not None
            return to_listing_view(fresh, cat_map)

        with self._lock.write_lock():
            return self._repo.execute_write(_tx)

    @staticmethod
    def _validate_categories(offer: str, want: str, cat_map: dict[str, str]) -> None:
        if offer not in cat_map:
            raise ValidationAppError(
                f"提供品类 {offer} 不在字典中", detail={"field": "offerCategory"}
            )
        if want not in cat_map:
            raise ValidationAppError(
                f"期望品类 {want} 不在字典中", detail={"field": "wantCategory"}
            )
        if offer == want:
            raise ValidationAppError(
                "提供与期望的品类不能相同",
                detail={"field": "wantCategory", "reason": "offer_equals_want"},
            )
