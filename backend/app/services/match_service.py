"""交换匹配服务（MatchService）：负责闭环查询、参与者互异校验、旋转规范化去重、交接清单装配与缺口提示。"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from neo4j import ManagedTransaction

from app.core.errors import NotFoundError, ValidationAppError
from app.core.lock import GraphLock
from app.models.schemas import (
    GapHintView,
    MatchCycleView,
    MatchParticipant,
    MatchResponse,
    QueryMetaView,
    TransferStep,
)
from app.repositories.graph_repo import GraphRepository, get_cycle_cypher
from app.services.listing_service import to_listing_view


@dataclass(frozen=True)
class RawCyclePath:
    """内部值对象：表示一条从图数据库取回的候选闭环路径。"""

    listings: list[dict[str, Any]]
    owners: list[dict[str, Any]]

    @property
    def node_ids(self) -> list[str]:
        return [str(item["id"]) for item in self.listings]

    @property
    def owner_ids(self) -> list[str]:
        return [str(owner["id"]) for owner in self.owners]


def distinct_participants(path: RawCyclePath) -> bool:
    """校验闭环内所有节点互异且所属学生（参与者）互不重复。"""
    node_ids = path.node_ids
    owner_ids = path.owner_ids
    return len(node_ids) == len(set(node_ids)) and len(owner_ids) == len(set(owner_ids))


def canonical_key(node_ids: list[str]) -> tuple[str, ...]:
    """以环内最小发布单编号为规范起点做旋转规范化，保留交付方向。"""
    min_id = min(node_ids)
    idx = node_ids.index(min_id)
    return tuple(node_ids[idx:] + node_ids[:idx])


def normalize_cycles(paths: list[RawCyclePath]) -> list[tuple[tuple[str, ...], RawCyclePath]]:
    """对合法闭环执行旋转等价去重并按 (长度, 规范序列) 确定性排序。"""
    seen: set[tuple[str, ...]] = set()
    unique: list[tuple[tuple[str, ...], RawCyclePath]] = []
    for path in paths:
        if not distinct_participants(path):
            continue
        key = canonical_key(path.node_ids)
        if key in seen:
            continue
        seen.add(key)
        unique.append((key, path))
    unique.sort(key=lambda item: (len(item[0]), item[0]))
    return unique


def build_cycle_view(
    key: tuple[str, ...],
    path: RawCyclePath,
    start_listing_id: str,
    cat_map: dict[str, str],
) -> MatchCycleView:
    """将单条规范化闭环装配为参与者数组与逐步交接清单（以查询起点为第 1 步，兼顾直觉与等价性）。"""
    ids = path.node_ids
    start_idx = ids.index(start_listing_id) if start_listing_id in ids else 0
    ordered_listings = path.listings[start_idx:] + path.listings[:start_idx]
    ordered_owners = path.owners[start_idx:] + path.owners[:start_idx]

    participants: list[MatchParticipant] = []
    for listing, owner in zip(ordered_listings, ordered_owners, strict=True):
        offer = str(listing["offerCategory"])
        want = str(listing["wantCategory"])
        participants.append(
            MatchParticipant(
                listingId=str(listing["id"]),
                title=str(listing["title"]),
                offerCategory=offer,
                offerCategoryName=cat_map.get(offer, offer),
                wantCategory=want,
                wantCategoryName=cat_map.get(want, want),
                ownerId=str(owner["id"]),
                ownerName=str(owner["name"]),
                ownerStudentNo=str(owner["studentNo"]),
                isStart=(str(listing["id"]) == start_listing_id),
            )
        )

    transfers: list[TransferStep] = []
    n = len(participants)
    for i in range(n):
        src = participants[i]
        dst = participants[(i + 1) % n]
        transfers.append(
            TransferStep(
                step=i + 1,
                fromStudentId=src.ownerId,
                fromName=src.ownerName,
                toStudentId=dst.ownerId,
                toName=dst.ownerName,
                itemTitle=src.title,
                offerCategory=src.offerCategory,
                offerCategoryName=src.offerCategoryName,
                fromListingId=src.listingId,
                toListingId=dst.listingId,
                summary=f"{src.ownerName} 将【{src.title}】交给 {dst.ownerName}",
            )
        )

    return MatchCycleView(
        cycleKey="->".join(key),
        size=n,
        canonicalStartId=key[0],
        participants=participants,
        transfers=transfers,
    )


class MatchService:
    """交换匹配核心服务：读锁覆盖全流程（查询 + 过滤 + 去重 + 装配）。"""

    def __init__(self, repo: GraphRepository, lock: GraphLock) -> None:
        self._repo = repo
        self._lock = lock

    def find_cycles(self, listing_id: str, size: int = 2) -> MatchResponse:
        if size not in (2, 3):
            raise ValidationAppError(
                "交换人数（size）仅支持 2 或 3",
                detail={"field": "size", "allowed": [2, 3]},
            )

        t0 = time.perf_counter()

        def _tx(tx: ManagedTransaction) -> MatchResponse:
            cat_map = self._repo.get_category_map(tx)
            start_row = self._repo.get_listing_by_id(tx, listing_id)
            if start_row is None:
                raise NotFoundError("起点发布单不存在")
            start_view = to_listing_view(start_row, cat_map)

            if start_view.status != "ON_SHELF":
                elapsed = round((time.perf_counter() - t0) * 1000, 2)
                return MatchResponse(
                    startListing=start_view,
                    requestedSize=size,
                    status="OFF_SHELF",
                    message="该发布已下架，暂不参与交换匹配",
                    cycles=[],
                    gapHints=[],
                    queryMeta=QueryMetaView(
                        cypher=get_cycle_cypher(size),
                        params={"listingId": listing_id, "size": size, "limit": 100},
                        elapsedMs=elapsed,
                        rawPaths=0,
                        uniqueCycles=0,
                    ),
                )

            raw_rows = self._repo.query_cycles(tx, listing_id, size)
            raw_paths = [
                RawCyclePath(listings=row["listings"], owners=row["owners"]) for row in raw_rows
            ]
            unique_cycles = normalize_cycles(raw_paths)
            cycle_views = [
                build_cycle_view(key, path, listing_id, cat_map) for key, path in unique_cycles
            ]

            gap_hints: list[GapHintView] = []
            if not cycle_views:
                neighbors = self._repo.query_open_neighbors(tx, listing_id)
                gap_hints = self._build_gap_hints(start_view, size, neighbors, cat_map)

            elapsed = round((time.perf_counter() - t0) * 1000, 2)
            if cycle_views:
                msg = f"共找到 {len(cycle_views)} 个可行的 {size} 人交换方案"
                status = "FOUND"
            else:
                msg = f"暂无可行的 {size} 人交换方案"
                status = "EMPTY"

            return MatchResponse(
                startListing=start_view,
                requestedSize=size,
                status=status,
                message=msg,
                cycles=cycle_views,
                gapHints=gap_hints,
                queryMeta=QueryMetaView(
                    cypher=get_cycle_cypher(size),
                    params={"listingId": listing_id, "size": size, "limit": 100},
                    elapsedMs=elapsed,
                    rawPaths=len(raw_paths),
                    uniqueCycles=len(cycle_views),
                ),
            )

        with self._lock.read_lock():
            return self._repo.execute_read(_tx)

    @staticmethod
    def _build_gap_hints(
        start: Any,
        requested_size: int,
        neighbors: dict[str, list[dict[str, Any]]],
        cat_map: dict[str, str],
    ) -> list[GapHintView]:
        """当暂无闭环时，基于当前图中的 1 跳开放链生成直观的“闭环缺口提示”。"""
        hints: list[GapHintView] = []
        seen_pairs: set[tuple[int, str, str, str | None]] = set()

        if requested_size == 3:
            # 场景 A: 存在 b --CAN_GIVE--> start（b 提供 start 想要的品类），只需第三人提供 b.want -> start.offer
            for nb in neighbors["incoming"]:
                miss_offer = str(nb["wantCategory"])
                miss_want = str(start.offerCategory)
                if miss_offer == miss_want:
                    continue
                sig = (3, miss_offer, miss_want, str(nb["listingId"]))
                if sig in seen_pairs:
                    continue
                seen_pairs.add(sig)
                miss_offer_name = cat_map.get(miss_offer, miss_offer)
                miss_want_name = cat_map.get(miss_want, miss_want)
                hints.append(
                    GapHintView(
                        targetSize=3,
                        missingOfferCategory=miss_offer,
                        missingOfferCategoryName=miss_offer_name,
                        missingWantCategory=miss_want,
                        missingWantCategoryName=miss_want_name,
                        existingPartnerName=str(nb["ownerName"]),
                        existingPartnerItem=str(nb["title"]),
                        existingPartnerListingId=str(nb["listingId"]),
                        description=(
                            f"还差 1 环即可形成三人闭环：{nb['ownerName']} 的【{nb['title']}】"
                            f"可满足你的期望，只需新上架一条「提供 {miss_offer_name} → 期望 {miss_want_name}」"
                            f"的发布单即可闭合交换链。"
                        ),
                    )
                )

            # 场景 B: 存在 start --CAN_GIVE--> b（start 可交付给 b），只需第三人提供 start.want -> b.offer
            for nb in neighbors["outgoing"]:
                miss_offer = str(start.wantCategory)
                miss_want = str(nb["offerCategory"])
                if miss_offer == miss_want:
                    continue
                sig = (3, miss_offer, miss_want, str(nb["listingId"]))
                if sig in seen_pairs:
                    continue
                seen_pairs.add(sig)
                miss_offer_name = cat_map.get(miss_offer, miss_offer)
                miss_want_name = cat_map.get(miss_want, miss_want)
                hints.append(
                    GapHintView(
                        targetSize=3,
                        missingOfferCategory=miss_offer,
                        missingOfferCategoryName=miss_offer_name,
                        missingWantCategory=miss_want,
                        missingWantCategoryName=miss_want_name,
                        existingPartnerName=str(nb["ownerName"]),
                        existingPartnerItem=str(nb["title"]),
                        existingPartnerListingId=str(nb["listingId"]),
                        description=(
                            f"还差 1 环即可形成三人闭环：你的物品可交给 {nb['ownerName']}（【{nb['title']}】），"
                            f"只需新上架一条「提供 {miss_offer_name} → 期望 {miss_want_name}」"
                            f"的发布单即可闭合交换链。"
                        ),
                    )
                )

        # 兜底给出双人直接互换的精准缺口条件
        direct_offer = str(start.wantCategory)
        direct_want = str(start.offerCategory)
        hints.append(
            GapHintView(
                targetSize=2,
                missingOfferCategory=direct_offer,
                missingOfferCategoryName=cat_map.get(direct_offer, direct_offer),
                missingWantCategory=direct_want,
                missingWantCategoryName=cat_map.get(direct_want, direct_want),
                description=(
                    f"若出现任意在架发布单「提供 {cat_map.get(direct_offer, direct_offer)}"
                    f" → 期望 {cat_map.get(direct_want, direct_want)}」，即可直接形成双人互换。"
                ),
            )
        )
        return hints[:4]
