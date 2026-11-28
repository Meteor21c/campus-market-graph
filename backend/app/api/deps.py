"""FastAPI 依赖注入定义：容器实例、服务装配与当前会话学生解析。"""

from __future__ import annotations

from fastapi import Depends, Request

from app.core.config import Settings
from app.core.lock import GraphLock
from app.models.schemas import StudentView
from app.repositories.graph_repo import GraphRepository
from app.services.auth_service import AuthService
from app.services.import_service import ImportService
from app.services.listing_service import ListingService
from app.services.match_service import MatchService


def get_app_settings(request: Request) -> Settings:
    return request.app.state.settings  # type: ignore[no-any-return]


def get_repo(request: Request) -> GraphRepository:
    return request.app.state.repo  # type: ignore[no-any-return]


def get_lock(request: Request) -> GraphLock:
    return request.app.state.lock  # type: ignore[no-any-return]


def get_auth_service(
    repo: GraphRepository = Depends(get_repo),
    settings: Settings = Depends(get_app_settings),
) -> AuthService:
    return AuthService(repo, settings)


def get_listing_service(
    repo: GraphRepository = Depends(get_repo),
    lock: GraphLock = Depends(get_lock),
) -> ListingService:
    return ListingService(repo, lock)


def get_match_service(
    repo: GraphRepository = Depends(get_repo),
    lock: GraphLock = Depends(get_lock),
) -> MatchService:
    return MatchService(repo, lock)


def get_import_service(
    repo: GraphRepository = Depends(get_repo),
    lock: GraphLock = Depends(get_lock),
) -> ImportService:
    return ImportService(repo, lock)


def get_current_student(
    request: Request,
    settings: Settings = Depends(get_app_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> StudentView:
    token = request.cookies.get(settings.session_cookie_name)
    return auth_service.get_current_student(token)
