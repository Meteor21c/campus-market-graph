"""图数据读写锁（GraphLock）：写优先读写锁，保证边重建与闭环查询互斥。"""

from __future__ import annotations

import threading
from collections.abc import Generator
from contextlib import contextmanager


class GraphLock:
    """进程内写优先读写锁。

    - 读锁共享：多个交换匹配查询或图谱浏览可并发执行；
    - 写锁独占：发布创建、编辑、上下架与演示数据重置串行执行；
    - 写优先：存在等待中的写者时阻止新读者进入，避免写操作饥饿。
    """

    def __init__(self) -> None:
        self._cond = threading.Condition()
        self._readers = 0
        self._writer = False
        self._waiting_writers = 0

    def acquire_read(self) -> None:
        with self._cond:
            while self._writer or self._waiting_writers > 0:
                self._cond.wait()
            self._readers += 1

    def release_read(self) -> None:
        with self._cond:
            self._readers -= 1
            if self._readers == 0:
                self._cond.notify_all()

    def acquire_write(self) -> None:
        with self._cond:
            self._waiting_writers += 1
            try:
                while self._writer or self._readers > 0:
                    self._cond.wait()
                self._writer = True
            finally:
                self._waiting_writers -= 1

    def release_write(self) -> None:
        with self._cond:
            self._writer = False
            self._cond.notify_all()

    @contextmanager
    def read_lock(self) -> Generator[None, None, None]:
        """读锁上下文管理器，保证异常退出时也能可靠释放锁。"""
        self.acquire_read()
        try:
            yield
        finally:
            self.release_read()

    @contextmanager
    def write_lock(self) -> Generator[None, None, None]:
        """写锁上下文管理器，保证异常退出时也能可靠释放锁。"""
        self.acquire_write()
        try:
            yield
        finally:
            self.release_write()
