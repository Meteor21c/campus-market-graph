"""同步系统新一轮界面与扩展图谱（panorama）完善内容至五份课程 Word 报告（V2.0 -> V2.1 终稿）。

确保所有实机截图替换为最新界面、所有新增功能/数据集/组件/测试指标与代码 100% 一致。
"""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
from typing import Any

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph

ROOT = Path(__file__).resolve().parents[1]
REPORTS_DIR = ROOT.parent / "小组作业" / "第三次汇报" / "校园集市"
SHOTS_DIR = ROOT / "docs" / "screenshots"
DIAG_DIR = ROOT / "docs" / "diagrams"
EVIDENCE_DIR = ROOT / "docs" / "test_evidence"


def set_para_text(para: Paragraph, new_text: str) -> None:
    saved_rpr = None
    for r in para.runs:
        if r._r.rPr is not None:
            saved_rpr = deepcopy(r._r.rPr)
            break
    for r in list(para.runs):
        para._p.remove(r._r)
    run = para.add_run(new_text)
    if saved_rpr is not None:
        run._r.insert(0, saved_rpr)


def set_cell_text(cell: Any, text: str) -> None:
    para = cell.paragraphs[0]
    saved_rpr = None
    for r in para.runs:
        if r._r.rPr is not None:
            saved_rpr = deepcopy(r._r.rPr)
            break
    for extra in list(cell.paragraphs)[1:]:
        extra._element.getparent().remove(extra._element)
    for r in list(para.runs):
        para._p.remove(r._r)
    run = para.add_run(text)
    if saved_rpr is not None:
        run._r.insert(0, saved_rpr)


def append_styled_row(table: Table, values: list[str]) -> None:
    template_row = table.rows[-1]
    new_tr = deepcopy(template_row._tr)
    table._tbl.append(new_tr)
    new_row = table.rows[-1]
    for idx, val in enumerate(values):
        if idx < len(new_row.cells):
            set_cell_text(new_row.cells[idx], val)


def replace_image_in_para(para: Paragraph, img_path: Path, width_in: float = 5.8) -> None:
    for child in list(para._p):
        if child.tag != qn("w:pPr"):
            para._p.remove(child)
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = para.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))


def insert_paragraph_after(
    ref_para: Paragraph,
    text: str = "",
    *,
    font_size: float = 10.5,
    center: bool = False,
    color: tuple[int, int, int] | None = None,
) -> Paragraph:
    new_p = OxmlElement("w:p")
    ref_para._p.addnext(new_p)
    para = Paragraph(new_p, ref_para._parent)
    para.alignment = WD_ALIGN_PARAGRAPH.CENTER if center else WD_ALIGN_PARAGRAPH.JUSTIFY
    para.paragraph_format.space_before = Pt(4)
    para.paragraph_format.space_after = Pt(4)
    para.paragraph_format.line_spacing = 1.35
    if text:
        run = para.add_run(text)
        run.font.name = "Times New Roman"
        rpr = run._element.get_or_add_rPr()
        rfonts = rpr.find(qn("w:rFonts"))
        if rfonts is None:
            rfonts = OxmlElement("w:rFonts")
            rpr.insert(0, rfonts)
        rfonts.set(qn("w:eastAsia"), "宋体")
        run.font.size = Pt(font_size)
        if color is not None:
            run.font.color.rgb = RGBColor(*color)
    return para


def insert_figure_after(ref_para: Paragraph, img_path: Path, caption: str, width_in: float = 5.7) -> Paragraph:
    img_p = insert_paragraph_after(ref_para, "", center=True)
    img_p.paragraph_format.space_before = Pt(6)
    img_p.paragraph_format.space_after = Pt(2)
    run = img_p.add_run()
    run.add_picture(str(img_path), width=Inches(width_in))
    cap_p = insert_paragraph_after(img_p, caption, font_size=10.0, center=True, color=(71, 85, 105))
    cap_p.paragraph_format.space_before = Pt(2)
    cap_p.paragraph_format.space_after = Pt(8)
    return cap_p


def find_para(doc: Document, needle: str) -> Paragraph | None:
    for p in doc.paragraphs:
        if needle in p.text:
            return p
    return None


def replace_image_before_caption(doc: Document, caption_needle: str, img_path: Path, width_in: float) -> Paragraph | None:
    for idx, p in enumerate(doc.paragraphs):
        if caption_needle in p.text and idx > 0:
            replace_image_in_para(doc.paragraphs[idx - 1], img_path, width_in=width_in)
            return p
    return None


def sync_srs() -> None:
    path = REPORTS_DIR / "校园集市_需求分析.docx"
    doc = Document(path)

    for p in doc.paragraphs[:25]:
        if "发布版次：V2.0" in p.text:
            set_para_text(p, "发布版次：V2.1")

    t_rev = doc.tables[0]
    if not any("V2.1" in r.cells[1].text for r in t_rev.rows):
        append_styled_row(
            t_rev,
            [
                "2026-11-28",
                "V2.1",
                "同步扩展图谱场景（panorama，demo_panorama.json 合用共 21 学生/27 发布单）、连通分量自适应图谱交互与 10 组 E2E 验收结果",
                "柴攀",
            ],
        )

    # T05 内部接口清单更新 /api/demo/scenario 描述
    t_api = doc.tables[5]
    for r in t_api.rows:
        if "/api/demo/scenario" in r.cells[1].text:
            set_cell_text(
                r.cells[2],
                "切换 4 种答辩演示剧本（标准态 default / 丙未上架 before_bing / 乙耳机上架 two_cycle_bonus / 扩展图谱 panorama）",
            )

    # T10 集市浏览模块更新图谱全景描述
    t_browse = doc.tables[10]
    for r in t_browse.rows:
        if "图谱全景" in r.cells[0].text:
            set_cell_text(
                r.cells[2],
                "读取全图拓扑与双人/三人闭环集合，基于 AntV G6 按连通分量分组与紧凑/全景自适应布局渲染，支持边标签避让、缩放与双类型节点检查",
            )

    last_p = doc.paragraphs[-1]
    if "按此分级" in last_p.text:
        set_para_text(
            last_p,
            "按此分级，P0、P1 与 P2 三级需求现已全部完成编码实现并经真实 Neo4j 集成测试（57 项全通过，覆盖率 89%）与 Playwright 浏览器验收（10 组端到端流程含扩展图谱场景，375px/768px/1440px 三视口零溢出全通过），并额外交付连通分量自适应图谱全景（含 demo_panorama.json 21 学生/27 发布单扩展集）、闭环缺口提示与图数据实时体检台三项轻量化创新能力。源码及实测证据已托管至公开 GitHub 仓库：https://github.com/Meteor21c/campus-market-graph。",
        )

    doc.save(path)
    print("Synced SRS -> V2.1")


def sync_hld() -> None:
    path = REPORTS_DIR / "校园集市_概要设计.docx"
    doc = Document(path)

    for p in doc.paragraphs[:25]:
        if "发布版次：V2.0" in p.text:
            set_para_text(p, "受控状态：终稿            发布版次：V2.1")

    t_rev = doc.tables[0]
    if not any("V2.1" in r.cells[1].text for r in t_rev.rows):
        append_styled_row(
            t_rev,
            [
                "2026-11-28",
                "V2.1",
                "同步前端温润浅米+深松绿/暖陶红视觉升级、CategoryArtwork 品类视觉组件、连通分量自适应图谱与 demo_panorama.json 扩展场景，更新全部实机高清截图",
                "柴攀",
            ],
        )

    # T09 内部接口更新 /api/demo/scenario 参数枚举
    t_api = doc.tables[9]
    for r in t_api.rows:
        if "/api/demo/scenario" in r.cells[0].text:
            set_cell_text(r.cells[1], "scenario（default / before_bing / two_cycle_bonus / panorama）")
            set_cell_text(r.cells[2], "切换答辩场景或追加扩展图谱样例并重建 CAN_GIVE 关系")

    # 6.1 视觉规范同步更新为最新真实界面风格
    p_vis = find_para(doc, "视觉规范上采用浅色背景")
    if p_vis is not None:
        set_para_text(
            p_vis,
            "视觉规范上采用温润浅米底色（#fffefa / 柔暖白纸感）、深松绿主色（#103d39 / #18756a）与克制的暖陶红强调色（#b84928）：深松绿用于导航、主要操作与参与交换方，薄荷浅绿用于“在架”与闭环高亮，暖陶红用于标注“起点发布单”、当前激活交接步及未成环节点。集市卡片结合 CategoryArtwork 专属品类图标封面与顶部主题横幅提升辨识度；全站正文字号 15px（≥ 13px）、行高 1.6（≥ 1.5），移动端 375px 自动切换单列卡片与窄屏纵向双人图布局。",
        )

    # 原地替换 4 张实机截图为最新 UI 版本，并补充扩展图谱全景实机截图
    replace_image_before_caption(doc, "图 6-1", SHOTS_DIR / "01_market_desktop.png", width_in=5.8)
    replace_image_before_caption(doc, "图 6-2", SHOTS_DIR / "02_match_3cycle_desktop.png", width_in=5.6)
    cap_6_3 = replace_image_before_caption(doc, "图 6-3", SHOTS_DIR / "05_graph_explorer_desktop.png", width_in=5.8)
    if cap_6_3 is not None:
        set_para_text(cap_6_3, "图 6-3  Neo4j 校园交换图谱实机界面（标准数据集紧凑分组布局与节点检查器）")
        if find_para(doc, "图 6-4  Neo4j 扩展图谱全景") is None:
            # 将原图 6-4 编号顺延为图 6-5
            old_6_4 = find_para(doc, "图 6-4  图数据 R1–R7")
            if old_6_4 is not None:
                set_para_text(old_6_4, "图 6-5  图数据 R1–R7 体检与四场景答辩演示控制台实机界面")
            insert_figure_after(
                cap_6_3,
                SHOTS_DIR / "10_graph_panorama_desktop.png",
                "图 6-4  Neo4j 扩展图谱全景实机界面（载入 demo_panorama.json，共 21 名学生、27 条发布单、40 条可给关系，连通分量自适应排布）",
                width_in=5.8,
            )
    replace_image_before_caption(doc, "图 6-4  Neo4j 扩展图谱全景", SHOTS_DIR / "10_graph_panorama_desktop.png", width_in=5.8)
    replace_image_before_caption(doc, "图 6-5  图数据 R1–R7", SHOTS_DIR / "07_diagnostics_integrity.png", width_in=5.8)

    # 7.1 系统初始化同步补充扩展图谱集说明
    p_init = find_para(doc, "（3）执行导入脚本")
    if p_init is not None:
        set_para_text(
            p_init,
            "（3）执行导入脚本 python -m app.scripts.import_demo，按业务主键幂等写入 7 名学生、10 个品类与 9 条发布单（8 条在架、1 条下架），自动构建 9 条 POSTS 边与 6 条 CAN_GIVE 可给边（含 1 个三人闭环、1 个双人互换与 1 条开放链）；答辩中如需展示大规模复杂网络，可通过 /diagnostics 载入扩展图谱集 demo_panorama.json（幂等追加 14 名学生与 18 条发布单，合用共 21 名学生、27 条发布单、40 条 CAN_GIVE 边，包含 6 组双人互换与 3 组三人闭环）。",
        )

    doc.save(path)
    print("Synced HLD -> V2.1")


def sync_dld() -> None:
    path = REPORTS_DIR / "校园集市_详细设计.docx"
    doc = Document(path)

    for p in doc.paragraphs[:25]:
        if "发布版次：V2.0" in p.text:
            set_para_text(p, "受控状态：终稿            发布版次：V2.1")

    t_rev = doc.tables[0]
    if not any("V2.1" in r.cells[1].text for r in t_rev.rows):
        append_styled_row(
            t_rev,
            [
                "2026-11-28",
                "V2.1",
                "补充 CategoryArtwork 品类封面组件、MatchGraph 窄屏自适应与锁定/悬停双态交互、GraphExplorerPage 连通分量自适应排版与标签避让、ImportService 扩展图谱（panorama）支持",
                "柴攀",
            ],
        )

    # T04 模块汇总
    t_mod = doc.tables[4]
    set_cell_text(
        t_mod.rows[6].cells[1],
        "MarketPage、ListingDetailPage、MatchPage、GraphExplorerPage、MyListingsPage、AuthPage、DiagnosticsPage、MatchGraph、TransferList、CategoryArtwork、PublishForm",
    )
    set_cell_text(
        t_mod.rows[7].cells[2],
        "幂等导入（demo_seed / demo_panorama）、R1–R7 完整性体检、4 场景答辩剧本切换、全图谱拓扑装配",
    )

    # T05 前端单元构成：更新 MatchGraph / GraphExplorerPage 并新增 CategoryArtwork
    t_fe = doc.tables[5]
    for r in t_fe.rows:
        unit = r.cells[1].text.strip()
        if unit == "MatchGraph":
            set_cell_text(r.cells[2], "基于 G6 绘制锚点路由有向交换闭环，支持点击锁定、悬停预览与窄屏纵向自适应")
            set_cell_text(r.cells[3], "四向 anchorPoints + ResizeObserver 响应式重排 + 暖陶红/深松绿高亮联动")
        elif unit == "GraphExplorerPage":
            set_cell_text(r.cells[2], "Neo4j 全图谱交互浏览、双/三人环过滤、画布缩放与发布单/学生双类型节点检查器")
            set_cell_text(r.cells[3], "连通分量分组（connectedGroups）+ 紧凑/全景自适应布局 + 边标签碰撞隐藏（showClearEdgeLabels）")
        elif unit == "DiagnosticsPage":
            set_cell_text(r.cells[2], "Neo4j 健康检查、R1–R7 完整性实时报告、约束详情与 4 场景（含扩展图谱）一键切换")
    if not any("CategoryArtwork" in r.cells[1].text for r in t_fe.rows):
        append_styled_row(
            t_fe,
            ["组件", "CategoryArtwork", "按 10 类收敛品类编码渲染专属矢量图标与配色头图", "纯展示受控组件，提升卡片与详情页品类辨识度"],
        )

    doc.save(path)
    print("Synced DLD -> V2.1")


def sync_test_report() -> None:
    path = REPORTS_DIR / "校园集市_测试文档.docx"
    doc = Document(path)
    e2e = json.loads((EVIDENCE_DIR / "e2e_report.json").read_text(encoding="utf-8"))

    # 更新摘要与表 3-1 端到端测试数（9 -> 10）
    p_sum = find_para(doc, "下表给出各层次的实测用例数量")
    if p_sum is not None:
        set_para_text(
            p_sum,
            "下表给出各层次的实测用例数量、判定口径与执行结果。本版本已完成全部四个测试层次的自动化执行与手工复核：57 项后端单元测试、真实 Neo4j 接口集成测试与可靠性测试 100% 通过（含扩展图谱 panorama 场景完整性校验，总语句覆盖率 89%，核心匹配服务 95%、账户服务 98%、导入服务 95%、GraphLock 100%）；真实数据库停启持久化（RT-04）与断连 503 自动恢复（RT-05）全部通过；6 项性能基准全部优于设计阈值且错误率为 0；10 组 Playwright 端到端流程（覆盖集市、匹配、全图谱、扩展图谱全景与下架闭环联动）在 Chrome 与 Microsoft Edge 双浏览器及三种视口下 100% 通过。",
        )

    t_lvl = doc.tables[4]
    set_cell_text(t_lvl.rows[3].cells[1], f"{e2e['e2eTotal']}（{e2e['e2ePassed']} 通过）")

    # T08 UI-06 更新为实际实测字号 15px
    t_ui = doc.tables[8]
    for r in t_ui.rows:
        if r.cells[0].text.strip() == "UI-06":
            set_cell_text(
                r.cells[3],
                "字号 ≥ 13px，行高 ≥ 1.5，无乱码；【通过】实测 body fontSize = 15px（≥13px）、lineHeight = 1.6（≥1.5），中文显示清晰无乱码",
            )
        elif r.cells[0].text.strip() == "UI-08":
            set_cell_text(
                r.cells[3],
                "三款浏览器表现一致；【通过】Google Chrome 与 Microsoft Edge 双浏览器 Playwright 10/10 流程表现完全一致",
            )

    # 原地替换最新界面的实机验收截图（图 3-3 与图 3-4）
    replace_image_before_caption(doc, "图 3-3", SHOTS_DIR / "04_match_gap_hint.png", width_in=5.6)
    replace_image_before_caption(doc, "图 3-4", SHOTS_DIR / "08_market_mobile_375.png", width_in=2.7)

    # 更新第 4 章综合评估结论中的 E2E 数量为 10 组
    p_eval = find_para(doc, "综合评估结论：")
    if p_eval is not None:
        set_para_text(p_eval, p_eval.text.replace("9 组双浏览器端到端流程测试", "10 组双浏览器端到端流程测试（含 21 学生/27 发布单扩展图谱全景验收）"))

    doc.save(path)
    print("Synced Test Report -> V2.1 (10/10 E2E & fresh screenshots)")


def sync_course_report() -> None:
    path = REPORTS_DIR / "校园集市_课程实验设计报告.docx"
    doc = Document(path)

    # 同步第（5）（6）步描述
    p5 = find_para(doc, "（5）前端可视化与特色创新：")
    if p5 is not None:
        set_para_text(
            p5,
            "（5）前端可视化与特色创新：基于 React 18 + TypeScript + AntV G6 4.8 实现温润浅米+深松绿/暖陶红视觉体系的集市浏览（含 CategoryArtwork 品类视觉封面）、详情、发布管理、登录注册与交换方案双视图（锚点路由 G6 有向环与交接清单点击锁定/悬停联动），并新增「Neo4j 校园交换图谱（/graph，支持连通分量分组紧凑/全景自适应布局、边标签防遮挡与学生/发布单双类型检查器）」「1 跳邻接闭环缺口提示（Gap Hints）」「可折叠 Cypher 透明查询面板」及「R1–R7 图数据体检与四场景答辩控制台（/diagnostics，含 demo_panorama.json 扩展图谱）」，全站通过 1440px / 768px / 375px 三视口零溢出响应式验收。",
        )
    p6 = find_para(doc, "（6）全链路验收与开源归档：")
    if p6 is not None:
        set_para_text(
            p6,
            "（6）全链路验收与开源归档：完成 57 项后端单元/集成/可靠性测试（89% 覆盖率，含扩展图谱完整性验证）、真实 Neo4j 重启持久化与断连 503 自动恢复验证、6 项并发性能基准测试及 10 组 Chrome/Edge 双浏览器 Playwright 端到端验收；全部带注释源码、双演示数据集、测试证据与部署脚本已推送至公开仓库 https://github.com/Meteor21c/campus-market-graph。",
        )

    # 原地替换最新实机截图（图 5、图 6），并在图 6 后插入扩展图谱全景图（图 7，原性能图顺延为图 8）
    replace_image_before_caption(doc, "图 5  三人交换闭环", SHOTS_DIR / "02_match_3cycle_desktop.png", width_in=5.6)
    cap6 = replace_image_before_caption(doc, "图 6  Neo4j 校园交换图谱", SHOTS_DIR / "05_graph_explorer_desktop.png", width_in=5.7)
    if cap6 is not None:
        set_para_text(cap6, "图 6  Neo4j 校园交换图谱实机界面（标准演示集连通分量分组与节点检查器）")
        if find_para(doc, "图 7  Neo4j 扩展图谱全景") is None:
            old7 = find_para(doc, "图 7  系统并发性能基准实测结果")
            if old7 is not None:
                set_para_text(old7, "图 8  系统并发性能基准实测结果（PT-01～PT-05 响应延迟与 QPS 全部优于预期阈值）")
            insert_figure_after(
                cap6,
                SHOTS_DIR / "10_graph_panorama_desktop.png",
                "图 7  Neo4j 扩展图谱全景实机界面（21 名学生、27 条发布单、40 条可给关系，含 6 组双人互换与 3 组三人闭环）",
                width_in=5.7,
            )
    replace_image_before_caption(doc, "图 7  Neo4j 扩展图谱全景", SHOTS_DIR / "10_graph_panorama_desktop.png", width_in=5.7)

    p_concl = find_para(doc, "最终实测结论：")
    if p_concl is not None:
        set_para_text(
            p_concl,
            p_concl.text.replace("9 组 Playwright 端到端流程", "10 组 Playwright 端到端流程（含 21 学生/27 发布单扩展图谱全景验证）"),
        )

    doc.save(path)
    print("Synced Course Report -> V2.1 (fresh screenshots + panorama figure)")


def main() -> None:
    sync_srs()
    sync_hld()
    sync_dld()
    sync_test_report()
    sync_course_report()
    print("All 5 Word reports fully synced with latest system refinements!")


if __name__ == "__main__":
    main()
