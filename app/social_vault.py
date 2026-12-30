"""Brankas akun sosmed privat per pengguna Telegram (maks 10 akun per platform).

Setiap pengguna Telegram memiliki file terisolasi di ``data/social_accounts/<tg_user_id>.json``.
Kredensial tidak pernah dibagikan lintas pengguna dan selalu disamarkan saat ditampilkan.
"""
from __future__ import annotations

import json
import re
import threading
import uuid
from datetime import datetime
from pathlib import Path
from typing import Optional
from urllib.parse import parse_qs, urlencode, urlparse

from .config import ROOT, env

ACCOUNTS_DIR = ROOT / "data" / "social_accounts"
MAX_ACCOUNTS_PER_PLATFORM = 10

SUPPORTED_PLATFORMS: dict[str, dict] = {
    "youtube": {
        "label": "YouTube Shorts",
        "fields": ["refresh_token"],
        "optional": ["client_id", "client_secret"],
        "hint": (
            "Kirim URL redirect OAuth (<code>http://127.0.0.1/?code=...</code>) ATAU langsung "
            "<code>refresh_token</code> ATAU <code>client_id|client_secret|refresh_token</code>."
        ),
    },
    "tiktok": {
        "label": "TikTok",
        "fields": ["access_token"],
        "optional": [],
        "hint": "Kirim <code>access_token</code> TikTok Content Posting API v2 (atau <code>Label|access_token</code>).",
    },
    "facebook": {
        "label": "Facebook Reels",
        "fields": ["page_id", "access_token"],
        "optional": [],
        "hint": "Kirim format: <code>PAGE_ID|META_ACCESS_TOKEN</code> (atau <code>Label|PAGE_ID|TOKEN</code>).",
    },
    "instagram": {
        "label": "Instagram Reels",
        "fields": ["ig_id", "access_token"],
        "optional": ["public_media_base_url"],
        "hint": "Kirim format: <code>IG_USER_ID|META_ACCESS_TOKEN|PUBLIC_MEDIA_BASE_URL</code>.",
    },
    "threads": {
        "label": "Threads",
        "fields": ["user_id", "access_token"],
        "optional": [],
        "hint": "Kirim format: <code>THREADS_USER_ID|THREADS_ACCESS_TOKEN</code>.",
    },
    "webhook": {
        "label": "Webhook (n8n / Make / Zapier)",
        "fields": ["url"],
        "optional": [],
        "hint": "Kirim URL Webhook tujuan (atau <code>Label|https://...</code>).",
    },
    "composio": {
        "label": "Composio (AI Agent Bridge)",
        "fields": ["api_key", "connected_account_id"],
        "optional": ["action_name", "entity_id"],
        "hint": (
            "Kirim format: <code>COMPOSIO_API_KEY|CONNECTED_ACCOUNT_ID</code> "
            "(opsional tambah <code>|ACTION_NAME|ENTITY_ID</code>)."
        ),
    },
}

_VAULT_LOCK = threading.RLock()


def _safe_user_key(tg_user_id: int | str) -> str:
    raw = re.sub(r"[^0-9A-Za-z_-]", "", str(tg_user_id or "").strip())
    if not raw:
        raise ValueError("ID pengguna Telegram tidak valid.")
    return raw


def _vault_path(tg_user_id: int | str) -> Path:
    return ACCOUNTS_DIR / f"{_safe_user_key(tg_user_id)}.json"


def mask_secret(value: str) -> str:
    s = str(value or "").strip()
    if not s:
        return "(kosong)"
    if len(s) <= 8:
        return "*" * len(s)
    return f"{s[:3]}...{s[-4:]}"


def load_user_accounts(tg_user_id: int | str) -> list[dict]:
    """Muat daftar akun sosmed milik satu pengguna Telegram."""
    with _VAULT_LOCK:
        path = _vault_path(tg_user_id)
        if not path.exists():
            return []
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return data if isinstance(data, list) else []
        except Exception:
            return []


def save_user_accounts(tg_user_id: int | str, accounts: list[dict]) -> None:
    with _VAULT_LOCK:
        path = _vault_path(tg_user_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(accounts, indent=2, ensure_ascii=False), encoding="utf-8")


def get_user_accounts_for_platform(
    tg_user_id: int | str,
    platform: Optional[str] = None,
    only_enabled: bool = False,
) -> list[dict]:
    accs = load_user_accounts(tg_user_id)
    out = []
    for a in accs:
        if platform and a.get("platform") != platform:
            continue
        if only_enabled and not a.get("enabled", True):
            continue
        out.append(a)
    return out


def add_user_account(
    tg_user_id: int | str,
    platform: str,
    label: str,
    credentials: dict,
) -> dict:
    """Tambahkan akun sosmed baru ke brankas privat pengguna (maks 10 per platform)."""
    plat = str(platform or "").strip().lower()
    if plat not in SUPPORTED_PLATFORMS:
        raise ValueError(f"Platform '{platform}' belum didukung.")
    if not isinstance(credentials, dict) or not credentials:
        raise ValueError("Kredensial akun tidak boleh kosong.")

    with _VAULT_LOCK:
        accounts = load_user_accounts(tg_user_id)
        same_plat = [a for a in accounts if a.get("platform") == plat]
        if len(same_plat) >= MAX_ACCOUNTS_PER_PLATFORM:
            raise ValueError(
                f"Batas maksimal {MAX_ACCOUNTS_PER_PLATFORM} akun {SUPPORTED_PLATFORMS[plat]['label']} tercapai."
            )
        clean_label = (label or "").strip()[:48] or f"{SUPPORTED_PLATFORMS[plat]['label']} #{len(same_plat) + 1}"
        entry = {
            "account_id": uuid.uuid4().hex[:10],
            "platform": plat,
            "label": clean_label,
            "credentials": {str(k): str(v).strip() for k, v in credentials.items() if str(v).strip()},
            "enabled": True,
            "created_at": datetime.now().isoformat(timespec="seconds"),
        }
        accounts.append(entry)
        save_user_accounts(tg_user_id, accounts)
        return entry


def toggle_user_account(tg_user_id: int | str, account_id: str) -> Optional[dict]:
    with _VAULT_LOCK:
        accounts = load_user_accounts(tg_user_id)
        for a in accounts:
            if a.get("account_id") == account_id:
                a["enabled"] = not bool(a.get("enabled", True))
                save_user_accounts(tg_user_id, accounts)
                return a
        return None


def remove_user_account(tg_user_id: int | str, account_id: str) -> bool:
    with _VAULT_LOCK:
        accounts = load_user_accounts(tg_user_id)
        kept = [a for a in accounts if a.get("account_id") != account_id]
        if len(kept) == len(accounts):
            return False
        save_user_accounts(tg_user_id, kept)
        return True


def build_youtube_oauth_url(
    client_id: Optional[str] = None,
    redirect_uri: str = "http://127.0.0.1",
) -> str:
    cid = (client_id or env("YOUTUBE_CLIENT_ID")).strip()
    if not cid:
        return ""
    params = {
        "client_id": cid,
        "redirect_uri": redirect_uri,
        "response_type": "code",
        "scope": (
            "https://www.googleapis.com/auth/youtube.upload "
            "https://www.googleapis.com/auth/youtube.force-ssl "
            "https://www.googleapis.com/auth/youtube.readonly"
        ),
        "access_type": "offline",
        "prompt": "consent",
    }
    return "https://accounts.google.com/o/oauth2/v2/auth?" + urlencode(params)


def extract_oauth_code(raw_input: str) -> str:
    txt = (raw_input or "").strip()
    if txt.startswith("http://") or txt.startswith("https://"):
        parsed = urlparse(txt)
        qs = parse_qs(parsed.query)
        codes = qs.get("code") or []
        if codes:
            return codes[0].strip()
    if "code=" in txt:
        m = re.search(r"(?:^|[?&])code=([^&\s]+)", txt)
        if m:
            return m.group(1).strip()
    return ""


def exchange_youtube_oauth_code(
    code_or_url: str,
    client_id: Optional[str] = None,
    client_secret: Optional[str] = None,
    redirect_uri: str = "http://127.0.0.1",
) -> dict:
    """Tukar authorization code Google OAuth2 menjadi refresh_token + nama channel."""
    import requests

    cid = (client_id or env("YOUTUBE_CLIENT_ID")).strip()
    csec = (client_secret or env("YOUTUBE_CLIENT_SECRET")).strip()
    if not cid or not csec:
        raise ValueError("YOUTUBE_CLIENT_ID / YOUTUBE_CLIENT_SECRET belum dikonfigurasi di server.")
    code = extract_oauth_code(code_or_url) or code_or_url.strip()
    if not code:
        raise ValueError("Kode OAuth tidak ditemukan.")
    resp = requests.post(
        "https://oauth2.googleapis.com/token",
        data={
            "code": code,
            "client_id": cid,
            "client_secret": csec,
            "redirect_uri": redirect_uri,
            "grant_type": "authorization_code",
        },
        timeout=30,
    )
    if resp.status_code != 200:
        raise RuntimeError(f"Gagal tukar OAuth code ({resp.status_code}): {resp.text[:240]}")
    tok = resp.json()
    refresh_token = str(tok.get("refresh_token") or "").strip()
    access_token = str(tok.get("access_token") or "").strip()
    if not refresh_token:
        raise RuntimeError("Google tidak mengembalikan refresh_token. Pastikan consent prompt disetujui.")
    ch_name = fetch_youtube_channel_name(access_token) if access_token else ""
    return {
        "refresh_token": refresh_token,
        "client_id": cid,
        "client_secret": csec,
        "channel_name": ch_name,
    }


def fetch_youtube_channel_name(access_token: str) -> str:
    import requests

    try:
        r = requests.get(
            "https://www.googleapis.com/youtube/v3/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
            timeout=15,
        )
        if r.status_code == 200:
            items = r.json().get("items") or []
            if items:
                return str((items[0].get("snippet") or {}).get("title") or "").strip()
    except Exception:
        pass
    return ""


def parse_credential_input(platform: str, raw_text: str) -> tuple[str, dict]:
    """Parse input teks pengguna di chat pribadi menjadi (label, credentials)."""
    plat = str(platform or "").strip().lower()
    txt = (raw_text or "").strip()
    parts = [p.strip() for p in txt.split("|") if p.strip()]

    if plat == "youtube":
        if extract_oauth_code(txt):
            res = exchange_youtube_oauth_code(txt)
            label = res.get("channel_name") or "YouTube Channel"
            return label, {
                "refresh_token": res["refresh_token"],
                "client_id": res["client_id"],
                "client_secret": res["client_secret"],
            }
        if len(parts) >= 3:
            # client_id|client_secret|refresh_token[|label]
            lbl = parts[3] if len(parts) >= 4 else "YouTube Channel"
            return lbl, {"client_id": parts[0], "client_secret": parts[1], "refresh_token": parts[2]}
        if len(parts) == 2:
            # Label|refresh_token
            return parts[0], {"refresh_token": parts[1]}
        return "YouTube Channel", {"refresh_token": txt}

    if plat == "tiktok":
        if len(parts) >= 2:
            return parts[0], {"access_token": parts[1]}
        return "Akun TikTok", {"access_token": txt}

    if plat == "facebook":
        if len(parts) >= 3:
            return parts[0], {"page_id": parts[1], "access_token": parts[2]}
        if len(parts) == 2:
            return f"FB Page {parts[0][-4:]}", {"page_id": parts[0], "access_token": parts[1]}
        raise ValueError("Format Facebook harus: PAGE_ID|META_ACCESS_TOKEN")

    if plat == "instagram":
        if len(parts) >= 3 and parts[2].startswith("http"):
            return f"IG {parts[0][-4:]}", {
                "ig_id": parts[0],
                "access_token": parts[1],
                "public_media_base_url": parts[2],
            }
        if len(parts) >= 2:
            return f"IG {parts[0][-4:]}", {"ig_id": parts[0], "access_token": parts[1]}
        raise ValueError("Format Instagram harus: IG_USER_ID|META_ACCESS_TOKEN[|PUBLIC_MEDIA_BASE_URL]")

    if plat == "threads":
        if len(parts) >= 3:
            return parts[0], {"user_id": parts[1], "access_token": parts[2]}
        if len(parts) == 2:
            return f"Threads {parts[0][-4:]}", {"user_id": parts[0], "access_token": parts[1]}
        raise ValueError("Format Threads harus: THREADS_USER_ID|THREADS_ACCESS_TOKEN")

    if plat == "webhook":
        if len(parts) >= 2 and parts[1].startswith("http"):
            return parts[0], {"url": parts[1]}
        if txt.startswith("http://") or txt.startswith("https://"):
            return "Webhook Custom", {"url": txt}
        raise ValueError("URL Webhook harus diawali http:// atau https://")

    if plat == "composio":
        if len(parts) >= 2:
            creds = {"api_key": parts[0], "connected_account_id": parts[1]}
            if len(parts) >= 3:
                creds["action_name"] = parts[2]
            if len(parts) >= 4:
                creds["entity_id"] = parts[3]
            return f"Composio {mask_secret(parts[1])}", creds
        raise ValueError("Format Composio harus: COMPOSIO_API_KEY|CONNECTED_ACCOUNT_ID")

    raise ValueError(f"Platform '{platform}' belum didukung.")
