"""Baca konfigurasi dan .env tanpa pernah mencetak nilai rahasia."""
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def load_env(path: Path | None = None) -> None:
    """Parser .env sederhana. Nilai yang sudah ada di environment menang."""
    env_path = path or (ROOT / ".env")
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def load_config() -> dict:
    return json.loads((ROOT / "config.json").read_text(encoding="utf-8"))


def env(name: str) -> str:
    return os.environ.get(name, "")


def has_key(name: str) -> bool:
    return bool(env(name))


# Muat variabel environment secara otomatis saat modul diimpor
load_env()
