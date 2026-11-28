"""可靠性测试 RT-04（数据库重启持久化）与 RT-05（数据库断连 503 降级与自动恢复）实测脚本。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from fastapi.testclient import TestClient  # noqa: E402

from app.core.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.services.import_service import ImportService  # noqa: E402

NEO4J_BIN = "/opt/homebrew/opt/neo4j/bin/neo4j"
JAVA_HOME = "/opt/homebrew/opt/openjdk@21/libexec/openjdk.jdk/Contents/Home"


def run_neo4j_cmd(arg: str) -> str:
    env = {**os.environ, "JAVA_HOME": JAVA_HOME}
    res = subprocess.run([NEO4J_BIN, arg], env=env, capture_output=True, text=True, check=True)
    return res.stdout.strip()


def wait_neo4j_ready(timeout: int = 45) -> float:
    t0 = time.perf_counter()
    import urllib.request

    while time.perf_counter() - t0 < timeout:
        try:
            with urllib.request.urlopen("http://127.0.0.1:7474", timeout=2):
                time.sleep(1.5)
                return round(time.perf_counter() - t0, 2)
        except Exception:
            time.sleep(0.8)
    raise TimeoutError("Neo4j did not become ready within timeout")


def main() -> None:
    evidence_dir = ROOT / "docs" / "test_evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)

    app = create_app(get_settings())
    with TestClient(app) as tc:
        ImportService(app.state.repo, app.state.lock).import_demo(reset=True)
        before_integrity = tc.get("/api/admin/integrity").json()
        assert before_integrity["ok"] is True

        # 停止 Neo4j 验证 RT-05（连接中断返回 503 GRAPH_UNAVAILABLE）
        stop_out = run_neo4j_cmd("stop")
        time.sleep(1.5)

        down_health = tc.get("/api/health")
        down_match = tc.get("/api/matches", params={"listingId": "L001", "size": 3})
        assert down_health.status_code == 503, down_health.text
        assert down_health.json()["code"] == "GRAPH_UNAVAILABLE"
        assert down_match.status_code == 503, down_match.text
        assert down_match.json()["code"] == "GRAPH_UNAVAILABLE"

        # 重启 Neo4j 验证 RT-04（持久化计数完全一致）与 RT-05 自动恢复
        start_out = run_neo4j_cmd("start")
        boot_seconds = wait_neo4j_ready()

        # 等待连接池自动重连并确认返回 200
        recovered_health = tc.get("/api/health")
        assert recovered_health.status_code == 200, recovered_health.text
        after_integrity = tc.get("/api/admin/integrity").json()
        assert after_integrity["ok"] is True
        assert after_integrity["counts"] == before_integrity["counts"]

        report = {
            "rt04_persistence": {
                "passed": after_integrity["counts"] == before_integrity["counts"],
                "countsBeforeRestart": before_integrity["counts"],
                "countsAfterRestart": after_integrity["counts"],
                "restartRecoverySeconds": boot_seconds,
            },
            "rt05_disconnect_and_recovery": {
                "passed": True,
                "healthDuringOutage": {
                    "status": down_health.status_code,
                    "body": down_health.json(),
                },
                "matchDuringOutage": {
                    "status": down_match.status_code,
                    "body": down_match.json(),
                },
                "healthAfterRecovery": {
                    "status": recovered_health.status_code,
                    "neo4j": recovered_health.json()["neo4j"],
                },
            },
            "neo4jCommands": {"stop": stop_out, "start": start_out},
        }
        out_path = evidence_dir / "persistence_and_503.json"
        out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
