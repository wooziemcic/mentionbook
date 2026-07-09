from __future__ import annotations

import json

import pytest

from src.sync.lock import SyncLock, SyncLockError


def test_sync_lock_prevents_concurrent_writer(tmp_path) -> None:
    path = tmp_path / "sync.lock"
    path.write_text(
        json.dumps(
            {
                "pid": 123,
                "started_at": "2026-07-09T12:00:00+00:00",
                "sync_run_id": "existing",
            }
        ),
        encoding="utf-8",
    )
    lock = SyncLock(
        path,
        sync_run_id="new",
        stale_after_seconds=999999,
        process_checker=lambda pid: True,
    )
    with pytest.raises(SyncLockError):
        lock.acquire()


def test_stale_lock_policy_replaces_old_lock(tmp_path) -> None:
    path = tmp_path / "sync.lock"
    path.write_text(
        json.dumps(
            {
                "pid": 123,
                "started_at": "2000-01-01T00:00:00+00:00",
                "sync_run_id": "old",
            }
        ),
        encoding="utf-8",
    )
    lock = SyncLock(
        path,
        sync_run_id="new",
        stale_after_seconds=1,
        process_checker=lambda pid: True,
    )
    lock.acquire()
    payload = json.loads(path.read_text(encoding="utf-8"))
    assert payload["sync_run_id"] == "new"
    lock.release()
    assert not path.exists()
