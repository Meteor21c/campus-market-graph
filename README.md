# 校园集市（Campus Market）—— 基于 Neo4j 图数据库的校园闲置物品交换系统

电子科技大学《数据库新技术实验》（课程编号 16，任课教师：牛新征）小组课程实验项目。

## 项目简介

**校园集市** 是一套面向高校校园的闲置物品“以物换物”交换匹配系统。学生通过一条发布单声明自己愿意拿出的闲置（提供品类 `offerCategory`）与希望换回的物品（期望品类 `wantCategory`），后端将其存入 **Neo4j 图数据库**，并按品类匹配条件建立有向边 `(:Listing)-[:CAN_GIVE]->(:Listing)`。一次可行的双人直接互换或三人多方交换，在图模型中直接等价于长度为 2 或 3 的有向闭环。

### 核心功能与亮点

1. **账户与会话**：学号唯一性校验、PBKDF2-HMAC-SHA256 加盐口令哈希、服务端 `Session` 节点 + `HttpOnly / SameSite=Lax` Cookie 鉴权。
2. **发布管理与单事务一致性**：发布单创建、编辑与上下架均在写优先读写锁 `GraphLock` 与单个 Neo4j 写事务内完成节点更新与 `CAN_GIVE` 关系重建，异常自动回滚，杜绝“下架幽灵边”与“遗漏边”。
3. **集市浏览**：支持按提供品类、期望品类筛选，关键词检索（参数化 Cypher 防注入）、白名单排序（`new` / `title`）与边界受控分页。
4. **双人 / 三人闭环匹配与可视化**：
   - 使用参数化 Cypher `MATCH p = (a:Listing {id: $listingId})-[:CAN_GIVE*2..3]->(a)` 实时检索闭环；
   - 自动校验全部在架、参与者互异，并通过“环内最小编号旋转规范化”对等价环去重（同时保留不同交付方向）；
   - 前端基于 **AntV G6 4.8** 渲染交互式有向闭环图，并与右侧逐步交接清单双向悬停高亮联动。
5. **课程报告特色小创新**：
   - **Neo4j 全图谱交互浏览器（`/graph`）**：基于连通分量分组与紧凑/全景自适应布局可视化全部学生、发布单与 `CAN_GIVE` 网络，支持边标签防遮挡避让、画布缩放、双/三人环过滤及学生/发布单双类型节点检查器；
   - **闭环缺口提示（Gap Hints）**：当某物品暂无闭环时，沿图 1 跳邻接链自动提示“还差哪一条互补发布单即可形成闭环”，并支持一键预填发布；
   - **Cypher 透明查询面板 & R1–R7 图数据体检台（`/diagnostics`）**：实时展示执行的 Cypher、毫秒级耗时与七项完整性核查结果，支持一键切换 4 种答辩演示剧本（含 `demo_panorama.json` 21 学生/27 发布单扩展图谱）。

## 技术栈

| 层次 | 技术选型 |
| --- | --- |
| 图数据库 | Neo4j Community（Bolt 7687 / HTTP 7474） |
| 后端应用 | Python 3.11+、FastAPI、Uvicorn、Pydantic v2、neo4j-python-driver |
| 前端展示 | React 18、TypeScript 5、Vite 5、React Router 6、AntV G6 4.8 |
| 质量与测试 | pytest、pytest-cov、httpx、Playwright、ruff、mypy |
| 部署编排 | Docker Compose v2 / 本地 Neo4j + Uvicorn 单机运行 |

## 目录结构

```text
campus-market/
├── database/
│   └── schema.cypher              # Neo4j 唯一约束与索引（幂等脚本）
├── backend/
│   ├── app/
│   │   ├── api/                   # FastAPI 路由与依赖注入
│   │   ├── core/                  # 配置、GraphLock 读写锁、口令哈希、统一异常
│   │   ├── models/                # Pydantic v2 请求与响应视图模型
│   │   ├── repositories/          # GraphRepository（集中管理全部参数化 Cypher）
│   │   ├── services/              # AuthService / ListingService / MatchService / ImportService
│   │   ├── scripts/               # import_demo.py（幂等导入）与 check_integrity.py（R1-R7 体检）
│   │   └── main.py                # 应用入口、中间件与可选静态前端托管
│   ├── data/
│   │   ├── demo_seed.json         # 标准演示数据集（10 品类 / 7 学生 / 9 发布单）
│   │   └── demo_panorama.json     # 扩展图谱数据集（追加 14 学生 / 18 发布单，合用共 21 人 / 27 单）
│   ├── tests/                     # 单元测试、真实 Neo4j 集成测试、可靠性与并发测试
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/                   # 统一 fetch 客户端与错误归一
│   │   ├── assets/                # 集市首页主题封面图（campus-swap.webp）
│   │   ├── components/            # Layout / ListingCard / CategoryArtwork / MatchGraph(G6) / TransferList / PublishForm
│   │   ├── pages/                 # Market / ListingDetail / Match / GraphExplorer / MyListings / Auth / Diagnostics
│   │   └── context/               # 会话状态上下文
│   ├── nginx.conf
│   └── Dockerfile
├── scripts/                       # 持久化与 503 验证、性能压测、Playwright E2E 与截图脚本
├── docs/                          # 安装使用说明、实测证据与页面截图
└── docker-compose.yml
```

## 快速启动

详细安装与演示步骤请参见 [docs/安装与使用说明.md](docs/安装与使用说明.md)。

### 方式一：本地运行（推荐开发与课堂演示）

```bash
# 1. 启动本地 Neo4j（默认密码建议设为 campus123456）
neo4j start

# 2. 初始化约束并幂等导入标准演示数据（10 品类 / 7 学生 / 9 发布单）
cd backend
pip install -r requirements.txt
python -m app.scripts.import_demo --reset
python -m app.scripts.check_integrity

# 3. 构建前端并由后端同源托管（或另开终端运行 pnpm dev）
cd ../frontend
pnpm install
pnpm run build

# 4. 启动服务并访问 http://127.0.0.1:8000
cd ../backend
FRONTEND_DIST_DIR=../frontend/dist uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 方式二：Docker Compose 单机编排

```bash
docker compose up -d --build
# 访问 http://localhost:8080
```

## 演示账号与标准剧本

默认演示口令均为 `password123`：

| 学号 | 姓名 | 持有发布单 | 演示角色 |
| --- | --- | --- | --- |
| `20260101` | 甲同学（林晨） | `L001` 卡西欧计算器（学习用品→电子设备）、`L008` 折叠小书桌 | 三人闭环起点 |
| `20260102` | 乙同学（陈宇） | `L002` 双频路由器（电子设备→图书教材）、`L009` 降噪耳机（下架） | 三人闭环中转 & 下架联动 |
| `20260103` | 丙同学（周宁） | `L003` 教材套装（图书教材→学习用品） | 闭合三人环的关键节点 |
| `20260104` | 丁同学（苏晴） | `L004` 机械键盘（数码配件→生活用品） | 双人直接互换 |
| `20260105` | 戊同学（赵明） | `L005` 护眼台灯（生活用品→数码配件） | 双人直接互换 |
| `20260106` | 己同学（吴昊） | `L006` 羽毛球拍（文体用品→服饰箱包） | 开放单向链（触发缺口提示） |
| `20260107` | 庚同学（郑雪） | `L007` 螺丝刀套装（工具五金→文体用品） | 开放单向链 |

## 自动化测试

```bash
cd backend
pytest -v --cov=app --cov-report=term-missing
ruff check app tests
mypy app
```

### 实测验收结果摘要

| 验证维度 | 覆盖范围 | 实测结果 | 证据文件 |
| --- | --- | --- | --- |
| 单元测试 & 集成/可靠性测试 | 28 单测 + 25 组接口集成 + 4 组并发/回滚 | **57/57 通过，语句覆盖率 89%** | [pytest_report.txt](docs/test_evidence/pytest_report.txt) |
| Neo4j 持久化 & 断连恢复 | RT-04 重启计数校验 / RT-05 停库 503 自动恢复 | **全部通过（恢复 1.65s）** | [persistence_and_503.json](docs/test_evidence/persistence_and_503.json) |
| 图数据完整性 | R1–R7 规则核查 + 5 项全局唯一约束 | **异常计数全为 0** | [graph_integrity.json](docs/test_evidence/graph_integrity.json) |
| 并发性能压测 | PT-01～PT-06（最高 509 单 / 14,031 边） | **列表/双人/三人 P95 ≈ 103–105ms，0% 错** | [perf_benchmark.json](docs/test_evidence/perf_benchmark.json) |
| 浏览器端到端 & 响应式 | 10 组 Playwright 流程（含扩展图谱，Chrome & Edge，1440/768/375px） | **10/10 通过，零横向溢出** | [e2e_report.json](docs/test_evidence/e2e_report.json) |

## 系统实机截图

### 集市浏览与实时图指标
![集市列表](docs/screenshots/01_market_desktop.png)

### 三人交换闭环（AntV G6 有向环 + 交接清单双向高亮 + Cypher 参数化透视）
![三人交换闭环](docs/screenshots/02_match_3cycle_desktop.png)

### Neo4j 校园交换图谱（标准集紧凑分组视图）
![标准图谱](docs/screenshots/05_graph_explorer_desktop.png)

### Neo4j 扩展图谱全景（21 学生 / 27 发布单 / 40 条可给关系）
![扩展图谱全景](docs/screenshots/10_graph_panorama_desktop.png)

### 图数据 R1–R7 实时体检与答辩演示剧本控制台
![图数据体检](docs/screenshots/07_diagnostics_integrity.png)

### 并发性能基准实测对比
![性能基准](docs/diagrams/fig_perf_benchmark.png)

