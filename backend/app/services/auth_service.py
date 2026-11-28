"""账户与会话服务（AuthService）。"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from neo4j import ManagedTransaction

from app.core.config import Settings
from app.core.errors import StateConflictError, UnauthenticatedError
from app.core.security import PasswordHasher, generate_session_token, normalize_student_no
from app.models.schemas import LoginRequest, RegisterRequest, StudentView
from app.repositories.graph_repo import GraphRepository


def utc_now_iso() -> str:
    return datetime.now(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


class AuthService:
    """负责学生注册、口令校验、服务端会话生命周期管理。"""

    def __init__(self, repo: GraphRepository, settings: Settings) -> None:
        self._repo = repo
        self._settings = settings

    def register(self, req: RegisterRequest) -> StudentView:
        student_no = normalize_student_no(req.studentNo)
        password_hash = PasswordHasher.hash_password(req.password)
        now = utc_now_iso()
        student_id = f"stu-{uuid.uuid4().hex[:8]}"

        def _tx(tx: ManagedTransaction) -> dict[str, object]:
            existing = self._repo.get_student_by_no(tx, student_no)
            if existing is not None:
                raise StateConflictError("该学号已注册，请直接登录或更换学号")
            return self._repo.create_student(
                tx,
                {
                    "id": student_id,
                    "studentNo": student_no,
                    "name": req.name.strip(),
                    "passwordHash": password_hash,
                    "createdAt": now,
                },
            )

        row = self._repo.execute_write(_tx)
        return StudentView(**row)  # type: ignore[arg-type]

    def login(self, req: LoginRequest) -> tuple[StudentView, str]:
        student_no = normalize_student_no(req.studentNo)

        def _tx(tx: ManagedTransaction) -> tuple[dict[str, object], str]:
            student = self._repo.get_student_by_no(tx, student_no)
            if student is None or not PasswordHasher.verify_password(
                req.password, str(student["passwordHash"])
            ):
                raise UnauthenticatedError("学号或口令错误")
            now_dt = datetime.now(UTC).replace(microsecond=0)
            expires_dt = now_dt + timedelta(hours=self._settings.session_ttl_hours)
            token = generate_session_token()
            self._repo.create_session(
                tx,
                token=token,
                student_id=str(student["id"]),
                created_at=now_dt.isoformat().replace("+00:00", "Z"),
                expires_at=expires_dt.isoformat().replace("+00:00", "Z"),
            )
            return (
                {
                    "id": student["id"],
                    "studentNo": student["studentNo"],
                    "name": student["name"],
                    "createdAt": student["createdAt"],
                },
                token,
            )

        student_row, token = self._repo.execute_write(_tx)
        return StudentView(**student_row), token  # type: ignore[arg-type]

    def logout(self, token: str | None) -> None:
        if not token:
            return

        def _tx(tx: ManagedTransaction) -> None:
            self._repo.delete_session(tx, token)

        self._repo.execute_write(_tx)

    def get_current_student(self, token: str | None) -> StudentView:
        if not token:
            raise UnauthenticatedError()
        now = utc_now_iso()

        def _tx(tx: ManagedTransaction) -> dict[str, object] | None:
            return self._repo.get_student_by_session(tx, token, now)

        student = self._repo.execute_read(_tx)
        if student is None:
            raise UnauthenticatedError()
        return StudentView(**student)  # type: ignore[arg-type]
