"""性能与并发基准测试脚本：覆盖测试文档 PT-01 至 PT-06，输出真实 P50/P95/P99 与错误率证据。"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import random
import subprocess
import sys
import time
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.core.config import get_settings  # noqa: E402
from app.core.lock import GraphLock  # noqa: E402
from app.core.security import PasswordHasher  # noqa: E402
from app.repositories.graph_repo import GraphRepository  # noqa: E402
from app.services.import_service import ImportService  # noqa: E402

BASE_URL = "http://127.0.0.1:8011"


def percentile(values: list[float], p: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, int(round((p / 100.0) * (len(ordered) - 1)))))
    return round(ordered[idx], 2)


def summarize(latencies_ms: list[float], errors: int, total_sec: float) -> dict[str, Any]:
    total = len(latencies_ms) + errors
    return {
        "totalRequests": total,
        "success": len(latencies_ms),
        "errors": errors,
        "errorRate": round(errors / max(1, total), 4),
        "p50Ms": percentile(latencies_ms, 50),
        "p95Ms": percentile(latencies_ms, 95),
        "p99Ms": percentile(latencies_ms, 99),
        "avgMs": round(sum(latencies_ms) / max(1, len(latencies_ms)), 2),
        "qps": round(total / max(0.001, total_sec), 1),
    }


def seed_scale_dataset(student_count: int = 120, listing_count: int = 500) -> dict[str, int]:
    """构造校园中等规模图数据集（保留核心演示闭环之上批量扩展）。"""
    settings = get_settings()
    repo = GraphRepository(settings)
    lock = GraphLock()
    try:
        importer = ImportService(repo, lock)
        importer.import_demo(reset=True)
        cats = ["ELEC", "BOOK", "STUDY", "LIFE", "SPORT", "DIGI", "CLOTH", "TOOL", "DORM", "OTHER"]
        rng = random.Random(20261128)
        pwd_hash = PasswordHasher.hash_password("password123")
        now = "2026-11-26T10:00:00Z"

        students = [
            {
                "id": f"perf-s-{i:04d}",
                "studentNo": f"20269{i:04d}",
                "name": f"压测同学{i:03d}",
                "passwordHash": pwd_hash,
                "createdAt": now,
            }
            for i in range(student_count)
        ]
        listings = []
        for j in range(listing_count):
            offer = cats[j % len(cats)]
            want = cats[(j + 1 + rng.randint(0, len(cats) - 2)) % len(cats)]
            if offer == want:
                want = cats[(cats.index(offer) + 1) % len(cats)]
            status = "ON_SHELF" if rng.random() < 0.72 else "OFF_SHELF"
            listings.append(
                {
                    "id": f"PERF-{j:04d}",
                    "ownerId": students[j % student_count]["id"],
                    "title": f"校园压测闲置 #{j:04d} ({offer}->{want})",
                    "description": "用于课程性能测试的自动生成校园闲置发布单",
                    "offerCategory": offer,
                    "wantCategory": want,
                    "status": status,
                    "createdAt": now,
                    "updatedAt": now,
                }
            )

        def _bulk_write(tx: Any) -> None:
            tx.run(
                """
                UNWIND $rows AS row
                CREATE (s:Student {
                  id: row.id, studentNo: row.studentNo, name: row.name,
                  passwordHash: row.passwordHash, createdAt: row.createdAt
                })
                """,
                rows=students,
            ).consume()
            tx.run(
                """
                UNWIND $rows AS row
                MATCH (s:Student {id: row.ownerId})
                CREATE (s)-[:POSTS {createdAt: row.createdAt}]->(l:Listing {
                  id: row.id, title: row.title, description: row.description,
                  offerCategory: row.offerCategory, wantCategory: row.wantCategory,
                  status: row.status, createdAt: row.createdAt, updatedAt: row.updatedAt
                })
                """,
                rows=listings,
            ).consume()
            repo.rebuild_all_edges(tx, now)

        repo.execute_write(_bulk_write)
        rep = importer.check_integrity()
        assert rep.ok, rep.model_dump()
        return rep.counts
    finally:
        repo.close()


def login_cookies(count: int = 7) -> list[dict[str, str]]:
    """预先为演示账号登录并采集会话 Cookie，避免压测中重复计算 PBKDF2。"""
    cookies: list[dict[str, str]] = []
    for i in range(count):
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
            sno = f"2026010{i + 1}"
            r = hc.post("/api/auth/login", json={"studentNo": sno, "password": "password123"})
            assert r.status_code == 200, r.text
            cookies.append({"cm_session": hc.cookies["cm_session"]})
    return cookies


def main() -> None:
    evidence_dir = ROOT / "docs" / "test_evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    # PT-06: 测量冷启动首屏可用时间
    t_boot = time.perf_counter()
    env = {**os.environ, "FRONTEND_DIST_DIR": str(ROOT / "frontend" / "dist")}
    proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "uvicorn",
            "app.main:app",
            "--host",
            "127.0.0.1",
            "--port",
            "8011",
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT / "backend"),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        cold_start_ms = None
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=2.0) as probe:
            for _ in range(80):
                try:
                    r1 = probe.get("/api/health")
                    r2 = probe.get("/api/listings")
                    if r1.status_code == 200 and r2.status_code == 200:
                        cold_start_ms = round((time.perf_counter() - t_boot) * 1000, 2)
                        break
                except Exception:
                    time.sleep(0.1)
        assert cold_start_ms is not None, "Server failed to start"

        # 扩展至中等规模（127 学生、509 发布单）测 PT-01（列表）与 PT-02（双人匹配）
        scale_counts = seed_scale_dataset(student_count=120, listing_count=500)

        def run_pt01() -> dict[str, Any]:
            lat: list[float] = []
            errs = 0
            t0 = time.perf_counter()

            def task(i: int) -> None:
                nonlocal errs
                t = time.perf_counter()
                with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
                    r = hc.get("/api/listings", params={"page": (i % 5) + 1, "size": 12, "sort": "new"})
                if r.status_code == 200:
                    lat.append((time.perf_counter() - t) * 1000)
                else:
                    errs += 1

            with ThreadPoolExecutor(max_workers=20) as pool:
                list(pool.map(task, range(200)))
            return summarize(lat, errs, time.perf_counter() - t0)

        def run_pt02() -> dict[str, Any]:
            lat: list[float] = []
            errs = 0
            t0 = time.perf_counter()

            def task(_: int) -> None:
                nonlocal errs
                t = time.perf_counter()
                with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
                    r = hc.get("/api/matches", params={"listingId": "L004", "size": 2})
                if r.status_code == 200:
                    lat.append((time.perf_counter() - t) * 1000)
                else:
                    errs += 1

            with ThreadPoolExecutor(max_workers=20) as pool:
                list(pool.map(task, range(200)))
            return summarize(lat, errs, time.perf_counter() - t0)

        pt01 = run_pt01()
        pt02 = run_pt02()

        # 切换至 47 学生 / 84 发布单（约 60 在架）执行 PT-03（三人闭环）、PT-04（并发发布）、PT-05（读写混合）
        med_counts = seed_scale_dataset(student_count=40, listing_count=75)
        user_cookies = login_cookies(7)

        def run_pt03() -> dict[str, Any]:
            lat: list[float] = []
            errs = 0
            t0 = time.perf_counter()

            def task(_: int) -> None:
                nonlocal errs
                t = time.perf_counter()
                with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=15.0) as hc:
                    r = hc.get("/api/matches", params={"listingId": "L001", "size": 3})
                if r.status_code == 200:
                    lat.append((time.perf_counter() - t) * 1000)
                else:
                    errs += 1

            with ThreadPoolExecutor(max_workers=20) as pool:
                list(pool.map(task, range(120)))
            return summarize(lat, errs, time.perf_counter() - t0)

        def run_pt04() -> dict[str, Any]:
            lat: list[float] = []
            errs = 0
            t0 = time.perf_counter()

            def task(i: int) -> None:
                nonlocal errs
                t = time.perf_counter()
                with httpx.Client(
                    base_url=BASE_URL,
                    trust_env=False,
                    cookies=user_cookies[i % len(user_cookies)],
                    timeout=15.0,
                ) as hc:
                    r = hc.post(
                        "/api/listings",
                        json={
                            "title": f"性能压测发布 #{i:02d}",
                            "description": "并发写入延迟采集",
                            "offerCategory": "STUDY",
                            "wantCategory": "ELEC",
                        },
                    )
                if r.status_code == 201:
                    lat.append((time.perf_counter() - t) * 1000)
                else:
                    errs += 1

            with ThreadPoolExecutor(max_workers=10) as pool:
                list(pool.map(task, range(40)))
            return summarize(lat, errs, time.perf_counter() - t0)

        def run_pt05() -> dict[str, Any]:
            lat: list[float] = []
            errs = 0
            t0 = time.perf_counter()

            def task(i: int) -> None:
                nonlocal errs
                if i % 5 == 0:
                    t = time.perf_counter()
                    with httpx.Client(
                        base_url=BASE_URL,
                        trust_env=False,
                        cookies=user_cookies[i % len(user_cookies)],
                        timeout=15.0,
                    ) as hc:
                        r = hc.post(
                            "/api/listings",
                            json={
                                "title": f"混合读写压测 #{i:02d}",
                                "description": "读写锁并发测试",
                                "offerCategory": "BOOK",
                                "wantCategory": "LIFE",
                            },
                        )
                    if r.status_code == 201:
                        lat.append((time.perf_counter() - t) * 1000)
                    else:
                        errs += 1
                else:
                    t = time.perf_counter()
                    with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=15.0) as hc:
                        r = hc.get("/api/matches", params={"listingId": "L004", "size": 2})
                    if r.status_code == 200:
                        lat.append((time.perf_counter() - t) * 1000)
                    else:
                        errs += 1

            with ThreadPoolExecutor(max_workers=25) as pool:
                list(pool.map(task, range(125)))
            return summarize(lat, errs, time.perf_counter() - t0)

        pt03 = run_pt03()
        pt04 = run_pt04()
        pt05 = run_pt05()

        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=15.0) as hc:
            post_integrity = hc.get("/api/admin/integrity").json()
            hc.post("/api/demo/reset", json={"force": True})

        report = {
            "scaleDatasetCounts": scale_counts,
            "mediumDatasetCounts": med_counts,
            "PT-01_market_list_20c": pt01,
            "PT-02_match_2cycle_20c": pt02,
            "PT-03_match_3cycle_20c": pt03,
            "PT-04_concurrent_publish_10c": pt04,
            "PT-05_mixed_read20_write5": pt05,
            "PT-06_cold_start_ms": cold_start_ms,
            "postLoadIntegrityOk": post_integrity["ok"],
        }
        out_path = evidence_dir / "perf_benchmark.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
