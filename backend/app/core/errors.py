"""统一业务异常与 HTTP 错误码映射，严格对齐需求分析表 3-9 与概要设计表 8-1。"""

from __future__ import annotations

from typing import Any


class AppError(Exception):
    """统一业务异常基类，响应体固定为 {code, message, detail}。"""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        detail: Any = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.detail = detail


class BadRequestError(AppError):
    def __init__(self, message: str = "请求格式错误", detail: Any = None) -> None:
        super().__init__(400, "BAD_REQUEST", message, detail)


class UnauthenticatedError(AppError):
    def __init__(self, message: str = "登录状态已失效，请重新登录", detail: Any = None) -> None:
        super().__init__(401, "UNAUTHENTICATED", message, detail)


class ForbiddenError(AppError):
    def __init__(self, message: str = "只能修改自己发布的内容", detail: Any = None) -> None:
        super().__init__(403, "FORBIDDEN", message, detail)


class NotFoundError(AppError):
    def __init__(self, message: str = "请求的资源不存在", detail: Any = None) -> None:
        super().__init__(404, "NOT_FOUND", message, detail)


class StateConflictError(AppError):
    def __init__(self, message: str = "当前状态不允许该操作", detail: Any = None) -> None:
        super().__init__(409, "STATE_CONFLICT", message, detail)


class ValidationAppError(AppError):
    def __init__(self, message: str = "请检查填写内容", detail: Any = None) -> None:
        super().__init__(422, "VALIDATION_ERROR", message, detail)


class GraphUnavailableError(AppError):
    def __init__(self, message: str = "服务繁忙，请稍后重试", detail: Any = None) -> None:
        super().__init__(503, "GRAPH_UNAVAILABLE", message, detail)
