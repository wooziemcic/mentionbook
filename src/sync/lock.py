from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

from src.utils.datetime_utils import seconds_between, utc_now


class SyncLockError(RuntimeError):
    pass


ProcessChecker = Callable[[int], bool]


def default_process_checker(pid: int) -> bool:
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    return True


@dataclass
class SyncLock:
    path: Path
    sync_run_id: str
    stale_after_seconds: int = 6 * 60 * 60
    process_checker: ProcessChecker = default_process_checker

    def acquire(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self.path.exists():
            try:
                existing = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                existing = {}
            existing_pid = int(existing.get("pid") or -1)
            started_at = existing.get("started_at")
            age = seconds_between(utc_now(), started_at) if started_at else None
            active = self.process_checker(existing_pid)
            stale = age is not None and age > self.stale_after_seconds
            if active and not stale:
                raise SyncLockError(
                    f"Active sync lock exists at {self.path} for pid {existing_pid}"
                )
            if not stale and started_at and active:
                raise SyncLockError(f"Sync lock exists at {self.path}")
            self.path.unlink()

        payload = {
            "pid": os.getpid(),
            "started_at": utc_now().isoformat(),
            "sync_run_id": self.sync_run_id,
        }
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY
        fd = os.open(self.path, flags)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, sort_keys=True)
            f.write("\n")

    def release(self) -> None:
        if self.path.exists():
            try:
                payload = json.loads(self.path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                payload = {}
            if payload.get("sync_run_id") == self.sync_run_id:
                self.path.unlink()

    def __enter__(self) -> "SyncLock":
        self.acquire()
        return self

    def __exit__(self, *_exc: object) -> None:
        self.release()
