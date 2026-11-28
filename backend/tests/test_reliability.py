"""可靠性与并发测试集（连接真实 Neo4j）：覆盖 RT-01、RT-02、RT-03、RT-06、RT-07、RT-08。"""

from __future__ import annotations

import threading
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.services.import_service import ImportService


def test_rt_01_write_transaction_rollback_leaves_no_orphan() -> None:
    """RT-01: 在关系重建阶段人为注入异常，验证节点与边整体回滚且返回 500 不泄露堆栈。"""
    app = create_app(get_settings())
    with TestClient(app, raise_server_exceptions=False) as tc:
        ImportService(app.state.repo, app.state.lock).import_demo(reset=True)
        tc.post("/api/auth/login", json={"studentNo": "20260101", "password": "password123"})
        before = tc.get("/api/admin/integrity").json()["counts"]

        def _boom(_listing_id: str) -> None:
            raise RuntimeError("injected edge rebuild failure for RT-01")

        app.state.repo.before_rebuild_hook = _boom
        try:
            res = tc.post(
                "/api/listings",
                json={
                    "title": "应当被回滚的幽灵发布单",
                    "description": "若写入成功则事务未回滚",
                    "offerCategory": "BOOK",
                    "wantCategory": "ELEC",
                },
            )
        finally:
            app.state.repo.before_rebuild_hook = None

        assert res.status_code == 500
        body = res.json()
        assert body["code"] == "INTERNAL_ERROR"
        assert "MATCH" not in str(body)
        assert "Traceback" not in str(body)

        after_integrity = tc.get("/api/admin/integrity").json()
        assert after_integrity["ok"] is True
        assert after_integrity["counts"]["listings"] == before["listings"]
        assert after_integrity["counts"]["canGiveEdges"] == before["canGiveEdges"]


def test_rt_02_concurrent_20_creates_preserve_graph_integrity() -> None:
    """RT-02: 20 个并发线程同时创建发布单，验证全部成功且无重复边、无遗漏边。"""
    app = create_app(get_settings())
    with TestClient(app) as base:
        ImportService(app.state.repo, app.state.lock).import_demo(reset=True)
        categories = [
            ("STUDY", "ELEC"),
            ("ELEC", "BOOK"),
            ("BOOK", "STUDY"),
            ("DIGI", "LIFE"),
            ("LIFE", "DIGI"),
        ]

        def worker(idx: int) -> int:
            offer, want = categories[idx % len(categories)]
            # 使用独立客户端实例（不重复进入 lifespan，避免提前关闭全局驱动）
            tc = TestClient(app)
            sno = f"2026010{(idx % 7) + 1}"
            login_r = tc.post("/api/auth/login", json={"studentNo": sno, "password": "password123"})
            assert login_r.status_code == 200
            r = tc.post(
                "/api/listings",
                json={
                    "title": f"并发测试闲置物品 #{idx:02d}",
                    "description": "并发写事务压力测试",
                    "offerCategory": offer,
                    "wantCategory": want,
                },
            )
            return r.status_code

        with ThreadPoolExecutor(max_workers=20) as pool:
            statuses = list(pool.map(worker, range(20)))

        assert all(code == 201 for code in statuses), statuses
        integrity = base.get("/api/admin/integrity").json()
        assert integrity["ok"] is True, integrity
        assert integrity["counts"]["listings"] == 9 + 20


def test_rt_03_read_write_concurrency_no_partial_state() -> None:
    """RT-03: 写线程反复上下架 L003，同时多个读线程持续查甲的三人方案，绝不读到半成品状态。"""
    app = create_app(get_settings())
    with TestClient(app) as base:
        ImportService(app.state.repo, app.state.lock).import_demo(reset=True)
        stop_event = threading.Event()
        errors: list[str] = []
        observed_states: set[str] = set()

        def toggler() -> None:
            tc = TestClient(app)
            tc.post("/api/auth/login", json={"studentNo": "20260103", "password": "password123"})
            for i in range(10):
                target = "OFF_SHELF" if i % 2 == 0 else "ON_SHELF"
                r = tc.post("/api/listings/L003/status", json={"status": target})
                if r.status_code != 200:
                    errors.append(f"toggle failed: {r.status_code} {r.text}")
            stop_event.set()

        def reader() -> None:
            tc = TestClient(app)
            while not stop_event.is_set():
                r = tc.get("/api/matches", params={"listingId": "L001", "size": 3})
                if r.status_code != 200:
                    errors.append(f"match failed: {r.status_code}")
                    return
                body = r.json()
                observed_states.add(body["status"])
                if body["status"] == "FOUND":
                    if len(body["cycles"]) != 1 or len(body["cycles"][0]["transfers"]) != 3:
                        errors.append(f"inconsistent cycle: {body}")
                elif body["status"] != "EMPTY":
                    errors.append(f"unexpected status: {body['status']}")

        wt = threading.Thread(target=toggler)
        rts = [threading.Thread(target=reader) for _ in range(6)]
        wt.start()
        for rt in rts:
            rt.start()
        wt.join(timeout=20.0)
        for rt in rts:
            rt.join(timeout=20.0)

        assert not errors, errors
        assert observed_states.issubset({"FOUND", "EMPTY"})
        assert base.get("/api/admin/integrity").json()["ok"] is True


def test_rt_06_07_08_triple_import_integrity_and_expired_session(client: TestClient) -> None:
    """RT-06/07/08: 连续 3 次幂等导入计数不变、图完整性全通过、清除会话 Cookie 后写操作返回 401。"""
    importer = ImportService(client.app.state.repo, client.app.state.lock)  # type: ignore[union-attr]
    for _ in range(3):
        rep = importer.import_demo(reset=False)
        assert rep["businessAdded"] == 0
        assert rep["businessSkipped"] == 16

    integrity = client.get("/api/admin/integrity").json()
    assert integrity["ok"] is True

    client.post("/api/auth/login", json={"studentNo": "20260101", "password": "password123"})
    client.cookies.clear()
    res = client.post(
        "/api/listings",
        json={
            "title": "无会话拒绝测试",
            "description": "",
            "offerCategory": "BOOK",
            "wantCategory": "ELEC",
        },
    )
    assert res.status_code == 401
    assert client.get("/api/admin/integrity").json()["counts"]["listings"] == 9
