"""接口与集成测试集（连接真实 Neo4j）：逐条覆盖测试文档 FT-01-01 至 FT-06-02 与安全性校验。"""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.services.import_service import ImportService


def _login(client: TestClient, student_no: str, password: str = "password123") -> None:
    resp = client.post("/api/auth/login", json={"studentNo": student_no, "password": password})
    assert resp.status_code == 200, resp.text


# ---------------- FT-01: 账户与会话 ----------------


def test_ft_01_01_register_and_login(client: TestClient) -> None:
    res = client.post(
        "/api/auth/register",
        json={"studentNo": "20268801", "name": "新同学", "password": "password123"},
    )
    assert res.status_code == 201
    body = res.json()
    assert body["studentNo"] == "20268801"
    assert "passwordHash" not in body

    login_res = client.post(
        "/api/auth/login",
        json={"studentNo": "20268801", "password": "password123"},
    )
    assert login_res.status_code == 200
    set_cookie = login_res.headers.get("set-cookie", "")
    assert "HttpOnly" in set_cookie
    assert "SameSite=lax" in set_cookie or "samesite=lax" in set_cookie.lower()


def test_ft_01_02_duplicate_student_no_conflict(client: TestClient) -> None:
    res = client.post(
        "/api/auth/register",
        json={"studentNo": " 20260101 ", "name": "重复学号", "password": "password123"},
    )
    assert res.status_code == 409
    assert res.json()["code"] == "STATE_CONFLICT"


def test_ft_01_03_short_password_rejected(client: TestClient) -> None:
    res = client.post(
        "/api/auth/register",
        json={"studentNo": "20268802", "name": "短口令", "password": "123456"},
    )
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_ft_01_04_login_wrong_password(client: TestClient) -> None:
    res = client.post(
        "/api/auth/login",
        json={"studentNo": "20260101", "password": "wrong-password"},
    )
    assert res.status_code == 401
    assert res.json()["code"] == "UNAUTHENTICATED"
    assert client.get("/api/auth/me").status_code == 401


def test_ft_01_05_logout_revokes_session(client: TestClient) -> None:
    _login(client, "20260101")
    assert client.get("/api/auth/me").status_code == 200
    assert client.post("/api/auth/logout").status_code == 204
    assert client.get("/api/listings/mine").status_code == 401


def test_security_forged_cookie_rejected(client: TestClient) -> None:
    client.cookies.set("cm_session", "forged-invalid-session-token")
    res = client.post(
        "/api/listings",
        json={
            "title": "伪造会话测试物品",
            "description": "",
            "offerCategory": "BOOK",
            "wantCategory": "ELEC",
        },
    )
    assert res.status_code == 401


# ---------------- FT-02: 发布管理 ----------------


def test_ft_02_01_create_listing_visible_in_market(client: TestClient) -> None:
    _login(client, "20260101")
    res = client.post(
        "/api/listings",
        json={
            "title": "罗技静音无线鼠标",
            "description": "九五成新，附带接收器",
            "offerCategory": "DIGI",
            "wantCategory": "BOOK",
        },
    )
    assert res.status_code == 201
    created = res.json()
    assert created["status"] == "ON_SHELF"
    assert created["ownerStudentNo"] == "20260101"

    market = client.get("/api/listings", params={"q": "静音无线鼠标"})
    assert market.status_code == 200
    assert any(item["id"] == created["id"] for item in market.json()["items"])


def test_ft_02_02_create_same_categories_422(client: TestClient) -> None:
    _login(client, "20260101")
    res = client.post(
        "/api/listings",
        json={
            "title": "同品类非法物品",
            "description": "",
            "offerCategory": "BOOK",
            "wantCategory": "BOOK",
        },
    )
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"


def test_ft_02_03_edit_others_listing_403(client: TestClient) -> None:
    _login(client, "20260101")  # 甲尝试修改乙的 L002
    res = client.put(
        "/api/listings/L002",
        json={
            "title": "越权篡改标题",
            "description": "",
            "offerCategory": "ELEC",
            "wantCategory": "BOOK",
        },
    )
    assert res.status_code == 403
    assert res.json()["code"] == "FORBIDDEN"
    detail = client.get("/api/listings/L002").json()
    assert detail["title"] != "越权篡改标题"


def test_ft_02_04_and_05_off_shelf_and_relist_lifecycle(client: TestClient) -> None:
    _login(client, "20260103")  # 丙下架 L003（教材）
    off = client.post("/api/listings/L003/status", json={"status": "OFF_SHELF"})
    assert off.status_code == 200
    assert off.json()["status"] == "OFF_SHELF"

    # 重复下架返回 409 STATE_CONFLICT (E06)
    dup_off = client.post("/api/listings/L003/status", json={"status": "OFF_SHELF"})
    assert dup_off.status_code == 409
    assert dup_off.json()["code"] == "STATE_CONFLICT"

    # 集市与搜索均不再出现 L003
    market = client.get("/api/listings", params={"q": "数据库系统概念"}).json()
    assert market["total"] == 0

    # 甲查询三人闭环消失，且触发缺口提示
    m_empty = client.get("/api/matches", params={"listingId": "L001", "size": 3}).json()
    assert m_empty["status"] == "EMPTY"
    assert m_empty["cycles"] == []
    assert any(
        h["missingOfferCategory"] == "BOOK" and h["missingWantCategory"] == "STUDY"
        for h in m_empty["gapHints"]
    )

    # 丙重新上架 L003，三人闭环恢复
    on = client.post("/api/listings/L003/status", json={"status": "ON_SHELF"})
    assert on.status_code == 200
    m_found = client.get("/api/matches", params={"listingId": "L001", "size": 3}).json()
    assert m_found["status"] == "FOUND"
    assert len(m_found["cycles"]) == 1


# ---------------- FT-03: 集市浏览与安全查询 ----------------


def test_ft_03_01_filter_by_category(client: TestClient) -> None:
    res = client.get("/api/listings", params={"category": "ELEC"})
    assert res.status_code == 200
    items = res.json()["items"]
    assert len(items) == 1
    assert all(i["offerCategory"] == "ELEC" and i["status"] == "ON_SHELF" for i in items)


def test_ft_03_02_keyword_search_and_cypher_injection_safety(client: TestClient) -> None:
    res = client.get("/api/listings", params={"q": "计算器"})
    assert res.status_code == 200
    assert res.json()["total"] == 1
    assert res.json()["items"][0]["id"] == "L001"

    # Cypher 注入负载测试：参数化查询不会报错或泄露全部数据
    inj = client.get("/api/listings", params={"q": "' OR 1=1 WITH l MATCH (n) RETURN n //"})
    assert inj.status_code == 200
    assert inj.json()["total"] == 0


def test_ft_03_03_pagination_bounds(client: TestClient) -> None:
    p1 = client.get("/api/listings", params={"page": 1, "size": 5}).json()
    assert p1["total"] == 8
    assert len(p1["items"]) == 5

    p2 = client.get("/api/listings", params={"page": 2, "size": 5}).json()
    assert len(p2["items"]) == 3

    p3 = client.get("/api/listings", params={"page": 3, "size": 5}).json()
    assert p3["items"] == []

    too_big = client.get("/api/listings", params={"page": 1, "size": 51})
    assert too_big.status_code == 422


def test_ft_03_04_invalid_sort_and_malformed_json(client: TestClient) -> None:
    bad_sort = client.get("/api/listings", params={"sort": "drop_table"})
    assert bad_sort.status_code == 422
    assert bad_sort.json()["code"] == "VALIDATION_ERROR"

    bad_json = client.post(
        "/api/auth/login",
        content=b"{not valid json",
        headers={"Content-Type": "application/json"},
    )
    assert bad_json.status_code == 400
    assert bad_json.json()["code"] == "BAD_REQUEST"


# ---------------- FT-04: 交换匹配 ----------------


def test_ft_04_01_two_person_cycle(client: TestClient) -> None:
    res = client.get("/api/matches", params={"listingId": "L004", "size": 2})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "FOUND"
    assert len(body["cycles"]) == 1
    cyc = body["cycles"][0]
    assert cyc["size"] == 2
    assert len(cyc["transfers"]) == 2
    assert cyc["transfers"][0]["fromListingId"] == "L004"
    assert cyc["transfers"][0]["toListingId"] == "L005"
    assert cyc["transfers"][1]["fromListingId"] == "L005"
    assert cyc["transfers"][1]["toListingId"] == "L004"


def test_ft_04_02_three_person_cycle(client: TestClient) -> None:
    res = client.get("/api/matches", params={"listingId": "L001", "size": 3})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "FOUND"
    assert len(body["cycles"]) == 1
    transfers = body["cycles"][0]["transfers"]
    assert [(t["fromListingId"], t["toListingId"]) for t in transfers] == [
        ("L001", "L003"),
        ("L003", "L002"),
        ("L002", "L001"),
    ]


def test_ft_04_03_open_chain_no_cycle(client: TestClient) -> None:
    res = client.get("/api/matches", params={"listingId": "L006", "size": 3})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "EMPTY"
    assert body["cycles"] == []
    assert len(body["gapHints"]) >= 1


def test_ft_04_04_off_shelf_start_returns_empty_notice(client: TestClient) -> None:
    res = client.get("/api/matches", params={"listingId": "L009", "size": 2})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "OFF_SHELF"
    assert body["cycles"] == []
    assert "已下架" in body["message"]


def test_ft_04_05_same_student_complementary_listings_excluded(client: TestClient) -> None:
    _login(client, "20260101")  # 甲已有 L001 (STUDY -> ELEC)，再发一条 ELEC -> STUDY
    created = client.post(
        "/api/listings",
        json={
            "title": "甲自己的闲置耳机",
            "description": "测试同人互补排除",
            "offerCategory": "ELEC",
            "wantCategory": "STUDY",
        },
    )
    assert created.status_code == 201
    m = client.get("/api/matches", params={"listingId": "L001", "size": 2}).json()
    assert m["cycles"] == []


def test_ft_04_06_rotation_dedup_across_all_three_starts(client: TestClient) -> None:
    keys = []
    for start_id in ("L001", "L002", "L003"):
        body = client.get("/api/matches", params={"listingId": start_id, "size": 3}).json()
        assert len(body["cycles"]) == 1
        keys.append(body["cycles"][0]["cycleKey"])
    assert keys == ["L001->L003->L002", "L001->L003->L002", "L001->L003->L002"]


def test_ft_04_07_invalid_depth_422(client: TestClient) -> None:
    res = client.get("/api/matches", params={"listingId": "L001", "size": 4})
    assert res.status_code == 422
    assert res.json()["code"] == "VALIDATION_ERROR"


# ---------------- FT-05 & FT-06: 图数据维护与演示数据 ----------------


def test_ft_05_01_off_shelf_deletes_all_edges(client: TestClient) -> None:
    _login(client, "20260103")
    res = client.post("/api/listings/L003/status", json={"status": "OFF_SHELF"})
    assert res.status_code == 200
    assert res.json()["outDegree"] == 0
    assert res.json()["inDegree"] == 0


def test_ft_05_02_edit_category_rebuilds_edges_and_updates_cycles(client: TestClient) -> None:
    _login(client, "20260104")  # 丁原为 L004 (DIGI -> LIFE)，改为 DIGI -> OTHER
    upd = client.put(
        "/api/listings/L004",
        json={
            "title": "87键红轴热插拔机械键盘",
            "description": "改为想换其他品类",
            "offerCategory": "DIGI",
            "wantCategory": "OTHER",
        },
    )
    assert upd.status_code == 200
    assert client.get("/api/matches", params={"listingId": "L004", "size": 2}).json()["cycles"] == []
    integrity = client.get("/api/admin/integrity").json()
    assert integrity["ok"] is True


def test_ft_05_03_and_ft_06_01_02_constraints_idempotency_and_integrity(client: TestClient) -> None:
    # 先手动修改 L003 为下架，再执行幂等导入，验证不重复创建且不覆盖用户已改状态
    _login(client, "20260103")
    assert client.post("/api/listings/L003/status", json={"status": "OFF_SHELF"}).status_code == 200

    importer = ImportService(client.app.state.repo, client.app.state.lock)  # type: ignore[union-attr]
    report = importer.import_demo(reset=False)
    assert report["businessAdded"] == 0
    assert report["businessSkipped"] == 16
    assert client.get("/api/listings/L003").json()["status"] == "OFF_SHELF"

    integrity = client.get("/api/admin/integrity").json()
    assert integrity["ok"] is True
    assert all(rule["violationCount"] == 0 for rule in integrity["rules"])


def test_graph_overview_health_categories_and_demo_scenarios(client: TestClient) -> None:
    cats = client.get("/api/categories")
    assert cats.status_code == 200
    assert len(cats.json()) == 10

    health = client.get("/api/health")
    assert health.status_code == 200
    assert health.json()["neo4j"]["connected"] is True

    overview = client.get("/api/graph/overview").json()
    assert overview["stats"]["studentCount"] == 7
    assert overview["stats"]["onShelfCount"] == 8
    assert overview["stats"]["cycle2Count"] == 1
    assert overview["stats"]["cycle3Count"] == 1

    # 演示场景切换与显式重置保护
    assert client.post("/api/demo/reset", json={"force": False}).status_code == 422
    sc1 = client.post("/api/demo/scenario", json={"scenario": "before_bing"})
    assert sc1.status_code == 200
    assert client.get("/api/matches", params={"listingId": "L001", "size": 3}).json()["cycles"] == []

    sc2 = client.post("/api/demo/scenario", json={"scenario": "two_cycle_bonus"})
    assert sc2.status_code == 200
    assert len(client.get("/api/matches", params={"listingId": "L001", "size": 2}).json()["cycles"]) == 1

    # 扩展图谱场景（panorama）：在标准集上幂等追加 14 名学生与 18 条发布单，保持 R1-R7 完整
    client.post("/api/demo/reset", json={"force": True})
    sc3 = client.post("/api/demo/scenario", json={"scenario": "panorama"})
    assert sc3.status_code == 200
    pano_overview = client.get("/api/graph/overview").json()
    assert pano_overview["stats"]["studentCount"] == 21
    assert pano_overview["stats"]["listingCount"] == 27
    assert pano_overview["stats"]["onShelfCount"] == 24
    assert pano_overview["stats"]["cycle2Count"] >= 2
    assert pano_overview["stats"]["cycle3Count"] >= 2
    assert client.get("/api/admin/integrity").json()["ok"] is True

    reset_ok = client.post("/api/demo/reset", json={"force": True})
    assert reset_ok.status_code == 200

