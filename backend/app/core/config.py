"""应用配置模块：统一从环境变量读取 Neo4j 连接、会话、CORS 与静态托管参数。"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env_static_dir() -> Path | None:
    raw = os.getenv("FRONTEND_DIST_DIR")
    return Path(raw) if raw else None


@dataclass(frozen=True)
class Settings:
    """运行期不可变配置，所有敏感信息通过环境变量注入，不写入代码仓库。"""

    app_name: str = "校园集市 API"
    app_env: str = field(default_factory=lambda: os.getenv("APP_ENV", "development"))
    neo4j_uri: str = field(default_factory=lambda: os.getenv("NEO4J_URI", "bolt://127.0.0.1:7687"))
    neo4j_user: str = field(default_factory=lambda: os.getenv("NEO4J_USER", "neo4j"))
    neo4j_password: str = field(default_factory=lambda: os.getenv("NEO4J_PASSWORD", "campus123456"))
    neo4j_database: str = field(default_factory=lambda: os.getenv("NEO4J_DATABASE", "neo4j"))
    neo4j_timeout_seconds: float = field(
        default_factory=lambda: float(os.getenv("NEO4J_TIMEOUT_SECONDS", "5.0"))
    )
    session_cookie_name: str = field(
        default_factory=lambda: os.getenv("SESSION_COOKIE_NAME", "cm_session")
    )
    session_ttl_hours: int = field(
        default_factory=lambda: int(os.getenv("SESSION_TTL_HOURS", "168"))
    )
    cookie_secure: bool = field(
        default_factory=lambda: os.getenv("COOKIE_SECURE", "false").lower() == "true"
    )
    cors_origins: tuple[str, ...] = field(
        default_factory=lambda: tuple(
            origin.strip()
            for origin in os.getenv(
                "CORS_ORIGINS",
                "http://localhost:5173,http://127.0.0.1:5173,http://localhost:8000,http://127.0.0.1:8000",
            ).split(",")
            if origin.strip()
        )
    )
    static_dir: Path | None = field(default_factory=_env_static_dir)

    @property
    def is_production(self) -> bool:
        return self.app_env.lower() == "production"


def get_settings() -> Settings:
    """按当前环境变量构造配置对象。"""
    return Settings()
