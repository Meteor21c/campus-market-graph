"""安全与口令哈希模块：基于 PBKDF2-HMAC-SHA256 的加盐口令哈希与会话令牌生成。"""

from __future__ import annotations

import hashlib
import hmac
import secrets


class PasswordHasher:
    """无外部编译依赖的安全口令哈希器（PBKDF2-HMAC-SHA256）。"""

    ALGORITHM = "pbkdf2_sha256"
    ITERATIONS = 120_000
    SALT_BYTES = 16

    @classmethod
    def hash_password(cls, raw_password: str) -> str:
        salt = secrets.token_hex(cls.SALT_BYTES)
        digest = hashlib.pbkdf2_hmac(
            "sha256",
            raw_password.encode("utf-8"),
            bytes.fromhex(salt),
            cls.ITERATIONS,
        ).hex()
        return f"{cls.ALGORITHM}${cls.ITERATIONS}${salt}${digest}"

    @classmethod
    def verify_password(cls, raw_password: str, stored_hash: str) -> bool:
        try:
            algorithm, iter_str, salt, expected = stored_hash.split("$", 3)
            if algorithm != cls.ALGORITHM:
                return False
            iterations = int(iter_str)
            actual = hashlib.pbkdf2_hmac(
                "sha256",
                raw_password.encode("utf-8"),
                bytes.fromhex(salt),
                iterations,
            ).hex()
            return hmac.compare_digest(actual, expected)
        except (ValueError, TypeError):
            return False


def generate_session_token() -> str:
    """生成高熵随机服务端会话标识（存放于 HttpOnly Cookie）。"""
    return secrets.token_urlsafe(32)


def normalize_student_no(student_no: str) -> str:
    """学号规范化：去除首尾空白并统一为小写，避免同号异写重复注册。"""
    return student_no.strip().lower()
