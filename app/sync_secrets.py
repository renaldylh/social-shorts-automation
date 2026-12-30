"""Sinkronisasi aman .env lokal -> GitHub Actions Secrets (terenkripsi PyNaCl).

Skrip ini TIDAK PERNAH mencetak nilai secret ke terminal atau log.
Hanya nama secret yang berhasil diunggah yang ditampilkan.
"""

import argparse
import base64
import os
import re
import subprocess
import sys
from pathlib import Path

import requests

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_REPO = "renaldylh/social-shorts-automation"


def _get_github_token() -> str:
    env_tok = (os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or "").strip()
    if env_tok:
        return env_tok
    proc = subprocess.run(
        ["git", "credential", "fill"],
        input="protocol=https\nhost=github.com\n\n",
        text=True,
        capture_output=True,
        check=True,
    )
    creds = dict(line.split("=", 1) for line in proc.stdout.splitlines() if "=" in line)
    tok = creds.get("password", "").strip()
    if not tok:
        raise RuntimeError("Token GitHub tidak ditemukan. Login Git terlebih dahulu atau set GH_TOKEN.")
    return tok


def _detect_repo() -> str:
    explicit = (os.environ.get("GITHUB_REPO") or "").strip()
    if explicit and "/" in explicit:
        return explicit
    try:
        proc = subprocess.run(
            ["git", "remote", "get-url", "origin"],
            cwd=str(ROOT),
            text=True,
            capture_output=True,
            check=True,
        )
        remote = proc.stdout.strip()
        m = re.search(r"github\.com[:/]([^/]+/[^/.]+?)(?:\.git)?$", remote)
        if m:
            return m.group(1)
    except Exception:
        pass
    return DEFAULT_REPO


def _encrypt_secret(public_key_b64: str, secret_value: str) -> str:
    try:
        from nacl import encoding, public
    except ImportError as exc:
        raise RuntimeError("Paket pynacl belum terpasang. Jalankan: pip install pynacl") from exc
    pk = public.PublicKey(public_key_b64.encode("utf-8"), encoding.Base64Encoder())
    sealed_box = public.SealedBox(pk)
    encrypted = sealed_box.encrypt(secret_value.encode("utf-8"))
    return base64.b64encode(encrypted).decode("utf-8")


def _load_secrets_from_env(env_path: Path) -> dict[str, str]:
    if not env_path.exists():
        raise FileNotFoundError(f"File tidak ditemukan: {env_path}")
    secrets_map: dict[str, str] = {}
    for raw in env_path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip().strip('"').strip("'")
        if not key or not val or key.startswith("LOCAL_AI_"):
            continue
        secrets_map[key] = val

    # Jika user mengisi GEMINI_API_KEY sementara AI_PROVIDER masih huggingface/kosong,
    # prioritaskan Gemini 3 Flash aktif (verified HTTP 200) di cloud tanpa mengubah file .env lokal.
    cur_provider = (secrets_map.get("AI_PROVIDER") or "").strip().lower()
    if secrets_map.get("GEMINI_API_KEY") and (not cur_provider or cur_provider.startswith("huggingface")):
        secrets_map["AI_PROVIDER"] = "gemini"
        secrets_map["AI_MODEL"] = "gemini-3-flash-preview"
        secrets_map["AI_BASE_URL"] = "https://generativelanguage.googleapis.com/v1beta/openai/"
    return secrets_map


def sync_env_to_github(env_path: Path | None = None, restart: bool = False) -> list[str]:
    target_env = env_path or (ROOT / ".env")
    secrets_map = _load_secrets_from_env(target_env)
    token = _get_github_token()
    repo = _detect_repo()
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }

    r_pk = requests.get(
        f"https://api.github.com/repos/{repo}/actions/secrets/public-key",
        headers=headers,
        timeout=20,
    )
    r_pk.raise_for_status()
    pk_data = r_pk.json()
    key_id = pk_data["key_id"]
    key_b64 = pk_data["key"]

    synced: list[str] = []
    for k, v in secrets_map.items():
        enc_val = _encrypt_secret(key_b64, v)
        r_put = requests.put(
            f"https://api.github.com/repos/{repo}/actions/secrets/{k}",
            headers=headers,
            json={"encrypted_value": enc_val, "key_id": key_id},
            timeout=20,
        )
        r_put.raise_for_status()
        synced.append(k)

    print(f"[OK] Repo target: {repo}")
    print(f"[OK] {len(synced)} secret terenkripsi berhasil disinkronkan: {', '.join(synced)}")

    if restart:
        r_disp = requests.post(
            f"https://api.github.com/repos/{repo}/actions/workflows/telegram-studio.yml/dispatches",
            headers=headers,
            json={"ref": "main"},
            timeout=20,
        )
        if r_disp.status_code in (200, 201, 204):
            print("[OK] Workflow telegram-studio.yml berhasil dipicu ulang agar secret baru aktif!")
        else:
            print(f"[INFO] Dispatch workflow HTTP {r_disp.status_code} (secret akan otomatis aktif pada sesi berikutnya).")
    return synced


def main() -> int:
    parser = argparse.ArgumentParser(description="Sinkronkan .env lokal ke GitHub Actions Secrets secara terenkripsi.")
    parser.add_argument("--env", dest="env_file", default="", help="Path file .env kustom (opsional)")
    parser.add_argument("--restart", action="store_true", help="Picu ulang workflow cloud setelah sinkron")
    args = parser.parse_args()
    try:
        sync_env_to_github(Path(args.env_file) if args.env_file else None, restart=args.restart)
        return 0
    except Exception as exc:
        print(f"[GAGAL] {exc}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
