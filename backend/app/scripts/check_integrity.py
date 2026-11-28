"""图数据完整性核查脚本：逐条验证 R1–R7 并在异常时以非零退出码告警。

用法：
    python -m app.scripts.check_integrity
"""

from __future__ import annotations

import json
import sys

from app.core.config import get_settings
from app.core.lock import GraphLock
from app.repositories.graph_repo import GraphRepository
from app.services.import_service import ImportService


def main() -> int:
    settings = get_settings()
    repo = GraphRepository(settings)
    lock = GraphLock()
    try:
        service = ImportService(repo, lock)
        report = service.check_integrity()
        print(json.dumps(report.model_dump(), ensure_ascii=False, indent=2))
        return 0 if report.ok else 1
    finally:
        repo.close()


if __name__ == "__main__":
    sys.exit(main())
