"""Manajer Antrean Upload Persisten & Aman Lintas Pengguna Telegram.

Menjamin:
1. Permintaan upload dari banyak akun Telegram atau banyak channel (mis. 10 YouTube Shorts)
   masuk ke antrean berurutan (tidak saling bertabrakan / gagal karena race condition).
2. Kredensial tidak pernah disimpan di file antrean; hanya `owner_tg_id` dan `account_ids`
   yang dibaca langsung dari brankas privat saat giliran eksekusi tiba.
3. Retry otomatis hingga 3x jika terjadi error sementara; akun yang sudah sukses dilewati
   otomatis oleh `already_published`.
"""
from __future__ import annotations

import json
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path
from typing import Callable, Optional

from .config import ROOT

QUEUE_JOBS_FILE = ROOT / "data" / "upload_queue_jobs.json"
OUTPUT_DIR = ROOT / "data" / "output"


class UploadQueueManager:
    def __init__(
        self,
        jobs_file: Path = QUEUE_JOBS_FILE,
        on_event: Optional[Callable[[str, dict], None]] = None,
        retry_delays: tuple[float, ...] = (3.0, 8.0),
    ):
        self.jobs_file = Path(jobs_file)
        self.on_event = on_event
        self.retry_delays = retry_delays
        self._lock = threading.RLock()
        self._wake = threading.Event()
        self._stop = False
        self._jobs: list[dict] = self._load()
        # Pulihkan job yang terputus di tengah sesi sebelumnya agar otomatis diulang aman
        changed = False
        for j in self._jobs:
            if j.get("status") == "uploading":
                j["status"] = "queued"
                changed = True
        if changed:
            self._save()
        self._worker_thread: Optional[threading.Thread] = None

    def start(self) -> None:
        with self._lock:
            if self._worker_thread and self._worker_thread.is_alive():
                return
            self._stop = False
            self._worker_thread = threading.Thread(target=self._run_loop, daemon=True, name="upload-queue-worker")
            self._worker_thread.start()
            if any(j.get("status") == "queued" for j in self._jobs):
                self._wake.set()

    def stop(self, wait: bool = False, timeout: float = 30.0) -> None:
        self._stop = True
        self._wake.set()
        if wait and self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=timeout)

    def _load(self) -> list[dict]:
        if not self.jobs_file.exists():
            return []
        try:
            data = json.loads(self.jobs_file.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []

    def _save(self) -> None:
        self.jobs_file.parent.mkdir(parents=True, exist_ok=True)
        # Simpan maksimal 80 riwayat terbaru agar file tetap ringan
        trimmed = self._jobs[-80:]
        self.jobs_file.write_text(json.dumps(trimmed, indent=2, ensure_ascii=False), encoding="utf-8")

    def enqueue(
        self,
        owner_tg_id: int | str,
        chat_id: int | str,
        video_id: str,
        title: str,
        account_ids: Optional[list[str]] = None,
        live: bool = True,
        post_first_comment: bool = True,
        max_attempts: int = 3,
    ) -> tuple[dict, int]:
        """Tambahkan job upload ke antrean. Mengembalikan (job_dict, posisi_antrean)."""
        self.start()
        with self._lock:
            now = datetime.now().isoformat(timespec="seconds")
            job = {
                "job_id": uuid.uuid4().hex[:10],
                "owner_tg_id": str(owner_tg_id),
                "chat_id": str(chat_id),
                "video_id": str(video_id),
                "title": str(title or video_id)[:95],
                "account_ids": list(account_ids or []),
                "live": bool(live),
                "post_first_comment": bool(post_first_comment),
                "status": "queued",
                "attempts": 0,
                "max_attempts": max(1, int(max_attempts)),
                "results": [],
                "created_at": now,
                "updated_at": now,
            }
            self._jobs.append(job)
            self._save()
            pos = sum(1 for j in self._jobs if j.get("status") in ("queued", "uploading"))
        self._wake.set()
        return job, pos

    def list_jobs(self, owner_tg_id: Optional[int | str] = None, limit: int = 12) -> list[dict]:
        with self._lock:
            items = self._jobs
            if owner_tg_id is not None:
                uid = str(owner_tg_id)
                items = [j for j in items if str(j.get("owner_tg_id")) == uid]
            return [dict(j) for j in items[-limit:]][::-1]

    def pending_count(self) -> int:
        with self._lock:
            return sum(1 for j in self._jobs if j.get("status") in ("queued", "uploading"))

    def wait_until_idle(self, timeout: float = 120.0) -> bool:
        deadline = time.monotonic() + max(0.5, timeout)
        while time.monotonic() < deadline:
            if self.pending_count() == 0:
                return True
            time.sleep(0.5)
        return self.pending_count() == 0

    def _emit(self, event: str, job: dict) -> None:
        if not self.on_event:
            return
        try:
            self.on_event(event, dict(job))
        except Exception as exc:
            print(f"[UploadQueue Event Error] {exc}")

    def _next_queued(self) -> Optional[dict]:
        with self._lock:
            for j in self._jobs:
                if j.get("status") == "queued":
                    j["status"] = "uploading"
                    j["updated_at"] = datetime.now().isoformat(timespec="seconds")
                    self._save()
                    return j
        return None

    def _execute_job(self, job: dict) -> None:
        from .publishers import publish_video_package, publish_video_to_accounts
        from .social_vault import load_user_accounts
        from .uploader import prepare_upload_manifest

        vdir = OUTPUT_DIR / str(job["video_id"])
        if not vdir.exists():
            with self._lock:
                job["status"] = "failed"
                job["results"] = [{"platform": "system", "status": "error", "note": f"Folder video tidak ditemukan: {job['video_id']}"}]
                job["updated_at"] = datetime.now().isoformat(timespec="seconds")
                self._save()
            self._emit("finished", job)
            return

        if job.get("live"):
            try:
                prepare_upload_manifest(vdir)
            except Exception:
                pass

        owner_id = str(job.get("owner_tg_id") or "")
        all_user_accs = load_user_accounts(owner_id)
        wanted_ids = set(job.get("account_ids") or [])
        if wanted_ids:
            target_accs = [a for a in all_user_accs if a.get("account_id") in wanted_ids]
        else:
            target_accs = [a for a in all_user_accs if a.get("enabled", True)]

        self._emit("started", job)
        max_att = int(job.get("max_attempts") or 3)
        results: list[dict] = []

        for att in range(1, max_att + 1):
            with self._lock:
                job["attempts"] = att
                job["updated_at"] = datetime.now().isoformat(timespec="seconds")
                self._save()

            if target_accs:
                results = publish_video_to_accounts(
                    vdir,
                    target_accs,
                    live=bool(job.get("live")),
                    post_first_comment=bool(job.get("post_first_comment")),
                    owner_tg_id=owner_id,
                )
            else:
                results = publish_video_package(
                    vdir,
                    live=bool(job.get("live")),
                    post_first_comment=bool(job.get("post_first_comment")),
                )

            has_err = any(r.get("status") == "error" for r in results)
            if not job.get("live") or not has_err or att >= max_att:
                break
            delay = self.retry_delays[min(att - 1, len(self.retry_delays) - 1)] if self.retry_delays else 2.0
            time.sleep(delay)

        statuses = {r.get("status") for r in results}
        if not results:
            final_st = "failed"
        elif "error" in statuses and ("published" in statuses or "skipped" in statuses):
            final_st = "partial"
        elif "error" in statuses:
            final_st = "failed"
        else:
            final_st = "done"

        with self._lock:
            job["status"] = final_st
            job["results"] = results
            job["updated_at"] = datetime.now().isoformat(timespec="seconds")
            self._save()
        self._emit("finished", job)

    def _run_loop(self) -> None:
        while not self._stop:
            job = self._next_queued()
            if job is None:
                self._wake.wait(timeout=2.0)
                self._wake.clear()
                continue
            try:
                self._execute_job(job)
            except Exception as exc:
                with self._lock:
                    job["status"] = "failed"
                    job["results"] = [{"platform": "system", "status": "error", "note": str(exc)[:300]}]
                    job["updated_at"] = datetime.now().isoformat(timespec="seconds")
                    self._save()
                self._emit("finished", job)
