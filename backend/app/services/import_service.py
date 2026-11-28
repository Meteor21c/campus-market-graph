"""演示数据导入、场景切换、图数据体检与全局图谱服务（ImportService）。"""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from neo4j import ManagedTransaction

from app.core.errors import ValidationAppError
from app.core.lock import GraphLock
from app.core.security import PasswordHasher, normalize_student_no
from app.models.schemas import IntegrityReport, IntegrityRuleResult
from app.repositories.graph_repo import GraphRepository


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


DEFAULT_SCHEMA_PATH = Path(__file__).resolve().parents[3] / "database" / "schema.cypher"
DEFAULT_SEED_PATH = Path(__file__).resolve().parents[2] / "data" / "demo_seed.json"
PANORAMA_SEED_PATH = DEFAULT_SEED_PATH.with_name("demo_panorama.json")


class ImportService:
    """提供幂等导入、显式重置、演示剧本切换、图完整性检查与全图可视化数据装配。"""

    def __init__(
        self,
        repo: GraphRepository,
        lock: GraphLock,
        schema_path: Path = DEFAULT_SCHEMA_PATH,
        seed_path: Path = DEFAULT_SEED_PATH,
    ) -> None:
        self._repo = repo
        self._lock = lock
        self._schema_path = schema_path
        self._seed_path = seed_path

    def import_demo(self, *, reset: bool = False, seed_path: Path | None = None) -> dict[str, Any]:
        """按业务主键幂等导入演示数据；仅在 reset=True 时清空重置。"""
        target_seed = seed_path or self._seed_path
        payload = json.loads(target_seed.read_text(encoding="utf-8"))
        now = utc_now_iso()

        # 先确保约束与索引就绪（符合概要设计 7.1 初始化顺序）
        self._repo.apply_schema(self._schema_path)

        # 预先对明文示例口令做加盐哈希（仅对新建节点生效，已有记录不会被覆盖）
        prepared_students = [
            {
                "id": stu["id"],
                "studentNo": normalize_student_no(stu["studentNo"]),
                "name": stu["name"],
                "passwordHash": PasswordHasher.hash_password(stu["password"]),
                "createdAt": stu.get("createdAt", now),
            }
            for stu in payload["students"]
        ]

        def _tx(tx: ManagedTransaction) -> dict[str, Any]:
            if reset:
                self._repo.clear_all_data(tx)

            cat_added = 0
            cat_skipped = 0
            for cat in payload["categories"]:
                if self._repo.merge_category(tx, cat):
                    cat_added += 1
                else:
                    cat_skipped += 1

            stu_added = 0
            stu_skipped = 0
            for stu in prepared_students:
                if self._repo.merge_student_idempotent(tx, stu):
                    stu_added += 1
                else:
                    stu_skipped += 1

            lst_added = 0
            lst_skipped = 0
            for item in payload["listings"]:
                if self._repo.merge_listing_idempotent(tx, item):
                    lst_added += 1
                else:
                    lst_skipped += 1

            edge_report = self._repo.rebuild_all_edges(tx, now)
            return {
                "reset": reset,
                "categoriesAdded": cat_added,
                "categoriesSkipped": cat_skipped,
                "studentsAdded": stu_added,
                "studentsSkipped": stu_skipped,
                "listingsAdded": lst_added,
                "listingsSkipped": lst_skipped,
                "businessAdded": stu_added + lst_added,
                "businessSkipped": stu_skipped + lst_skipped,
                "canGiveEdges": edge_report["created"],
            }

        with self._lock.write_lock():
            return self._repo.execute_write(_tx)

    def apply_scenario(self, scenario: str) -> dict[str, Any]:
        """一键切换到课堂演示所需的标准剧本状态。"""
        if scenario == "panorama":
            return {
                **self.import_demo(seed_path=PANORAMA_SEED_PATH),
                "scenario": scenario,
            }
        if scenario not in {"default", "before_bing", "two_cycle_bonus"}:
            raise ValidationAppError("不支持的场景标识", detail={"scenario": scenario})

        report = self.import_demo(reset=True)
        now = utc_now_iso()

        if scenario == "before_bing":
            # 演示场景 1：甲(L001) + 乙(L002) 在架，丙(L003) 尚未上架 -> 查询甲返回无方案并显示“还差一环”缺口提示
            def _tx(tx: ManagedTransaction) -> None:
                self._repo.update_listing_status(tx, "L003", "OFF_SHELF", now)
                self._repo.rebuild_listing_edges(tx, "L003", now)

            with self._lock.write_lock():
                self._repo.execute_write(_tx)
            report["scenario"] = "before_bing"
            report["note"] = "已切换至演示开场态：丙同学教材（L003）暂未上架，甲（计算器）暂无闭环并触发缺口提示。"
        elif scenario == "two_cycle_bonus":
            # 演示场景 2：乙的蓝牙耳机（L009）重新上架 -> 与甲的计算器（L001）即时形成双人互换闭环
            def _tx(tx: ManagedTransaction) -> None:
                self._repo.update_listing_status(tx, "L009", "ON_SHELF", now)
                self._repo.rebuild_listing_edges(tx, "L009", now)

            with self._lock.write_lock():
                self._repo.execute_write(_tx)
            report["scenario"] = "two_cycle_bonus"
            report["note"] = "已切换至全闭环演示态：乙的蓝牙耳机（L009）已上架，甲（L001）同时拥有双人与三人闭环方案。"
        elif scenario == "default":
            report["scenario"] = "default"
            report["note"] = "已恢复默认演示数据集：7 名学生、10 个品类、9 条发布单（8 条在架、1 条下架）。"
        return report

    def check_integrity(self) -> IntegrityReport:
        """执行 R1–R7 图数据完整性核查并输出结构化报告。"""
        with self._lock.read_lock():
            raw = self._repo.execute_read(self._repo.check_integrity)

        rules = [
            IntegrityRuleResult(
                ruleId="R1",
                name="发布单归属唯一（每条发布单恰有 1 条 POSTS 入边）",
                passed=len(raw["r1"]) == 0,
                violationCount=len(raw["r1"]),
                samples=raw["r1"],
            ),
            IntegrityRuleResult(
                ruleId="R2",
                name="可给关系两端均为在架状态（无下架幽灵边）",
                passed=len(raw["r2"]) == 0,
                violationCount=len(raw["r2"]),
                samples=raw["r2"],
            ),
            IntegrityRuleResult(
                ruleId="R3",
                name="可给关系方向与品类匹配一致（a.offerCategory = b.wantCategory 且 a ≠ b）",
                passed=len(raw["r3"]) == 0,
                violationCount=len(raw["r3"]),
                samples=raw["r3"],
            ),
            IntegrityRuleResult(
                ruleId="R4",
                name="同一对发布单之间无重复 CAN_GIVE 边",
                passed=len(raw["r4"]) == 0,
                violationCount=len(raw["r4"]),
                samples=raw["r4"],
            ),
            IntegrityRuleResult(
                ruleId="R5",
                name="在架发布单的 CAN_GIVE 出边完整无遗漏",
                passed=len(raw["r5"]) == 0,
                violationCount=len(raw["r5"]),
                samples=raw["r5"],
            ),
            IntegrityRuleResult(
                ruleId="R6",
                name="发布单提供品类与期望品类互异",
                passed=len(raw["r6"]) == 0,
                violationCount=len(raw["r6"]),
                samples=raw["r6"],
            ),
            IntegrityRuleResult(
                ruleId="R7",
                name="数据库核心唯一性约束就绪（Student/Listing/Category）",
                passed=len(raw["missingConstraints"]) == 0,
                violationCount=len(raw["missingConstraints"]),
                samples=raw["missingConstraints"],
            ),
        ]
        all_ok = all(rule.passed for rule in rules)
        return IntegrityReport(
            ok=all_ok,
            checkedAt=utc_now_iso(),
            counts=raw["counts"],
            rules=rules,
            constraints=raw["constraints"],
        )

    def get_graph_overview(self) -> dict[str, Any]:
        """获取全图结构与统计指标，驱动前端全局交换网络可视化。"""

        def _tx(tx: ManagedTransaction) -> dict[str, Any]:
            cat_map = self._repo.get_category_map(tx)
            data = self._repo.get_graph_overview(tx)
            listings = []
            cycle2_nodes = {nid for cyc in data["cycles2"] for nid in cyc}
            cycle3_nodes = {nid for cyc in data["cycles3"] for nid in cyc}
            for item in data["listings"]:
                offer = str(item["offerCategory"])
                want = str(item["wantCategory"])
                listings.append(
                    {
                        **item,
                        "offerCategoryName": cat_map.get(offer, offer),
                        "wantCategoryName": cat_map.get(want, want),
                        "inCycle2": item["id"] in cycle2_nodes,
                        "inCycle3": item["id"] in cycle3_nodes,
                    }
                )
            edges = [
                {
                    **edge,
                    "categoryName": cat_map.get(str(edge["category"]), str(edge["category"])),
                }
                for edge in data["canGiveEdges"]
            ]
            on_shelf_cnt = sum(1 for x in listings if x["status"] == "ON_SHELF")
            return {
                "students": data["students"],
                "listings": listings,
                "postsEdges": data["postsEdges"],
                "canGiveEdges": edges,
                "cycles2": data["cycles2"],
                "cycles3": data["cycles3"],
                "stats": {
                    "studentCount": len(data["students"]),
                    "listingCount": len(listings),
                    "onShelfCount": on_shelf_cnt,
                    "offShelfCount": len(listings) - on_shelf_cnt,
                    "postsEdgeCount": len(data["postsEdges"]),
                    "canGiveEdgeCount": len(edges),
                    "cycle2Count": len(data["cycles2"]),
                    "cycle3Count": len(data["cycles3"]),
                },
            }

        with self._lock.read_lock():
            return self._repo.execute_read(_tx)
