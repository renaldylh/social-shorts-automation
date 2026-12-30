"""Antrean draf: drafts -> approved -> published log.
Persetujuan hanya berlaku untuk isi file yang persis disetujui.
Kalau isi diubah, buat draf baru / setujui ulang."""
import json
import re
import threading
from pathlib import Path

from .config import ROOT

DRAFTS = ROOT / "data" / "drafts"
APPROVED = ROOT / "data" / "approved"
OUTPUT = ROOT / "data" / "output"
PUBLISHED_LOG = ROOT / "data" / "published.json"
_PUBLISHED_LOCK = threading.RLock()


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:60] or "tanpa-judul"


def save_draft(draft: dict) -> Path:
    DRAFTS.mkdir(parents=True, exist_ok=True)
    path = DRAFTS / f"{draft['id']}.json"
    path.write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def load_draft(draft_id: str) -> dict:
    for folder in (DRAFTS, APPROVED):
        path = folder / f"{draft_id}.json"
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    raise FileNotFoundError(f"Draf {draft_id} tidak ditemukan di drafts/ atau approved/")


def list_drafts() -> list[dict]:
    out = []
    for folder, status in ((DRAFTS, "draft"), (APPROVED, "approved")):
        for path in sorted(folder.glob("*.json")):
            data = json.loads(path.read_text(encoding="utf-8"))
            data["_status"] = status
            out.append(data)
    return out


def approve(draft_id: str) -> Path:
    src = DRAFTS / f"{draft_id}.json"
    if not src.exists():
        raise FileNotFoundError(f"Draf {draft_id} belum ada di drafts/ (mungkin sudah approved).")
    APPROVED.mkdir(parents=True, exist_ok=True)
    dst = APPROVED / src.name
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    src.unlink()
    return dst


def log_published(entry: dict) -> None:
    with _PUBLISHED_LOCK:
        log = []
        if PUBLISHED_LOG.exists():
            try:
                log = json.loads(PUBLISHED_LOG.read_text(encoding="utf-8"))
            except Exception:
                log = []
        PUBLISHED_LOG.parent.mkdir(parents=True, exist_ok=True)
        log.append(entry)
        PUBLISHED_LOG.write_text(json.dumps(log, ensure_ascii=False, indent=2), encoding="utf-8")


def already_published(draft_id: str, platform: str) -> bool:
    with _PUBLISHED_LOCK:
        if not PUBLISHED_LOG.exists():
            return False
        try:
            log = json.loads(PUBLISHED_LOG.read_text(encoding="utf-8"))
        except Exception:
            return False
        return any(e.get("id") == draft_id and e.get("platform") == platform and e.get("status") == "published" for e in log)
