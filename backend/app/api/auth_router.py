"""账户与会话路由（auth_router）。"""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request, Response, status

from app.api.deps import get_app_settings, get_auth_service, get_current_student
from app.core.config import Settings
from app.models.schemas import LoginRequest, RegisterRequest, StudentView
from app.services.auth_service import AuthService

router = APIRouter(prefix="/api/auth", tags=["账户与会话"])


@router.post("/register", response_model=StudentView, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    auth_service: AuthService = Depends(get_auth_service),
) -> StudentView:
    return auth_service.register(payload)


@router.post("/login", response_model=StudentView)
def login(
    payload: LoginRequest,
    response: Response,
    settings: Settings = Depends(get_app_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> StudentView:
    student, token = auth_service.login(payload)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )
    return student


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request,
    response: Response,
    settings: Settings = Depends(get_app_settings),
    auth_service: AuthService = Depends(get_auth_service),
) -> Response:
    token = request.cookies.get(settings.session_cookie_name)
    auth_service.logout(token)
    response.delete_cookie(key=settings.session_cookie_name, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=StudentView)
def me(current_student: StudentView = Depends(get_current_student)) -> StudentView:
    return current_student
