"""单元测试集（28+ 条用例）：覆盖口令哈希、学号规范化、GraphLock 读写锁、闭环去重、交接清单、缺口提示与模型校验。"""

from __future__ import annotations

import threading
import time

import pytest
from pydantic import ValidationError

from app.core.lock import GraphLock
from app.core.security import PasswordHasher, generate_session_token, normalize_student_no
from app.models.schemas import (
    ListingCreateRequest,
    ListingStatusRequest,
    ListingUpdateRequest,
    ListingView,
    RegisterRequest,
)
from app.services.match_service import (
    MatchService,
    RawCyclePath,
    build_cycle_view,
    canonical_key,
    distinct_participants,
    normalize_cycles,
)

CAT_MAP = {
    "STUDY": "学习用品",
    "ELEC": "电子设备",
    "BOOK": "图书教材",
    "DIGI": "数码配件",
    "LIFE": "生活用品",
    "SPORT": "文体用品",
    "CLOTH": "服饰箱包",
    "TOOL": "工具五金",
}


def _make_listing(lid: str, title: str, offer: str, want: str) -> dict[str, object]:
    return {
        "id": lid,
        "title": title,
        "description": "",
        "offerCategory": offer,
        "wantCategory": want,
        "status": "ON_SHELF",
        "createdAt": "2026-11-21T10:00:00Z",
        "updatedAt": "2026-11-21T10:00:00Z",
    }


def _make_owner(sid: str, name: str, sno: str) -> dict[str, object]:
    return {"id": sid, "name": name, "studentNo": sno}


# ---------------- 1. 安全与规范化测试 (7 条) ----------------


def test_password_hash_and_verify_ok() -> None:
    hashed = PasswordHasher.hash_password("campus12345")
    assert hashed != "campus12345"
    assert PasswordHasher.verify_password("campus12345", hashed) is True


def test_password_verify_wrong_password() -> None:
    hashed = PasswordHasher.hash_password("campus12345")
    assert PasswordHasher.verify_password("wrongpass99", hashed) is False


def test_password_salt_uniqueness() -> None:
    h1 = PasswordHasher.hash_password("samePassword8")
    h2 = PasswordHasher.hash_password("samePassword8")
    assert h1 != h2


def test_password_verify_malformed_hash_returns_false() -> None:
    assert PasswordHasher.verify_password("anything", "not-a-valid-hash") is False
    assert PasswordHasher.verify_password("anything", "md5$10$aa$bb") is False


def test_normalize_student_no_trims_and_lowercases() -> None:
    assert normalize_student_no("  2026AB01  ") == "2026ab01"


def test_normalize_student_no_idempotent() -> None:
    assert normalize_student_no("20260101") == "20260101"


def test_generate_session_token_entropy() -> None:
    t1 = generate_session_token()
    t2 = generate_session_token()
    assert len(t1) >= 32
    assert t1 != t2


# ---------------- 2. GraphLock 读写锁测试 (5 条) ----------------


def test_graph_lock_allows_concurrent_readers() -> None:
    lock = GraphLock()
    entered = threading.Barrier(2, timeout=2.0)

    def reader() -> None:
        with lock.read_lock():
            entered.wait()

    t1 = threading.Thread(target=reader)
    t2 = threading.Thread(target=reader)
    t1.start()
    t2.start()
    t1.join(timeout=3.0)
    t2.join(timeout=3.0)
    assert not t1.is_alive() and not t2.is_alive()


def test_graph_lock_writer_is_exclusive() -> None:
    lock = GraphLock()
    events: list[str] = []

    def writer() -> None:
        with lock.write_lock():
            events.append("w_start")
            time.sleep(0.08)
            events.append("w_end")

    def reader() -> None:
        time.sleep(0.02)
        with lock.read_lock():
            events.append("r_entered")

    tw = threading.Thread(target=writer)
    tr = threading.Thread(target=reader)
    tw.start()
    tr.start()
    tw.join(timeout=2.0)
    tr.join(timeout=2.0)
    assert events == ["w_start", "w_end", "r_entered"]


def test_graph_lock_writer_priority() -> None:
    lock = GraphLock()
    order: list[str] = []
    r1_inside = threading.Event()
    writer_waiting = threading.Event()

    def first_reader() -> None:
        with lock.read_lock():
            r1_inside.set()
            writer_waiting.wait(timeout=2.0)
            time.sleep(0.08)
            order.append("r1_done")

    def writer() -> None:
        r1_inside.wait(timeout=2.0)
        writer_waiting.set()
        with lock.write_lock():
            order.append("writer")

    def second_reader() -> None:
        writer_waiting.wait(timeout=2.0)
        time.sleep(0.03)
        with lock.read_lock():
            order.append("r2")

    threads = [
        threading.Thread(target=first_reader),
        threading.Thread(target=writer),
        threading.Thread(target=second_reader),
    ]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=3.0)
    assert order == ["r1_done", "writer", "r2"]


def test_graph_lock_read_releases_on_exception() -> None:
    lock = GraphLock()
    with pytest.raises(RuntimeError):
        with lock.read_lock():
            raise RuntimeError("boom")
    with lock.write_lock():
        assert True


def test_graph_lock_write_releases_on_exception() -> None:
    lock = GraphLock()
    with pytest.raises(RuntimeError):
        with lock.write_lock():
            raise RuntimeError("boom")
    with lock.read_lock():
        assert True


# ---------------- 3. 交换匹配算法单元测试 (10 条) ----------------


def test_distinct_participants_valid_3cycle() -> None:
    path = RawCyclePath(
        listings=[
            _make_listing("L001", "计算器", "STUDY", "ELEC"),
            _make_listing("L003", "教材", "BOOK", "STUDY"),
            _make_listing("L002", "路由器", "ELEC", "BOOK"),
        ],
        owners=[
            _make_owner("s1", "甲", "01"),
            _make_owner("s3", "丙", "03"),
            _make_owner("s2", "乙", "02"),
        ],
    )
    assert distinct_participants(path) is True


def test_distinct_participants_rejects_same_student() -> None:
    path = RawCyclePath(
        listings=[
            _make_listing("L001", "计算器", "STUDY", "ELEC"),
            _make_listing("L010", "耳机", "ELEC", "STUDY"),
        ],
        owners=[
            _make_owner("s1", "甲", "01"),
            _make_owner("s1", "甲", "01"),
        ],
    )
    assert distinct_participants(path) is False


def test_distinct_participants_rejects_duplicate_node() -> None:
    path = RawCyclePath(
        listings=[
            _make_listing("L001", "计算器", "STUDY", "ELEC"),
            _make_listing("L001", "计算器", "STUDY", "ELEC"),
        ],
        owners=[
            _make_owner("s1", "甲", "01"),
            _make_owner("s2", "乙", "02"),
        ],
    )
    assert distinct_participants(path) is False


def test_canonical_key_rotation_invariant() -> None:
    assert canonical_key(["L001", "L003", "L002"]) == ("L001", "L003", "L002")
    assert canonical_key(["L003", "L002", "L001"]) == ("L001", "L003", "L002")
    assert canonical_key(["L002", "L001", "L003"]) == ("L001", "L003", "L002")


def test_canonical_key_preserves_direction() -> None:
    forward = canonical_key(["L001", "L002", "L003"])
    reverse = canonical_key(["L001", "L003", "L002"])
    assert forward != reverse


def test_normalize_cycles_deduplicates_rotations() -> None:
    l1 = _make_listing("L001", "计算器", "STUDY", "ELEC")
    l2 = _make_listing("L002", "路由器", "ELEC", "BOOK")
    l3 = _make_listing("L003", "教材", "BOOK", "STUDY")
    o1, o2, o3 = _make_owner("s1", "甲", "01"), _make_owner("s2", "乙", "02"), _make_owner("s3", "丙", "03")

    p1 = RawCyclePath([l1, l3, l2], [o1, o3, o2])
    p2 = RawCyclePath([l3, l2, l1], [o3, o2, o1])
    p3 = RawCyclePath([l2, l1, l3], [o2, o1, o3])
    unique = normalize_cycles([p1, p2, p3])
    assert len(unique) == 1
    assert unique[0][0] == ("L001", "L003", "L002")


def test_normalize_cycles_keeps_reverse_direction() -> None:
    l1 = _make_listing("L001", "A", "STUDY", "ELEC")
    l2 = _make_listing("L002", "B", "ELEC", "BOOK")
    l3 = _make_listing("L003", "C", "BOOK", "STUDY")
    o1, o2, o3 = _make_owner("s1", "甲", "01"), _make_owner("s2", "乙", "02"), _make_owner("s3", "丙", "03")

    p_cw = RawCyclePath([l1, l2, l3], [o1, o2, o3])
    p_ccw = RawCyclePath([l1, l3, l2], [o1, o3, o2])
    unique = normalize_cycles([p_ccw, p_cw])
    assert len(unique) == 2
    assert [k for k, _ in unique] == [("L001", "L002", "L003"), ("L001", "L003", "L002")]


def test_build_cycle_view_rotates_display_to_start_listing() -> None:
    l1 = _make_listing("L001", "计算器", "STUDY", "ELEC")
    l2 = _make_listing("L002", "路由器", "ELEC", "BOOK")
    l3 = _make_listing("L003", "教材", "BOOK", "STUDY")
    o1, o2, o3 = _make_owner("s1", "甲", "01"), _make_owner("s2", "乙", "02"), _make_owner("s3", "丙", "03")
    path = RawCyclePath([l1, l3, l2], [o1, o3, o2])
    key = canonical_key(path.node_ids)

    view = build_cycle_view(key, path, "L002", CAT_MAP)
    assert view.canonicalStartId == "L001"
    assert view.cycleKey == "L001->L003->L002"
    assert view.participants[0].listingId == "L002"
    assert view.participants[0].isStart is True
    assert [(t.fromName, t.toName, t.itemTitle) for t in view.transfers] == [
        ("乙", "甲", "路由器"),
        ("甲", "丙", "计算器"),
        ("丙", "乙", "教材"),
    ]


def test_gap_hints_for_incoming_neighbor_3cycle() -> None:
    start = ListingView(
        id="L001",
        title="计算器",
        description="",
        offerCategory="STUDY",
        offerCategoryName="学习用品",
        wantCategory="ELEC",
        wantCategoryName="电子设备",
        status="ON_SHELF",
        ownerId="s1",
        ownerName="甲",
        ownerStudentNo="01",
        createdAt="2026-11-21T10:00:00Z",
        updatedAt="2026-11-21T10:00:00Z",
    )
    neighbors = {
        "incoming": [
            {
                "listingId": "L002",
                "title": "路由器",
                "offerCategory": "ELEC",
                "wantCategory": "BOOK",
                "ownerId": "s2",
                "ownerName": "乙",
            }
        ],
        "outgoing": [],
    }
    hints = MatchService._build_gap_hints(start, 3, neighbors, CAT_MAP)
    assert any(
        h.targetSize == 3 and h.missingOfferCategory == "BOOK" and h.missingWantCategory == "STUDY"
        for h in hints
    )


def test_gap_hints_includes_direct_2cycle_fallback() -> None:
    start = ListingView(
        id="L008",
        title="折叠书桌",
        description="",
        offerCategory="SPORT",
        offerCategoryName="文体用品",
        wantCategory="CLOTH",
        wantCategoryName="服饰箱包",
        status="ON_SHELF",
        ownerId="s6",
        ownerName="己",
        ownerStudentNo="06",
        createdAt="2026-11-21T10:00:00Z",
        updatedAt="2026-11-21T10:00:00Z",
    )
    hints = MatchService._build_gap_hints(start, 2, {"incoming": [], "outgoing": []}, CAT_MAP)
    assert len(hints) == 1
    assert hints[0].missingOfferCategory == "CLOTH"
    assert hints[0].missingWantCategory == "SPORT"


# ---------------- 4. 请求契约与校验单元测试 (6 条) ----------------


def test_register_request_rejects_short_password() -> None:
    with pytest.raises(ValidationError):
        RegisterRequest(studentNo="20269999", name="测试", password="123456")


def test_register_request_strips_whitespace() -> None:
    req = RegisterRequest(studentNo=" 20269999 ", name=" 测试同学 ", password="password123")
    assert req.studentNo == "20269999"
    assert req.name == "测试同学"


def test_listing_create_rejects_same_categories() -> None:
    with pytest.raises(ValidationError):
        ListingCreateRequest(
            title="无线鼠标",
            description="成色九成新",
            offerCategory="ELEC",
            wantCategory="ELEC",
        )


def test_listing_create_rejects_short_title() -> None:
    with pytest.raises(ValidationError):
        ListingCreateRequest(
            title="书",
            description="",
            offerCategory="BOOK",
            wantCategory="STUDY",
        )


def test_listing_update_rejects_same_categories() -> None:
    with pytest.raises(ValidationError):
        ListingUpdateRequest(
            title="新标题",
            description="",
            offerCategory="BOOK",
            wantCategory="BOOK",
        )


def test_listing_status_rejects_unknown_value() -> None:
    with pytest.raises(ValidationError):
        ListingStatusRequest(status="DELETED")  # type: ignore[arg-type]
