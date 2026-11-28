"""Neo4j 图数据访问层（GraphRepository）：集中管理所有参数化 Cypher 语句与事务操作。"""

from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

from neo4j import Driver, GraphDatabase, ManagedTransaction
from neo4j.exceptions import (
    AuthError,
    ClientError,
    Neo4jError,
    ServiceUnavailable,
    SessionExpired,
    TransientError,
)

from app.core.config import Settings
from app.core.errors import GraphUnavailableError, StateConflictError

T = TypeVar("T")

# 核心交换闭环参数化 Cypher（按长度 2 / 3 分流，令 Neo4j 优化器充分利用双向邻接展开并避免冗余跳数扫描）
CYCLE_2_CYPHER = """\
MATCH (s1:Student)-[:POSTS]->(a:Listing {id: $listingId})
      -[r1:CAN_GIVE]->(b:Listing)
      -[r2:CAN_GIVE]->(a),
      (s2:Student)-[:POSTS]->(b)
WHERE a.status = 'ON_SHELF'
  AND b.status = 'ON_SHELF'
  AND a.id <> b.id
  AND s1.id <> s2.id
RETURN [
         {
           id: a.id, title: a.title, description: a.description,
           offerCategory: a.offerCategory, wantCategory: a.wantCategory,
           status: a.status, createdAt: a.createdAt, updatedAt: a.updatedAt
         },
         {
           id: b.id, title: b.title, description: b.description,
           offerCategory: b.offerCategory, wantCategory: b.wantCategory,
           status: b.status, createdAt: b.createdAt, updatedAt: b.updatedAt
         }
       ] AS listings,
       [
         {id: s1.id, studentNo: s1.studentNo, name: s1.name},
         {id: s2.id, studentNo: s2.studentNo, name: s2.name}
       ] AS owners,
       [r1.createdAt, r2.createdAt] AS edgeTimes
ORDER BY b.id ASC
LIMIT $limit
"""

CYCLE_3_CYPHER = """\
MATCH (s1:Student)-[:POSTS]->(a:Listing {id: $listingId})
      -[r1:CAN_GIVE]->(b:Listing)
      -[r2:CAN_GIVE]->(c:Listing)
      -[r3:CAN_GIVE]->(a),
      (s2:Student)-[:POSTS]->(b),
      (s3:Student)-[:POSTS]->(c)
WHERE a.status = 'ON_SHELF'
  AND b.status = 'ON_SHELF'
  AND c.status = 'ON_SHELF'
  AND a.id <> b.id AND b.id <> c.id AND a.id <> c.id
  AND s1.id <> s2.id AND s2.id <> s3.id AND s1.id <> s3.id
RETURN [
         {
           id: a.id, title: a.title, description: a.description,
           offerCategory: a.offerCategory, wantCategory: a.wantCategory,
           status: a.status, createdAt: a.createdAt, updatedAt: a.updatedAt
         },
         {
           id: b.id, title: b.title, description: b.description,
           offerCategory: b.offerCategory, wantCategory: b.wantCategory,
           status: b.status, createdAt: b.createdAt, updatedAt: b.updatedAt
         },
         {
           id: c.id, title: c.title, description: c.description,
           offerCategory: c.offerCategory, wantCategory: c.wantCategory,
           status: c.status, createdAt: c.createdAt, updatedAt: c.updatedAt
         }
       ] AS listings,
       [
         {id: s1.id, studentNo: s1.studentNo, name: s1.name},
         {id: s2.id, studentNo: s2.studentNo, name: s2.name},
         {id: s3.id, studentNo: s3.studentNo, name: s3.name}
       ] AS owners,
       [r1.createdAt, r2.createdAt, r3.createdAt] AS edgeTimes
ORDER BY b.id ASC, c.id ASC
LIMIT $limit
"""


def get_cycle_cypher(size: int) -> str:
    return CYCLE_2_CYPHER if size == 2 else CYCLE_3_CYPHER

REBUILD_EDGES_OUT_CYPHER = """\
MATCH (l:Listing {id: $listingId})
WHERE l.status = 'ON_SHELF'
MATCH (t:Listing)
WHERE t.status = 'ON_SHELF'
  AND t.id <> l.id
  AND t.wantCategory = l.offerCategory
MERGE (l)-[r:CAN_GIVE]->(t)
ON CREATE SET r.createdAt = $now
RETURN count(r) AS createdOut
"""

REBUILD_EDGES_IN_CYPHER = """\
MATCH (l:Listing {id: $listingId})
WHERE l.status = 'ON_SHELF'
MATCH (s:Listing)
WHERE s.status = 'ON_SHELF'
  AND s.id <> l.id
  AND s.offerCategory = l.wantCategory
MERGE (s)-[r:CAN_GIVE]->(l)
ON CREATE SET r.createdAt = $now
RETURN count(r) AS createdIn
"""


class GraphRepository:
    """封装 Neo4j Bolt 驱动、事务执行与全部 Cypher 读写操作。"""

    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._driver: Driver = GraphDatabase.driver(
            settings.neo4j_uri,
            auth=(settings.neo4j_user, settings.neo4j_password),
            connection_timeout=settings.neo4j_timeout_seconds,
            connection_acquisition_timeout=settings.neo4j_timeout_seconds,
            max_connection_lifetime=3600,
        )
        # 仅供可靠性测试（RT-01）注入写事务中途故障，生产环境恒为 None
        self.before_rebuild_hook: Callable[[str], None] | None = None

    @property
    def database(self) -> str:
        return self._settings.neo4j_database

    def close(self) -> None:
        self._driver.close()

    def execute_read(self, fn: Callable[[ManagedTransaction], T]) -> T:
        """在 Neo4j 读事务中执行操作，统一将连接/超时异常映射为 503。"""
        try:
            with self._driver.session(database=self.database) as session:
                return session.execute_read(fn)
        except (ServiceUnavailable, SessionExpired, AuthError, TransientError, OSError) as exc:
            raise GraphUnavailableError() from exc
        except ClientError as exc:
            if "ConstraintValidationFailed" in (exc.code or ""):
                raise StateConflictError("数据唯一性约束冲突，请检查学号或编号") from exc
            raise
        except Neo4jError as exc:
            if exc.is_retryable():
                raise GraphUnavailableError() from exc
            raise

    def execute_write(self, fn: Callable[[ManagedTransaction], T]) -> T:
        """在 Neo4j 写事务中执行操作，任何异常均由驱动自动回滚，不留半成品数据。"""
        try:
            with self._driver.session(database=self.database) as session:
                return session.execute_write(fn)
        except (ServiceUnavailable, SessionExpired, AuthError, TransientError, OSError) as exc:
            raise GraphUnavailableError() from exc
        except ClientError as exc:
            if "ConstraintValidationFailed" in (exc.code or ""):
                raise StateConflictError("数据唯一性约束冲突，记录已存在") from exc
            raise
        except Neo4jError as exc:
            if exc.is_retryable():
                raise GraphUnavailableError() from exc
            raise

    # ------------------------------------------------------------------
    # 初始化与健康检查
    # ------------------------------------------------------------------

    def apply_schema(self, schema_path: Path) -> list[str]:
        """逐条执行 schema.cypher 中的约束与索引语句（幂等）。"""
        raw = schema_path.read_text(encoding="utf-8")
        lines = [line for line in raw.splitlines() if not line.strip().startswith("//")]
        statements = [stmt.strip() for stmt in "\n".join(lines).split(";") if stmt.strip()]
        executed: list[str] = []
        try:
            with self._driver.session(database=self.database) as session:
                for stmt in statements:
                    session.run(stmt).consume()
                    executed.append(stmt.splitlines()[0])
        except (ServiceUnavailable, SessionExpired, AuthError, OSError) as exc:
            raise GraphUnavailableError() from exc
        return executed

    def health_check(self) -> dict[str, Any]:
        """校验 Bolt 连通性并返回 Neo4j 版本及响应延迟。"""
        t0 = time.perf_counter()

        def _ping(tx: ManagedTransaction) -> dict[str, Any]:
            rec = tx.run(
                """
                CALL dbms.components() YIELD name, versions, edition
                RETURN name, versions[0] AS version, edition
                LIMIT 1
                """
            ).single()
            counts = tx.run(
                """
                OPTIONAL MATCH (s:Student)
                WITH count(s) AS students
                OPTIONAL MATCH (l:Listing)
                WITH students, count(l) AS listings,
                     sum(CASE WHEN l.status = 'ON_SHELF' THEN 1 ELSE 0 END) AS onShelfListings
                OPTIONAL MATCH ()-[r:CAN_GIVE]->()
                RETURN students, listings, onShelfListings, count(r) AS canGiveEdges
                """
            ).single()
            return {
                "name": rec["name"] if rec else "Neo4j",
                "version": rec["version"] if rec else "unknown",
                "edition": rec["edition"] if rec else "community",
                "counts": dict(counts) if counts else {},
            }

        info = self.execute_read(_ping)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 2)
        return {
            "status": "ok",
            "neo4j": {
                "connected": True,
                "version": info["version"],
                "edition": info["edition"],
                "latencyMs": elapsed_ms,
                "counts": info["counts"],
            },
        }

    # ------------------------------------------------------------------
    # 账户与会话
    # ------------------------------------------------------------------

    def get_student_by_no(self, tx: ManagedTransaction, student_no: str) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (s:Student {studentNo: $studentNo})
            RETURN s.id AS id, s.studentNo AS studentNo, s.name AS name,
                   s.passwordHash AS passwordHash, s.createdAt AS createdAt
            """,
            studentNo=student_no,
        ).single()
        return dict(rec) if rec else None

    def get_student_by_id(self, tx: ManagedTransaction, student_id: str) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (s:Student {id: $studentId})
            RETURN s.id AS id, s.studentNo AS studentNo, s.name AS name,
                   s.createdAt AS createdAt
            """,
            studentId=student_id,
        ).single()
        return dict(rec) if rec else None

    def create_student(self, tx: ManagedTransaction, student: dict[str, Any]) -> dict[str, Any]:
        rec = tx.run(
            """
            CREATE (s:Student {
              id: $id,
              studentNo: $studentNo,
              name: $name,
              passwordHash: $passwordHash,
              createdAt: $createdAt
            })
            RETURN s.id AS id, s.studentNo AS studentNo, s.name AS name, s.createdAt AS createdAt
            """,
            **student,
        ).single()
        assert rec is not None
        return dict(rec)

    def create_session(
        self,
        tx: ManagedTransaction,
        token: str,
        student_id: str,
        created_at: str,
        expires_at: str,
    ) -> None:
        tx.run(
            """
            MATCH (s:Student {id: $studentId})
            CREATE (sess:Session {
              token: $token,
              createdAt: $createdAt,
              expiresAt: $expiresAt
            })-[:FOR_USER]->(s)
            """,
            token=token,
            studentId=student_id,
            createdAt=created_at,
            expiresAt=expires_at,
        ).consume()

    def get_student_by_session(
        self, tx: ManagedTransaction, token: str, now_iso: str
    ) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (sess:Session {token: $token})-[:FOR_USER]->(s:Student)
            WHERE sess.expiresAt > $now
            RETURN s.id AS id, s.studentNo AS studentNo, s.name AS name, s.createdAt AS createdAt
            """,
            token=token,
            now=now_iso,
        ).single()
        return dict(rec) if rec else None

    def delete_session(self, tx: ManagedTransaction, token: str) -> None:
        tx.run(
            """
            MATCH (sess:Session {token: $token})
            DETACH DELETE sess
            """,
            token=token,
        ).consume()

    # ------------------------------------------------------------------
    # 品类字典
    # ------------------------------------------------------------------

    def list_categories(self, tx: ManagedTransaction) -> list[dict[str, Any]]:
        result = tx.run(
            """
            MATCH (c:Category)
            WHERE c.enabled = true
            RETURN c.code AS code, c.name AS name,
                   coalesce(c.examples, '') AS examples,
                   c.enabled AS enabled,
                   coalesce(c.sortOrder, 0) AS sortOrder
            ORDER BY sortOrder ASC, code ASC
            """
        )
        return [dict(r) for r in result]

    def get_category_map(self, tx: ManagedTransaction) -> dict[str, str]:
        rows = self.list_categories(tx)
        return {row["code"]: row["name"] for row in rows}

    # ------------------------------------------------------------------
    # 发布单读写与 CAN_GIVE 关系重建
    # ------------------------------------------------------------------

    def create_listing(
        self,
        tx: ManagedTransaction,
        listing: dict[str, Any],
        owner_id: str,
    ) -> dict[str, Any]:
        rec = tx.run(
            """
            MATCH (s:Student {id: $ownerId})
            CREATE (s)-[:POSTS {createdAt: $createdAt}]->(l:Listing {
              id: $id,
              title: $title,
              description: $description,
              offerCategory: $offerCategory,
              wantCategory: $wantCategory,
              status: $status,
              createdAt: $createdAt,
              updatedAt: $updatedAt
            })
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo
            """,
            ownerId=owner_id,
            **listing,
        ).single()
        assert rec is not None
        return dict(rec)

    def update_listing(
        self,
        tx: ManagedTransaction,
        listing_id: str,
        title: str,
        description: str,
        offer_category: str,
        want_category: str,
        updated_at: str,
    ) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (s:Student)-[:POSTS]->(l:Listing {id: $listingId})
            SET l.title = $title,
                l.description = $description,
                l.offerCategory = $offerCategory,
                l.wantCategory = $wantCategory,
                l.updatedAt = $updatedAt
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo
            """,
            listingId=listing_id,
            title=title,
            description=description,
            offerCategory=offer_category,
            wantCategory=want_category,
            updatedAt=updated_at,
        ).single()
        return dict(rec) if rec else None

    def update_listing_status(
        self,
        tx: ManagedTransaction,
        listing_id: str,
        status: str,
        updated_at: str,
    ) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (s:Student)-[:POSTS]->(l:Listing {id: $listingId})
            SET l.status = $status,
                l.updatedAt = $updatedAt
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo
            """,
            listingId=listing_id,
            status=status,
            updatedAt=updated_at,
        ).single()
        return dict(rec) if rec else None

    def delete_listing_edges(self, tx: ManagedTransaction, listing_id: str) -> int:
        rec = tx.run(
            """
            MATCH (l:Listing {id: $listingId})-[r:CAN_GIVE]-()
            DELETE r
            RETURN count(r) AS deleted
            """,
            listingId=listing_id,
        ).single()
        return int(rec["deleted"]) if rec else 0

    def rebuild_listing_edges(
        self, tx: ManagedTransaction, listing_id: str, now_iso: str
    ) -> dict[str, int]:
        """在同一写事务内先清空该发布单的旧出入边，再按在架与品类相等条件补齐新边。"""
        if self.before_rebuild_hook is not None:
            self.before_rebuild_hook(listing_id)

        deleted = self.delete_listing_edges(tx, listing_id)
        out_rec = tx.run(REBUILD_EDGES_OUT_CYPHER, listingId=listing_id, now=now_iso).single()
        in_rec = tx.run(REBUILD_EDGES_IN_CYPHER, listingId=listing_id, now=now_iso).single()
        return {
            "deleted": deleted,
            "createdOut": int(out_rec["createdOut"]) if out_rec else 0,
            "createdIn": int(in_rec["createdIn"]) if in_rec else 0,
        }

    def rebuild_all_edges(self, tx: ManagedTransaction, now_iso: str) -> dict[str, int]:
        """全量重建图中所有 CAN_GIVE 关系，用于演示数据导入或一致性修复。"""
        del_rec = tx.run("MATCH ()-[r:CAN_GIVE]->() DELETE r RETURN count(r) AS deleted").single()
        cre_rec = tx.run(
            """
            MATCH (a:Listing), (b:Listing)
            WHERE a.status = 'ON_SHELF'
              AND b.status = 'ON_SHELF'
              AND a.id <> b.id
              AND a.offerCategory = b.wantCategory
            MERGE (a)-[r:CAN_GIVE]->(b)
            ON CREATE SET r.createdAt = $now
            RETURN count(r) AS created
            """,
            now=now_iso,
        ).single()
        return {
            "deleted": int(del_rec["deleted"]) if del_rec else 0,
            "created": int(cre_rec["created"]) if cre_rec else 0,
        }

    def get_listing_by_id(self, tx: ManagedTransaction, listing_id: str) -> dict[str, Any] | None:
        rec = tx.run(
            """
            MATCH (s:Student)-[:POSTS]->(l:Listing {id: $listingId})
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo,
                   COUNT { (l)-[:CAN_GIVE]->() } AS outDegree,
                   COUNT { ()-[:CAN_GIVE]->(l) } AS inDegree
            """,
            listingId=listing_id,
        ).single()
        return dict(rec) if rec else None

    def list_market_listings(
        self,
        tx: ManagedTransaction,
        *,
        category: str | None,
        want_category: str | None,
        q: str | None,
        sort: str,
        page: int,
        size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        """查询所有在架发布单，支持提供品类筛选、期望品类筛选、关键词搜索、白名单排序与分页。"""
        order_clause = "l.title ASC, l.id ASC" if sort == "title" else "l.createdAt DESC, l.id ASC"
        skip = (page - 1) * size
        params: dict[str, Any] = {
            "category": category or None,
            "wantCategory": want_category or None,
            "q": q.strip().lower() if q and q.strip() else None,
            "skip": skip,
            "limit": size,
        }

        total_rec = tx.run(
            """
            MATCH (s:Student)-[:POSTS]->(l:Listing)
            WHERE l.status = 'ON_SHELF'
              AND ($category IS NULL OR l.offerCategory = $category)
              AND ($wantCategory IS NULL OR l.wantCategory = $wantCategory)
              AND ($q IS NULL
                   OR toLower(l.title) CONTAINS $q
                   OR toLower(coalesce(l.description, '')) CONTAINS $q)
            RETURN count(l) AS total
            """,
            **params,
        ).single()
        total = int(total_rec["total"]) if total_rec else 0

        rows = tx.run(
            f"""
            MATCH (s:Student)-[:POSTS]->(l:Listing)
            WHERE l.status = 'ON_SHELF'
              AND ($category IS NULL OR l.offerCategory = $category)
              AND ($wantCategory IS NULL OR l.wantCategory = $wantCategory)
              AND ($q IS NULL
                   OR toLower(l.title) CONTAINS $q
                   OR toLower(coalesce(l.description, '')) CONTAINS $q)
            ORDER BY {order_clause}
            SKIP $skip
            LIMIT $limit
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo,
                   COUNT {{ (l)-[:CAN_GIVE]->() }} AS outDegree,
                   COUNT {{ ()-[:CAN_GIVE]->(l) }} AS inDegree
            """,
            **params,
        )
        return [dict(r) for r in rows], total

    def list_my_listings(
        self,
        tx: ManagedTransaction,
        *,
        student_id: str,
        page: int,
        size: int,
    ) -> tuple[list[dict[str, Any]], int]:
        skip = (page - 1) * size
        total_rec = tx.run(
            """
            MATCH (s:Student {id: $studentId})-[:POSTS]->(l:Listing)
            RETURN count(l) AS total
            """,
            studentId=student_id,
        ).single()
        total = int(total_rec["total"]) if total_rec else 0

        rows = tx.run(
            """
            MATCH (s:Student {id: $studentId})-[:POSTS]->(l:Listing)
            ORDER BY l.createdAt DESC, l.id ASC
            SKIP $skip
            LIMIT $limit
            RETURN l.id AS id, l.title AS title, l.description AS description,
                   l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                   l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                   s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo,
                   COUNT { (l)-[:CAN_GIVE]->() } AS outDegree,
                   COUNT { ()-[:CAN_GIVE]->(l) } AS inDegree
            """,
            studentId=student_id,
            skip=skip,
            limit=size,
        )
        return [dict(r) for r in rows], total

    # ------------------------------------------------------------------
    # 交换闭环查询与缺口提示（Gap Hints）
    # ------------------------------------------------------------------

    def query_cycles(
        self, tx: ManagedTransaction, listing_id: str, size: int, limit: int = 100
    ) -> list[dict[str, Any]]:
        """沿 CAN_GIVE 有向边查找长度恰好等于 size 的闭环路径（双向邻接优化 + LIMIT 截断）。"""
        result = tx.run(get_cycle_cypher(size), listingId=listing_id, limit=limit)
        return [dict(r) for r in result]

    def query_open_neighbors(
        self, tx: ManagedTransaction, listing_id: str
    ) -> dict[str, list[dict[str, Any]]]:
        """查询起点发布单的 1 跳出边/入边邻居，用于生成“还差一环即可闭环”建议。"""
        in_rows = tx.run(
            """
            MATCH (s1:Student)-[:POSTS]->(a:Listing {id: $listingId})
            MATCH (s2:Student)-[:POSTS]->(b:Listing)-[:CAN_GIVE]->(a)
            WHERE a.status = 'ON_SHELF' AND b.status = 'ON_SHELF' AND s1.id <> s2.id
            RETURN b.id AS listingId, b.title AS title,
                   b.offerCategory AS offerCategory, b.wantCategory AS wantCategory,
                   s2.id AS ownerId, s2.name AS ownerName
            ORDER BY b.id ASC
            LIMIT 5
            """,
            listingId=listing_id,
        )
        out_rows = tx.run(
            """
            MATCH (s1:Student)-[:POSTS]->(a:Listing {id: $listingId})
            MATCH (a)-[:CAN_GIVE]->(b:Listing)<-[:POSTS]-(s2:Student)
            WHERE a.status = 'ON_SHELF' AND b.status = 'ON_SHELF' AND s1.id <> s2.id
            RETURN b.id AS listingId, b.title AS title,
                   b.offerCategory AS offerCategory, b.wantCategory AS wantCategory,
                   s2.id AS ownerId, s2.name AS ownerName
            ORDER BY b.id ASC
            LIMIT 5
            """,
            listingId=listing_id,
        )
        return {
            "incoming": [dict(r) for r in in_rows],
            "outgoing": [dict(r) for r in out_rows],
        }

    # ------------------------------------------------------------------
    # 全局图谱概览与完整性检查
    # ------------------------------------------------------------------

    def get_graph_overview(self, tx: ManagedTransaction) -> dict[str, Any]:
        """返回全图节点、关系与处于有效闭环中的发布单集合，支撑全局图谱可视化。"""
        students = [
            dict(r)
            for r in tx.run(
                """
                MATCH (s:Student)
                RETURN s.id AS id, s.studentNo AS studentNo, s.name AS name, s.createdAt AS createdAt
                ORDER BY s.id ASC
                """
            )
        ]
        listings = [
            dict(r)
            for r in tx.run(
                """
                MATCH (s:Student)-[:POSTS]->(l:Listing)
                RETURN l.id AS id, l.title AS title, l.description AS description,
                       l.offerCategory AS offerCategory, l.wantCategory AS wantCategory,
                       l.status AS status, l.createdAt AS createdAt, l.updatedAt AS updatedAt,
                       s.id AS ownerId, s.name AS ownerName, s.studentNo AS ownerStudentNo
                ORDER BY l.id ASC
                """
            )
        ]
        posts_edges = [
            dict(r)
            for r in tx.run(
                """
                MATCH (s:Student)-[r:POSTS]->(l:Listing)
                RETURN s.id AS source, l.id AS target, r.createdAt AS createdAt
                ORDER BY s.id ASC, l.id ASC
                """
            )
        ]
        can_give_edges = [
            dict(r)
            for r in tx.run(
                """
                MATCH (a:Listing)-[r:CAN_GIVE]->(b:Listing)
                RETURN a.id AS source, b.id AS target,
                       a.offerCategory AS category, r.createdAt AS createdAt
                ORDER BY a.id ASC, b.id ASC
                """
            )
        ]
        # 找出所有参与合法 2 人或 3 人闭环（在架且参与者互异）的发布单编号与边
        cycle_2_rows = [
            dict(r)
            for r in tx.run(
                """
                MATCH (s1:Student)-[:POSTS]->(a:Listing)-[:CAN_GIVE]->(b:Listing)-[:CAN_GIVE]->(a),
                      (s2:Student)-[:POSTS]->(b)
                WHERE a.status = 'ON_SHELF' AND b.status = 'ON_SHELF'
                  AND a.id < b.id AND s1.id <> s2.id
                RETURN [a.id, b.id] AS nodeIds
                """
            )
        ]
        cycle_3_rows = [
            dict(r)
            for r in tx.run(
                """
                MATCH (s1:Student)-[:POSTS]->(a:Listing)-[:CAN_GIVE]->(b:Listing)
                      -[:CAN_GIVE]->(c:Listing)-[:CAN_GIVE]->(a),
                      (s2:Student)-[:POSTS]->(b),
                      (s3:Student)-[:POSTS]->(c)
                WHERE a.status = 'ON_SHELF' AND b.status = 'ON_SHELF' AND c.status = 'ON_SHELF'
                  AND a.id < b.id AND a.id < c.id AND b.id <> c.id
                  AND s1.id <> s2.id AND s2.id <> s3.id AND s1.id <> s3.id
                RETURN [a.id, b.id, c.id] AS nodeIds
                """
            )
        ]
        return {
            "students": students,
            "listings": listings,
            "postsEdges": posts_edges,
            "canGiveEdges": can_give_edges,
            "cycles2": [row["nodeIds"] for row in cycle_2_rows],
            "cycles3": [row["nodeIds"] for row in cycle_3_rows],
        }

    def check_integrity(self, tx: ManagedTransaction) -> dict[str, Any]:
        """按需求分析表 4-4 逐条执行 R1-R7 图数据完整性核查。"""
        counts_rec = tx.run(
            """
            OPTIONAL MATCH (s:Student)
            WITH count(s) AS students
            OPTIONAL MATCH (c:Category)
            WITH students, count(c) AS categories
            OPTIONAL MATCH (l:Listing)
            WITH students, categories, count(l) AS listings,
                 sum(CASE WHEN l.status = 'ON_SHELF' THEN 1 ELSE 0 END) AS onShelfListings,
                 sum(CASE WHEN l.status = 'OFF_SHELF' THEN 1 ELSE 0 END) AS offShelfListings
            OPTIONAL MATCH ()-[p:POSTS]->()
            WITH students, categories, listings, onShelfListings, offShelfListings, count(p) AS postsEdges
            OPTIONAL MATCH ()-[g:CAN_GIVE]->()
            RETURN students, categories, listings, onShelfListings, offShelfListings,
                   postsEdges, count(g) AS canGiveEdges
            """
        ).single()
        counts = dict(counts_rec) if counts_rec else {}

        # R1: 每条发布单必须且只能属于一个学生
        r1 = [
            f"{r['id']}(owners={r['cnt']})"
            for r in tx.run(
                """
                MATCH (l:Listing)
                OPTIONAL MATCH (s:Student)-[:POSTS]->(l)
                WITH l, count(s) AS cnt
                WHERE cnt <> 1
                RETURN l.id AS id, cnt
                LIMIT 20
                """
            )
        ]
        # R2: 可给关系两端必须都在架
        r2 = [
            f"{r['src']}->{r['dst']}"
            for r in tx.run(
                """
                MATCH (a:Listing)-[:CAN_GIVE]->(b:Listing)
                WHERE a.status <> 'ON_SHELF' OR b.status <> 'ON_SHELF'
                RETURN a.id AS src, b.id AS dst
                LIMIT 20
                """
            )
        ]
        # R3: 可给关系方向必须满足 a.offerCategory = b.wantCategory 且非自边
        r3 = [
            f"{r['src']}->{r['dst']}"
            for r in tx.run(
                """
                MATCH (a:Listing)-[:CAN_GIVE]->(b:Listing)
                WHERE a.offerCategory <> b.wantCategory OR a.id = b.id
                RETURN a.id AS src, b.id AS dst
                LIMIT 20
                """
            )
        ]
        # R4: 同一对发布单之间不得出现重复的可给关系
        r4 = [
            f"{r['src']}->{r['dst']}(x{r['cnt']})"
            for r in tx.run(
                """
                MATCH (a:Listing)-[r:CAN_GIVE]->(b:Listing)
                WITH a.id AS src, b.id AS dst, count(r) AS cnt
                WHERE cnt > 1
                RETURN src, dst, cnt
                LIMIT 20
                """
            )
        ]
        # R5: 每条在架发布单的出边必须完整覆盖其提供品类对应的全部匹配项（无遗漏边）
        r5 = [
            f"{r['src']}->{r['dst']}"
            for r in tx.run(
                """
                MATCH (a:Listing), (b:Listing)
                WHERE a.status = 'ON_SHELF'
                  AND b.status = 'ON_SHELF'
                  AND a.id <> b.id
                  AND a.offerCategory = b.wantCategory
                  AND NOT (a)-[:CAN_GIVE]->(b)
                RETURN a.id AS src, b.id AS dst
                LIMIT 20
                """
            )
        ]
        # R6: 同一条发布单的提供品类与期望品类不得相同
        r6 = [
            r["id"]
            for r in tx.run(
                """
                MATCH (l:Listing)
                WHERE l.offerCategory = l.wantCategory
                RETURN l.id AS id
                LIMIT 20
                """
            )
        ]
        # R7: 唯一性约束存在检查
        constraints = [
            r["name"]
            for r in tx.run("SHOW CONSTRAINTS YIELD name RETURN name ORDER BY name ASC")
        ]
        required_constraints = {
            "student_no_unique",
            "listing_id_unique",
            "category_code_unique",
        }
        missing_constraints = sorted(required_constraints - set(constraints))

        return {
            "counts": counts,
            "r1": r1,
            "r2": r2,
            "r3": r3,
            "r4": r4,
            "r5": r5,
            "r6": r6,
            "constraints": constraints,
            "missingConstraints": missing_constraints,
        }

    # ------------------------------------------------------------------
    # 演示数据幂等导入与重置
    # ------------------------------------------------------------------

    def clear_all_data(self, tx: ManagedTransaction) -> None:
        tx.run("MATCH (n) DETACH DELETE n").consume()

    def merge_category(self, tx: ManagedTransaction, cat: dict[str, Any]) -> bool:
        rec = tx.run(
            """
            OPTIONAL MATCH (existing:Category {code: $code})
            WITH existing IS NULL AS isNew
            MERGE (c:Category {code: $code})
            ON CREATE SET c.name = $name,
                          c.examples = $examples,
                          c.enabled = $enabled,
                          c.sortOrder = $sortOrder
            ON MATCH SET c.name = $name,
                         c.examples = $examples,
                         c.sortOrder = $sortOrder
            RETURN isNew
            """,
            **cat,
        ).single()
        return bool(rec["isNew"]) if rec else False

    def merge_student_idempotent(self, tx: ManagedTransaction, stu: dict[str, Any]) -> bool:
        """幂等写入学生：已存在时保留用户密码与状态，不覆盖。"""
        rec = tx.run(
            """
            OPTIONAL MATCH (existing:Student {studentNo: $studentNo})
            WITH existing IS NULL AS isNew
            MERGE (s:Student {studentNo: $studentNo})
            ON CREATE SET s.id = $id,
                          s.name = $name,
                          s.passwordHash = $passwordHash,
                          s.createdAt = $createdAt
            RETURN isNew
            """,
            **stu,
        ).single()
        return bool(rec["isNew"]) if rec else False

    def merge_listing_idempotent(self, tx: ManagedTransaction, item: dict[str, Any]) -> bool:
        """幂等写入发布单：已存在时绝不覆盖用户手动修改过的状态（status）与内容。"""
        rec = tx.run(
            """
            MATCH (s:Student {id: $ownerId})
            OPTIONAL MATCH (existing:Listing {id: $id})
            WITH s, existing IS NULL AS isNew
            MERGE (l:Listing {id: $id})
            ON CREATE SET l.title = $title,
                          l.description = $description,
                          l.offerCategory = $offerCategory,
                          l.wantCategory = $wantCategory,
                          l.status = $status,
                          l.createdAt = $createdAt,
                          l.updatedAt = $updatedAt
            MERGE (s)-[r:POSTS]->(l)
            ON CREATE SET r.createdAt = $createdAt
            RETURN isNew
            """,
            **item,
        ).single()
        return bool(rec["isNew"]) if rec else False
