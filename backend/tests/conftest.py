"""pytest 共享夹具：提供连接真实 Neo4j 的 TestClient 与标准演示数据复位能力。"""

from __future__ import annotations

from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.main import create_app
from app.services.import_service import ImportService


@pytest.fixture()
def client() -> Generator[TestClient, None, None]:
    """创建隔离的 FastAPI TestClient，并在测试前将 Neo4j 复位至标准演示数据状态。"""
    app = create_app(get_settings())
    with TestClient(app) as tc:
        importer = ImportService(app.state.repo, app.state.lock)
        importer.import_demo(reset=True)
        yield tc
