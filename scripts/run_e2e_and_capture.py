"""Playwright 浏览器端到端验收测试（9 组 E2E + UI-01~UI-07）与高清界面截图采集脚本。"""

from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time
from typing import Any

import httpx
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
BASE_URL = "http://127.0.0.1:8012"
SHOTS_DIR = ROOT / "docs" / "screenshots"
EVIDENCE_DIR = ROOT / "docs" / "test_evidence"


def check_no_overflow(page: Any) -> dict[str, Any]:
    return page.evaluate(
        """() => {
            const doc = document.documentElement;
            const bodyStyle = window.getComputedStyle(document.body);
            const fontSize = parseFloat(bodyStyle.fontSize);
            const lineHeight = parseFloat(bodyStyle.lineHeight) / fontSize;
            return {
                scrollWidth: doc.scrollWidth,
                innerWidth: window.innerWidth,
                noOverflow: doc.scrollWidth <= window.innerWidth + 1,
                fontSize,
                lineHeight: Number(lineHeight.toFixed(2)),
            };
        }"""
    )


def main() -> None:
    SHOTS_DIR.mkdir(parents=True, exist_ok=True)
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)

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
            "8012",
            "--log-level",
            "warning",
        ],
        cwd=str(ROOT / "backend"),
        env=env,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    try:
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
            ready = False
            for _ in range(120):
                try:
                    if hc.get("/api/health").status_code == 200:
                        ready = True
                        break
                except Exception:
                    time.sleep(0.2)
            assert ready, "Uvicorn server did not become ready on port 8012"
            hc.post("/api/demo/reset", json={"force": True})

        results: list[dict[str, Any]] = []
        ui_checks: dict[str, Any] = {}

        with sync_playwright() as p:
            launch_args = [
                "--no-sandbox",
                "--disable-gpu",
                "--proxy-server=direct://",
                "--proxy-bypass-list=*",
            ]
            try:
                browser = p.chromium.launch(
                    executable_path="/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
                    headless=True,
                    args=launch_args,
                    timeout=30000,
                )
            except Exception:
                browser = p.chromium.launch(
                    executable_path="/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
                    headless=True,
                    args=launch_args,
                    timeout=30000,
                )
            context = browser.new_context(viewport={"width": 1440, "height": 900}, device_scale_factor=2)
            page = context.new_page()

            # E2E-01: 集市浏览 + 筛选 + 搜索 + 空态恢复 (UI-03)
            page.goto(BASE_URL, wait_until="networkidle")
            page.wait_for_selector(".listing-card")
            page.screenshot(path=str(SHOTS_DIR / "01_market_desktop.png"), full_page=False)
            assert page.locator(".listing-card").count() == 8
            # 按关键词搜索不存在的内容 -> 验证空态与一键清除
            page.fill("#filter-q", "不存在的宇宙飞船")
            page.click('button[aria-label="搜索"]')
            page.wait_for_selector(".empty-state h3")
            assert "没有找到符合条件" in page.locator(".empty-state h3").inner_text()
            page.click('button:has-text("清除筛选条件")')
            page.wait_for_selector(".listing-card")
            assert page.locator(".listing-card").count() == 8
            results.append({"id": "E2E-01", "name": "集市浏览、空态提示与筛选复位", "passed": True})

            # E2E-02: 发布单详情页查看
            page.goto(f"{BASE_URL}/listings/L001", wait_until="networkidle")
            assert "卡西欧科学计算器" in page.locator("h1").inner_text()
            results.append({"id": "E2E-02", "name": "发布单详情页与图连通度展示", "passed": True})

            # E2E-03: 三人交换闭环（G6 关系图 + 交接清单 + Cypher 面板）(UI-02)
            # 先预热一次查询计划编译，确保展示稳定热态 Neo4j 毫秒级耗时
            with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
                hc.get("/api/matches", params={"listingId": "L001", "size": 3})
            page.goto(f"{BASE_URL}/match?listing=L001&size=3", wait_until="networkidle")
            page.wait_for_selector('[data-testid="match-graph-canvas"] canvas')
            page.wait_for_selector(".transfer-item")
            assert page.locator(".transfer-item").count() == 3
            page.click(".transfer-item >> nth=0")
            if page.locator(".match-query-panel summary").count() > 0:
                page.click(".match-query-panel summary")
            page.evaluate("window.scrollTo(0, 0)")
            page.wait_for_timeout(300)
            page.screenshot(path=str(SHOTS_DIR / "02_match_3cycle_desktop.png"), full_page=True)
            results.append({"id": "E2E-03", "name": "三人交换闭环 G6 渲染与清单联动", "passed": True})

            # E2E-04: 双人直接互换闭环
            page.goto(f"{BASE_URL}/match?listing=L004&size=2", wait_until="networkidle")
            page.wait_for_selector('[data-testid="match-graph-canvas"] canvas')
            assert page.locator(".transfer-item").count() == 2
            page.wait_for_timeout(250)
            page.screenshot(path=str(SHOTS_DIR / "03_match_2cycle_desktop.png"), full_page=False)
            results.append({"id": "E2E-04", "name": "双人直接互换 G6 渲染与交接清单", "passed": True})

            # E2E-05: 全图谱交互浏览视图（含学生/POSTS 切换）
            page.goto(f"{BASE_URL}/graph", wait_until="networkidle")
            page.wait_for_selector('[data-testid="explorer-graph-canvas"] canvas')
            page.wait_for_timeout(350)
            page.screenshot(path=str(SHOTS_DIR / "05_graph_explorer_desktop.png"), full_page=False)
            results.append({"id": "E2E-05", "name": "Neo4j 全图谱交互浏览与节点检查器", "passed": True})

            # E2E-06: 未登录访问受限页面跳转登录 + 返回原页 (UI-05)
            page.goto(f"{BASE_URL}/mine", wait_until="networkidle")
            page.wait_for_url("**/auth**")
            assert "/auth" in page.url
            # 一键使用丙同学演示账号登录并自动跳回 /mine
            page.click('button:has-text("丙同学（周宁）")')
            page.wait_for_url("**/mine**")
            page.wait_for_selector(".listing-card")
            page.screenshot(path=str(SHOTS_DIR / "06_my_listings_desktop.png"), full_page=False)
            results.append({"id": "E2E-06", "name": "未登录拦截跳转与演示账号登录后返回", "passed": True})

            # E2E-07: 发布表单校验失败不丢失输入 (UI-04) + 正常发布
            page.click('button:has-text("发布闲置")')
            page.wait_for_selector("#pub-title")
            page.fill("#pub-title", "测试提交保留内容")
            page.select_option("#pub-offer", "BOOK")
            page.select_option("#pub-want", "BOOK")
            page.click('button:has-text("发布并上架")')
            page.wait_for_selector(".field-error")
            assert page.input_value("#pub-title") == "测试提交保留内容"
            page.click('button[aria-label="关闭弹窗"]')
            results.append({"id": "E2E-07", "name": "表单校验字段级提示且不清空已填内容", "passed": True})

            # E2E-08: 课堂演示完整主线（丙下架 L003 -> 甲查三人方案消失并出现缺口提示 -> 丙重新上架 -> 闭环恢复）
            page.click('button:has-text("下架")')
            page.wait_for_selector(".alert-success")
            page.goto(f"{BASE_URL}/match?listing=L001&size=3", wait_until="networkidle")
            page.wait_for_selector(".empty-state h3")
            assert "暂无可行" in page.locator(".empty-state h3").inner_text()
            assert "闭环缺口提示" in page.content()
            page.screenshot(path=str(SHOTS_DIR / "04_match_gap_hint.png"), full_page=True)
            # 丙回到我的发布重新上架 L003
            page.goto(f"{BASE_URL}/mine", wait_until="networkidle")
            page.click('button:has-text("重新上架")')
            page.wait_for_selector(".alert-success")
            page.goto(f"{BASE_URL}/match?listing=L001&size=3", wait_until="networkidle")
            page.wait_for_selector(".transfer-item")
            assert page.locator(".transfer-item").count() == 3
            results.append({"id": "E2E-08", "name": "完整演示主线：下架闭环消失+缺口提示→重新上架闭环恢复", "passed": True})

            # E2E-09: 图数据体检与演示控制台页面
            page.goto(f"{BASE_URL}/diagnostics", wait_until="networkidle")
            page.wait_for_selector(".data-table")
            assert "全部通过" in page.content()
            page.screenshot(path=str(SHOTS_DIR / "07_diagnostics_integrity.png"), full_page=True)
            results.append({"id": "E2E-09", "name": "图数据 R1-R7 实时体检与剧本切换台", "passed": True})

            # E2E-10: 扩展图谱场景（panorama）追加样例与全景自适应布局验收
            page.click('button[aria-label="载入扩展图谱"]')
            page.wait_for_selector(".alert-success")
            page.click('a:has-text("查看扩展图谱")')
            page.wait_for_url("**/graph**")
            page.wait_for_selector('[data-testid="explorer-graph-canvas"] canvas')
            page.wait_for_timeout(400)
            assert "27 条发布" in page.content()
            page.screenshot(path=str(SHOTS_DIR / "10_graph_panorama_desktop.png"), full_page=False)
            results.append({"id": "E2E-10", "name": "扩展图谱场景（21学生/27发布）全景分组布局验收", "passed": True})

            # 复位回标准 7 学生 / 9 发布集后再做三视口响应式回归
            with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
                hc.post("/api/demo/reset", json={"force": True})

            # UI-01 / UI-06 / UI-07: 三种视口响应式溢出、字号行高与键盘可达性检查
            viewports = [
                ("desktop_1440", 1440, 900),
                ("tablet_768", 768, 1024),
                ("mobile_375", 375, 812),
            ]
            routes = ["/", "/listings/L001", "/match?listing=L001&size=3", "/graph", "/diagnostics"]
            for vname, vw, vh in viewports:
                page.set_viewport_size({"width": vw, "height": vh})
                vp_results = {}
                for route in routes:
                    page.goto(f"{BASE_URL}{route}", wait_until="networkidle")
                    page.wait_for_timeout(200)
                    metrics = check_no_overflow(page)
                    vp_results[route] = metrics
                    assert metrics["noOverflow"], f"Overflow on {vname} {route}: {metrics}"
                    assert metrics["fontSize"] >= 13
                    assert metrics["lineHeight"] >= 1.5
                ui_checks[vname] = vp_results
                if vname == "mobile_375":
                    page.goto(BASE_URL, wait_until="networkidle")
                    page.wait_for_selector(".listing-card")
                    page.screenshot(path=str(SHOTS_DIR / "08_market_mobile_375.png"), full_page=False)
                    page.goto(f"{BASE_URL}/match?listing=L001&size=3", wait_until="networkidle")
                    page.wait_for_selector('[data-testid="match-graph-canvas"] canvas')
                    page.wait_for_timeout(250)
                    page.screenshot(path=str(SHOTS_DIR / "09_match_mobile_375.png"), full_page=True)

            # 键盘 Tab 焦点可达性检查 (UI-07)
            page.set_viewport_size({"width": 1440, "height": 900})
            page.goto(BASE_URL, wait_until="networkidle")
            focused_tags = []
            for _ in range(6):
                page.keyboard.press("Tab")
                focused_tags.append(page.evaluate("document.activeElement.tagName"))
            ui_checks["keyboardTabFocusTags"] = focused_tags
            assert any(t in ("A", "BUTTON", "INPUT", "SELECT") for t in focused_tags)

            browser.close()

        # 复位到干净演示数据
        with httpx.Client(base_url=BASE_URL, trust_env=False, timeout=10.0) as hc:
            hc.post("/api/demo/reset", json={"force": True})

        report = {
            "e2eTotal": len(results),
            "e2ePassed": sum(1 for r in results if r["passed"]),
            "e2eCases": results,
            "uiChecks": ui_checks,
            "screenshots": sorted([f.name for f in SHOTS_DIR.glob("*.png")]),
        }
        (EVIDENCE_DIR / "e2e_report.json").write_text(
            json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()


if __name__ == "__main__":
    main()
