"""Persistence store for scripts, scheduled jobs, and execution history."""

from __future__ import annotations

import json
import os
import tempfile
import threading
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from winrobo.config.settings import default_data_dir


def _atomic_write_text(path: Path, text: str) -> None:
    """Write UTF-8 text atomically via a temporary file + os.replace()."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=f".{path.name}.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp_name, path)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class ScriptRecord:
    id: str
    name: str
    code: str
    description: str = ""
    created_at: str = field(default_factory=_now_iso)
    updated_at: str = field(default_factory=_now_iso)


@dataclass
class JobRecord:
    id: str
    name: str
    script_id: str
    enabled: bool = True
    trigger_type: str = "time"
    trigger_config: dict[str, Any] = field(default_factory=dict)
    concurrency_policy: str = "queue"  # "queue" | "skip"
    timeout_seconds: float = 0.0  # 0 = no timeout


@dataclass
class RunHistoryRecord:
    id: str
    job_id: str | None
    script_id: str | None
    script_name: str
    trigger_type: str
    started_at: str
    finished_at: str
    success: bool
    cancelled: bool
    skipped: bool = False
    exit_code: int = 0
    error: str = ""
    stdout: str = ""
    stderr: str = ""


class WorkspaceStore:
    """Stores WinRobo scripts, jobs, and run history under a local data directory."""

    def __init__(self, data_dir: Path | None = None) -> None:
        self.data_dir = Path(data_dir) if data_dir is not None else default_data_dir()
        self.scripts_dir = self.data_dir / "scripts"
        self.scripts_meta_path = self.data_dir / "scripts.json"
        self.jobs_path = self.data_dir / "jobs.json"
        self.history_path = self.data_dir / "history.json"
        self._lock = threading.RLock()
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.scripts_dir.mkdir(parents=True, exist_ok=True)

    # --- Scripts ---
    def list_scripts(self) -> list[ScriptRecord]:
        with self._lock:
            if not self.scripts_meta_path.is_file():
                return []
            try:
                raw = json.loads(self.scripts_meta_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError):
                return []
            records: list[ScriptRecord] = []
            for item in raw:
                sid = item["id"]
                py_path = self.scripts_dir / f"{sid}.py"
                code = py_path.read_text(encoding="utf-8") if py_path.is_file() else item.get("code", "")
                records.append(
                    ScriptRecord(
                        id=sid,
                        name=item["name"],
                        code=code,
                        description=item.get("description", ""),
                        created_at=item.get("created_at", _now_iso()),
                        updated_at=item.get("updated_at", _now_iso()),
                    )
                )
            return records

    def get_script(self, script_id: str) -> ScriptRecord | None:
        for s in self.list_scripts():
            if s.id == script_id:
                return s
        return None

    def save_script(
        self,
        name: str,
        code: str,
        *,
        script_id: str | None = None,
        description: str = "",
    ) -> ScriptRecord:
        with self._lock:
            scripts = self.list_scripts()
            now = _now_iso()
            sid = script_id or uuid.uuid4().hex[:10]
            existing = next((s for s in scripts if s.id == sid), None)
            if existing is not None:
                existing.name = name
                existing.code = code
                existing.description = description
                existing.updated_at = now
                rec = existing
            else:
                rec = ScriptRecord(
                    id=sid, name=name, code=code, description=description, created_at=now, updated_at=now
                )
                scripts.append(rec)

            _atomic_write_text(self.scripts_dir / f"{sid}.py", code)
            meta = [
                {
                    "id": s.id,
                    "name": s.name,
                    "description": s.description,
                    "created_at": s.created_at,
                    "updated_at": s.updated_at,
                }
                for s in scripts
            ]
            _atomic_write_text(
                self.scripts_meta_path,
                json.dumps(meta, indent=2, ensure_ascii=False),
            )
            return rec

    def delete_script(self, script_id: str) -> bool:
        with self._lock:
            scripts = self.list_scripts()
            kept = [s for s in scripts if s.id != script_id]
            if len(kept) == len(scripts):
                return False
            py_path = self.scripts_dir / f"{script_id}.py"
            if py_path.is_file():
                py_path.unlink()
            meta = [
                {
                    "id": s.id,
                    "name": s.name,
                    "description": s.description,
                    "created_at": s.created_at,
                    "updated_at": s.updated_at,
                }
                for s in kept
            ]
            _atomic_write_text(
                self.scripts_meta_path,
                json.dumps(meta, indent=2, ensure_ascii=False),
            )
            return True

    # --- Jobs ---
    def list_jobs(self) -> list[JobRecord]:
        with self._lock:
            if not self.jobs_path.is_file():
                return []
            try:
                raw = json.loads(self.jobs_path.read_text(encoding="utf-8"))
                return [JobRecord(**item) for item in raw]
            except (OSError, json.JSONDecodeError, TypeError):
                return []

    def save_job(self, job: JobRecord) -> JobRecord:
        with self._lock:
            jobs = self.list_jobs()
            updated = False
            for idx, existing in enumerate(jobs):
                if existing.id == job.id:
                    jobs[idx] = job
                    updated = True
                    break
            if not updated:
                jobs.append(job)
            _atomic_write_text(
                self.jobs_path,
                json.dumps([asdict(j) for j in jobs], indent=2, ensure_ascii=False),
            )
            return job

    def delete_job(self, job_id: str) -> bool:
        with self._lock:
            jobs = self.list_jobs()
            kept = [j for j in jobs if j.id != job_id]
            if len(kept) == len(jobs):
                return False
            _atomic_write_text(
                self.jobs_path,
                json.dumps([asdict(j) for j in kept], indent=2, ensure_ascii=False),
            )
            return True

    # --- History ---
    def list_history(self, limit: int = 200) -> list[RunHistoryRecord]:
        with self._lock:
            if not self.history_path.is_file():
                return []
            try:
                raw = json.loads(self.history_path.read_text(encoding="utf-8"))
                return [RunHistoryRecord(**item) for item in raw[-limit:]]
            except (OSError, json.JSONDecodeError, TypeError):
                return []

    def append_history(self, record: RunHistoryRecord, max_entries: int = 500) -> None:
        with self._lock:
            items = self.list_history(limit=max_entries)
            items.append(record)
            items = items[-max_entries:]
            _atomic_write_text(
                self.history_path,
                json.dumps([asdict(r) for r in items], indent=2, ensure_ascii=False),
            )
