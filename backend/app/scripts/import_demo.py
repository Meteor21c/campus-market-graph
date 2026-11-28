"""演示数据幂等导入脚本。

用法：
    python -m app.scripts.import_demo            # 幂等导入（不重复创建，不覆盖用户修改）
    python -m app.scripts.import_demo --reset    # 显式清空后重新导入标准演示数据
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from app.core.config import get_settings
from app.core.lock import GraphLock
from app.repositories.graph_repo import GraphRepository
from app.services.import_service import ImportService


def main() -> int:
    parser = argparse.ArgumentParser(description="校园集市演示数据幂等导入工具")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="显式清空当前图数据库后重新导入演示数据（默认关闭）",
    )
    parser.add_argument(
        "--seed",
        type=Path,
        default=None,
        help="自定义演示数据 JSON 路径（默认使用 backend/data/demo_seed.json）",
    )
    args = parser.parse_args()

    settings = get_settings()
    repo = GraphRepository(settings)
    lock = GraphLock()
    try:
        service = ImportService(repo, lock)
        report = service.import_demo(reset=args.reset, seed_path=args.seed)
        print(json.dumps(report, ensure_ascii=False, indent=2))
        return 0
    finally:
        repo.close()


if __name__ == "__main__":
    sys.exit(main())
