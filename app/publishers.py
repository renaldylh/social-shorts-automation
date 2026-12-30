"""Publisher per platform (API resmi) + ranking monetisasi.

Prinsip keamanan:
- Default: dry-run. Tidak ada yang diterbitkan tanpa --live / tombol LIVE + approved.
- Live hanya dipanggil kalau kredensial platform itu terisi di .env.
- Kalau satu platform gagal, platform lain yang sudah sukses TIDAK diulang
  (cek data/published.json dulu) supaya tidak terbit ganda.
- Platform tanpa konektor API resmi mengembalikan status 'manual' dan paket
  upload tetap bisa dipakai di Studio masing-masing.
- TIDAK ADA bot view palsu / akun palsu / komentar palsu. Satu-satunya komentar
  otomatis adalah "komentar pertama milik kreator sendiri" (pinned comment)
  lewat API resmi YouTube memakai token channel kamu sendiri.

Jangan memasukkan token ke kode, hanya ke .env.
"""
from __future__ import annotations

import json
import time
from datetime import datetime
from pathlib import Path

from .config import ROOT, env, has_key

OUTPUT_DIR = ROOT / "data" / "output"
GRAPH = "https://graph.facebook.com/v21.0"


def _requests():
    import requests  # impor lambat supaya modul tetap ringan
    return requests


def _video_dir(draft: dict) -> Path:
    return OUTPUT_DIR / str(draft.get("id", ""))


def _read(path: Path, default: str = "") -> str:
    try:
        return path.read_text(encoding="utf-8")
    except Exception:
        return default


def _first_title(draft: dict, caption: str) -> str:
    vdir = _video_dir(draft)
    ab = _read(vdir / "titles_ab.txt").strip().splitlines()
    if ab:
        line = ab[0].strip()
        return (line[3:] if line[1:3] == ". " else line)[:100]
    return (draft.get("title") or caption.split("\n")[0] or draft.get("id", "Video"))[:100]


class Publisher:
    name = ""
    label = ""
    needs: list[str] = []
    monetization_tier = 0  # 0..5 (semakin tinggi semakin besar potensi cuan)
    rpm_note = ""
    setup_hint = ""

    def __init__(self, creds: dict | None = None):
        self.creds: dict = dict(creds or {})

    def _cred(self, cred_key: str, env_key: str = "") -> str:
        val = str(self.creds.get(cred_key) or "").strip()
        if val:
            return val
        return env(env_key) if env_key else ""

    def ready(self) -> tuple[bool, str]:
        if self.creds:
            return True, "siap (akun pribadi)"
        missing = [k for k in self.needs if not has_key(k)]
        if missing:
            return False, f"belum terhubung, kurang: {', '.join(missing)} (isi di .env atau /akun)"
        return True, "siap"

    def publish(self, draft: dict, caption: str, dry_run: bool) -> dict:
        raise NotImplementedError

    def _dry(self, extra: str = "") -> dict:
        return {
            "platform": self.name,
            "status": "dry-run",
            "note": f"Caption dan paket sudah siap, belum diterbitkan.{(' ' + extra) if extra else ''}",
        }

    def _err(self, exc: Exception | str) -> dict:
        return {"platform": self.name, "status": "error", "note": str(exc)[:400]}


# ---------------------------------------------------------------------------
# YouTube Shorts (YouTube Data API v3, OAuth2 refresh token)
# ---------------------------------------------------------------------------
class YouTubePublisher(Publisher):
    name = "youtube"
    label = "YouTube Shorts"
    needs = ["YOUTUBE_CLIENT_ID", "YOUTUBE_CLIENT_SECRET", "YOUTUBE_REFRESH_TOKEN"]
    monetization_tier = 5
    rpm_note = "YPP Shorts revenue share + long-form AdSense; RPM edukasi tertinggi & evergreen"
    setup_hint = "Google Cloud Console → aktifkan YouTube Data API v3 → OAuth Client (Desktop) → ambil refresh token (scope youtube.upload + youtube.force-ssl)"

    def __init__(self, post_first_comment: bool | None = None, creds: dict | None = None):
        super().__init__(creds=creds)
        self.post_first_comment = post_first_comment

    def _access_token(self) -> str:
        r = _requests().post(
            "https://oauth2.googleapis.com/token",
            data={
                "client_id": self._cred("client_id", "YOUTUBE_CLIENT_ID"),
                "client_secret": self._cred("client_secret", "YOUTUBE_CLIENT_SECRET"),
                "refresh_token": self._cred("refresh_token", "YOUTUBE_REFRESH_TOKEN"),
                "grant_type": "refresh_token",
            },
            timeout=30,
        )
        r.raise_for_status()
        return r.json()["access_token"]

    def publish(self, draft, caption, dry_run):
        vdir = _video_dir(draft)
        video = vdir / "video-final.mp4"
        if dry_run:
            return self._dry("YouTube: judul A + deskripsi + tag siap.")
        if not video.exists():
            return self._err(f"video-final.mp4 tidak ada di {vdir}")
        try:
            req = _requests()
            token = self._access_token()
            title = _first_title(draft, caption)
            if "#shorts" not in title.lower() and len(title) < 90:
                title = f"{title} #shorts"
            tags = [t.lstrip("#") for t in caption.split() if t.startswith("#")][:15]
            body = {
                "snippet": {
                    "title": title[:100],
                    "description": caption[:4900],
                    "tags": tags,
                    "categoryId": "27",  # Education
                    "defaultLanguage": "id",
                },
                "status": {
                    "privacyStatus": env("YOUTUBE_DEFAULT_PRIVACY") or "public",
                    "selfDeclaredMadeForKids": False,
                },
            }
            size = video.stat().st_size
            init = req.post(
                "https://www.googleapis.com/upload/youtube/v3/videos?uploadType=resumable&part=snippet,status",
                headers={
                    "Authorization": f"Bearer {token}",
                    "Content-Type": "application/json; charset=UTF-8",
                    "X-Upload-Content-Type": "video/mp4",
                    "X-Upload-Content-Length": str(size),
                },
                data=json.dumps(body),
                timeout=60,
            )
            init.raise_for_status()
            upload_url = init.headers["Location"]
            with open(video, "rb") as fh:
                up = req.put(
                    upload_url,
                    headers={"Authorization": f"Bearer {token}", "Content-Type": "video/mp4"},
                    data=fh,
                    timeout=900,
                )
            up.raise_for_status()
            video_id = up.json()["id"]
            url = f"https://youtube.com/shorts/{video_id}"
            note = f"Terbit: {url}"

            want_comment = self.post_first_comment
            if want_comment is None:
                want_comment = (env("AUTO_FIRST_COMMENT") or "").lower() in ("1", "true", "yes", "ya")
            pinned = _read(vdir / "pinned_comment.txt").strip()
            if want_comment and pinned:
                try:
                    c = req.post(
                        "https://www.googleapis.com/youtube/v3/commentThreads?part=snippet",
                        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
                        data=json.dumps({
                            "snippet": {
                                "videoId": video_id,
                                "topLevelComment": {"snippet": {"textOriginal": pinned[:9000]}},
                            }
                        }),
                        timeout=30,
                    )
                    c.raise_for_status()
                    note += " | Komentar pertama kreator terpasang (sematkan/pin dari YouTube Studio)."
                except Exception as exc:
                    note += f" | Komentar pertama gagal: {str(exc)[:120]}"
            return {"platform": self.name, "status": "published", "note": note, "url": url, "video_id": video_id}
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# TikTok (Content Posting API v2 – upload ke Inbox/draft kreator)
# ---------------------------------------------------------------------------
class TikTokPublisher(Publisher):
    name = "tiktok"
    label = "TikTok"
    needs = ["TIKTOK_ACCESS_TOKEN"]
    monetization_tier = 4
    rpm_note = "Creator Rewards Program (video ≥ 1 menit) + TikTok Shop affiliate keranjang kuning"
    setup_hint = "developers.tiktok.com → buat app → produk Content Posting API → scope video.upload → ambil access token"

    def publish(self, draft, caption, dry_run):
        vdir = _video_dir(draft)
        video = vdir / "video-final.mp4"
        if dry_run:
            return self._dry("TikTok: caption + hashtag siap.")
        if not video.exists():
            return self._err(f"video-final.mp4 tidak ada di {vdir}")
        try:
            req = _requests()
            size = video.stat().st_size
            headers = {
                "Authorization": f"Bearer {self._cred('access_token', 'TIKTOK_ACCESS_TOKEN')}",
                "Content-Type": "application/json; charset=UTF-8",
            }
            init = req.post(
                "https://open.tiktokapis.com/v2/post/publish/inbox/video/init/",
                headers=headers,
                data=json.dumps({
                    "source_info": {
                        "source": "FILE_UPLOAD",
                        "video_size": size,
                        "chunk_size": size,
                        "total_chunk_count": 1,
                    }
                }),
                timeout=60,
            )
            init.raise_for_status()
            data = init.json().get("data", {})
            upload_url = data["upload_url"]
            with open(video, "rb") as fh:
                up = req.put(
                    upload_url,
                    headers={
                        "Content-Type": "video/mp4",
                        "Content-Length": str(size),
                        "Content-Range": f"bytes 0-{size - 1}/{size}",
                    },
                    data=fh,
                    timeout=900,
                )
            up.raise_for_status()
            return {
                "platform": self.name,
                "status": "published",
                "note": "Video masuk Inbox TikTok kamu. Buka aplikasi TikTok → notifikasi → tempel caption → Posting.",
                "publish_id": data.get("publish_id"),
            }
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# Facebook Page Reels (Graph API 3 langkah)
# ---------------------------------------------------------------------------
class FacebookPublisher(Publisher):
    name = "facebook"
    label = "Facebook Reels"
    needs = ["META_ACCESS_TOKEN", "META_FACEBOOK_PAGE_ID"]
    monetization_tier = 4
    rpm_note = "Facebook Content Monetization (Reels + iklan in-stream), audiens dewasa Indonesia besar"
    setup_hint = "developers.facebook.com → app Business → Page access token (pages_manage_posts, pages_read_engagement, publish_video)"

    def publish(self, draft, caption, dry_run):
        vdir = _video_dir(draft)
        video = vdir / "video-final.mp4"
        if dry_run:
            return self._dry("Facebook Reels: deskripsi siap.")
        if not video.exists():
            return self._err(f"video-final.mp4 tidak ada di {vdir}")
        try:
            req = _requests()
            page = self._cred("page_id", "META_FACEBOOK_PAGE_ID")
            token = self._cred("access_token", "META_ACCESS_TOKEN")
            start = req.post(
                f"{GRAPH}/{page}/video_reels",
                data={"upload_phase": "start", "access_token": token},
                timeout=60,
            )
            start.raise_for_status()
            sj = start.json()
            video_id, upload_url = sj["video_id"], sj["upload_url"]
            size = video.stat().st_size
            with open(video, "rb") as fh:
                up = req.post(
                    upload_url,
                    headers={"Authorization": f"OAuth {token}", "offset": "0", "file_size": str(size)},
                    data=fh,
                    timeout=900,
                )
            up.raise_for_status()
            fin = req.post(
                f"{GRAPH}/{page}/video_reels",
                data={
                    "upload_phase": "finish",
                    "video_id": video_id,
                    "video_state": "PUBLISHED",
                    "description": caption[:2200],
                    "access_token": token,
                },
                timeout=60,
            )
            fin.raise_for_status()
            return {
                "platform": self.name,
                "status": "published",
                "note": f"Reels diproses Facebook (video_id {video_id}).",
                "url": f"https://www.facebook.com/reel/{video_id}",
                "video_id": video_id,
            }
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# Instagram Reels (Graph API: container dari URL publik → publish)
# ---------------------------------------------------------------------------
class InstagramPublisher(Publisher):
    name = "instagram"
    label = "Instagram Reels"
    needs = ["META_ACCESS_TOKEN", "META_INSTAGRAM_ID"]
    monetization_tier = 3
    rpm_note = "Brand deal / endorse + bonus Reels (terbatas); kuat untuk carousel & branding"
    setup_hint = "Akun IG Professional terhubung ke Page → token instagram_content_publish + PUBLIC_MEDIA_BASE_URL (host publik folder data/output)"

    def ready(self) -> tuple[bool, str]:
        if self.creds:
            base = self._cred("public_media_base_url", "PUBLIC_MEDIA_BASE_URL")
            if not base:
                return False, "kurang: PUBLIC_MEDIA_BASE_URL (Instagram butuh URL video publik)"
            return True, "siap (akun pribadi)"
        ok, note = super().ready()
        if ok and not has_key("PUBLIC_MEDIA_BASE_URL"):
            return False, "kurang: PUBLIC_MEDIA_BASE_URL (Instagram butuh URL video publik)"
        return ok, note

    def publish(self, draft, caption, dry_run):
        if dry_run:
            return self._dry("Instagram: caption + hashtag siap.")
        base = self._cred("public_media_base_url", "PUBLIC_MEDIA_BASE_URL").rstrip("/")
        if not base:
            return {"platform": self.name, "status": "manual",
                    "note": "Isi PUBLIC_MEDIA_BASE_URL atau upload manual via aplikasi Instagram."}
        try:
            req = _requests()
            ig = self._cred("ig_id", "META_INSTAGRAM_ID")
            token = self._cred("access_token", "META_ACCESS_TOKEN")
            video_url = f"{base}/{draft['id']}/video-final.mp4"
            c = req.post(
                f"{GRAPH}/{ig}/media",
                data={"media_type": "REELS", "video_url": video_url, "caption": caption[:2200],
                      "share_to_feed": "true", "access_token": token},
                timeout=60,
            )
            c.raise_for_status()
            creation_id = c.json()["id"]
            for _ in range(40):  # tunggu maks ~4 menit
                s = req.get(f"{GRAPH}/{creation_id}", params={"fields": "status_code", "access_token": token}, timeout=30)
                code = s.json().get("status_code")
                if code == "FINISHED":
                    break
                if code == "ERROR":
                    return self._err("Instagram gagal memproses video (status ERROR).")
                time.sleep(6)
            p = req.post(f"{GRAPH}/{ig}/media_publish",
                         data={"creation_id": creation_id, "access_token": token}, timeout=60)
            p.raise_for_status()
            return {"platform": self.name, "status": "published",
                    "note": f"Reels terbit (media_id {p.json().get('id')}).", "media_id": p.json().get("id")}
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# Threads (teks utas promosi video)
# ---------------------------------------------------------------------------
class ThreadsPublisher(Publisher):
    name = "threads"
    label = "Threads"
    needs = ["THREADS_ACCESS_TOKEN", "THREADS_USER_ID"]
    monetization_tier = 1
    rpm_note = "Belum ada monetisasi langsung; bagus untuk traffic ke video & affiliate"
    setup_hint = "developers.facebook.com → Threads API → token threads_basic + threads_content_publish"

    def publish(self, draft, caption, dry_run):
        if dry_run:
            return self._dry("Threads: utas teks siap.")
        try:
            req = _requests()
            uid = self._cred("user_id", "THREADS_USER_ID")
            token = self._cred("access_token", "THREADS_ACCESS_TOKEN")
            c = req.post(f"https://graph.threads.net/v1.0/{uid}/threads",
                         data={"media_type": "TEXT", "text": caption[:500], "access_token": token}, timeout=30)
            c.raise_for_status()
            p = req.post(f"https://graph.threads.net/v1.0/{uid}/threads_publish",
                         data={"creation_id": c.json()["id"], "access_token": token}, timeout=30)
            p.raise_for_status()
            return {"platform": self.name, "status": "published", "note": f"Utas terbit (id {p.json().get('id')})."}
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# Webhook (Make / Zapier / n8n / Buffer) – kirim manifest lengkap
# ---------------------------------------------------------------------------
class WebhookPublisher(Publisher):
    name = "webhook"
    label = "Webhook (Make/Zapier/n8n/Buffer)"
    needs = ["UPLOAD_WEBHOOK_URL"]
    monetization_tier = 2
    rpm_note = "Jembatan otomatis ke platform lain (Buffer/Later/Metricool) tanpa kode"
    setup_hint = "Buat skenario webhook di Make/Zapier/n8n → salin URL → UPLOAD_WEBHOOK_URL"

    def publish(self, draft, caption, dry_run):
        vdir = _video_dir(draft)
        if dry_run:
            return self._dry("Webhook: manifest siap dikirim.")
        try:
            from .uploader import prepare_upload_manifest
            manifest = prepare_upload_manifest(vdir)
            hook_url = self._cred("url", "UPLOAD_WEBHOOK_URL")
            r = _requests().post(hook_url, json=manifest, timeout=60)
            r.raise_for_status()
            return {"platform": self.name, "status": "published", "note": f"Manifest terkirim ke webhook (HTTP {r.status_code})."}
        except Exception as exc:
            return self._err(exc)


# ---------------------------------------------------------------------------
# Composio (AI Agent Bridge – 100% opsional via API Key + Connected Account)
# ---------------------------------------------------------------------------
class ComposioPublisher(Publisher):
    name = "composio"
    label = "Composio (AI Agent Bridge)"
    needs = ["COMPOSIO_API_KEY", "COMPOSIO_CONNECTED_ACCOUNT_ID"]
    monetization_tier = 3
    rpm_note = "Jembatan AI Agent (Composio) ke YouTube/TikTok/IG/X tanpa kelola OAuth manual"
    setup_hint = "app.composio.dev → sambungkan akun sosmed → salin API Key + Connected Account ID"

    def publish(self, draft, caption, dry_run):
        vdir = _video_dir(draft)
        if dry_run:
            return self._dry("Composio: payload video & caption siap dikirim.")
        try:
            api_key = self._cred("api_key", "COMPOSIO_API_KEY")
            conn_id = self._cred("connected_account_id", "COMPOSIO_CONNECTED_ACCOUNT_ID")
            action_name = self._cred("action_name", "COMPOSIO_ACTION") or "YOUTUBE_UPLOAD_VIDEO"
            entity_id = self._cred("entity_id", "COMPOSIO_ENTITY_ID") or "default"
            title = _first_title(draft, caption)
            base_url = env("PUBLIC_MEDIA_BASE_URL").rstrip("/")
            video_url = f"{base_url}/{draft['id']}/video-final.mp4" if base_url else str((vdir / "video-final.mp4").resolve())
            payload = {
                "connectedAccountId": conn_id,
                "entityId": entity_id,
                "input": {
                    "title": title[:100],
                    "description": caption[:4900],
                    "caption": caption[:2200],
                    "video_url": video_url,
                    "privacyStatus": env("YOUTUBE_DEFAULT_PRIVACY") or "public",
                },
            }
            r = _requests().post(
                f"https://backend.composio.dev/api/v2/actions/{action_name}/execute",
                headers={"x-api-key": api_key, "Content-Type": "application/json"},
                json=payload,
                timeout=90,
            )
            r.raise_for_status()
            data = r.json() if r.content else {}
            if data.get("successful") is False:
                return self._err(data.get("error") or "Composio action gagal.")
            return {
                "platform": self.name,
                "status": "published",
                "note": f"Terkirim via Composio ({action_name}).",
            }
        except Exception as exc:
            return self._err(exc)


class StudioPublisher(Publisher):
    """LinkedIn, X, Pinterest: pakai Studio/situs resmi sampai OAuth/API resmi terhubung."""

    def __init__(self, name: str, studio: str, tier: int = 1, rpm_note: str = ""):
        self.name = name
        self.label = studio
        self.studio = studio
        self.needs = []
        self.monetization_tier = tier
        self.rpm_note = rpm_note
        self.setup_hint = f"Upload manual lewat {studio} memakai caption dari paket output."

    def ready(self) -> tuple[bool, str]:
        # Bukan API live: selalu manual lewat Studio, jadi jangan diklaim "siap".
        return False, f"manual via {self.studio} (bukan API live)"

    def publish(self, draft, caption, dry_run):
        return {
            "platform": self.name,
            "status": "dry-run" if dry_run else "manual",
            "note": f"Paket siap di data/output/{draft['id']}/. Upload lewat {self.studio}.",
        }


def all_publishers(post_first_comment: bool | None = None) -> list[Publisher]:
    return [
        YouTubePublisher(post_first_comment=post_first_comment),
        TikTokPublisher(),
        FacebookPublisher(),
        InstagramPublisher(),
        ThreadsPublisher(),
        WebhookPublisher(),
        ComposioPublisher(),
        StudioPublisher("x", "X", tier=2, rpm_note="Ads revenue sharing (butuh Premium + 5 juta impresi/3 bln)"),
        StudioPublisher("linkedin", "LinkedIn", tier=1, rpm_note="Tidak ada bagi hasil; untuk personal branding"),
        StudioPublisher("pinterest", "Pinterest", tier=1, rpm_note="Traffic evergreen ke affiliate"),
    ]


def build_publisher_for_account(account: dict, post_first_comment: bool | None = None) -> Publisher:
    """Bangun instance Publisher khusus untuk satu akun dari brankas privat."""
    plat = str(account.get("platform") or "").strip().lower()
    creds = account.get("credentials") or {}
    if plat == "youtube":
        return YouTubePublisher(post_first_comment=post_first_comment, creds=creds)
    if plat == "tiktok":
        return TikTokPublisher(creds=creds)
    if plat == "facebook":
        return FacebookPublisher(creds=creds)
    if plat == "instagram":
        return InstagramPublisher(creds=creds)
    if plat == "threads":
        return ThreadsPublisher(creds=creds)
    if plat == "webhook":
        return WebhookPublisher(creds=creds)
    if plat == "composio":
        return ComposioPublisher(creds=creds)
    raise ValueError(f"Platform '{plat}' tidak mendukung konektor akun.")


SOCIAL_PLATFORMS = ["youtube", "tiktok", "facebook", "instagram", "threads", "x", "linkedin", "pinterest"]


def get_monetization_platforms_status() -> list[dict]:
    """Status koneksi semua platform, diurutkan dari potensi penghasilan tertinggi."""
    rows = []
    for p in all_publishers():
        ok, note = p.ready()
        rows.append({
            "name": p.name,
            "label": p.label or p.name,
            "connected": ok,
            "status_note": note,
            "monetization_tier": p.monetization_tier,
            "rpm_note": p.rpm_note,
            "setup_hint": p.setup_hint,
            "needs": list(p.needs),
            "api": not isinstance(p, StudioPublisher),
        })
    rows.sort(key=lambda r: (-r["monetization_tier"], not r["connected"]))
    return rows


def publish_video_package(
    video_dir: Path,
    platforms: list[str] | None = None,
    live: bool = False,
    post_first_comment: bool = False,
) -> list[dict]:
    """Terbitkan 1 paket video ke banyak platform (default dry-run aman).

    Platform yang sudah pernah terbit untuk video ini dilewati (anti terbit ganda).
    """
    from .queue import already_published, log_published

    video_dir = Path(video_dir)
    vid = video_dir.name
    draft_file = video_dir / "metadata.json"
    draft: dict = {}
    if draft_file.exists():
        try:
            draft = json.loads(draft_file.read_text(encoding="utf-8"))
        except Exception:
            draft = {}
    draft["id"] = vid
    draft.setdefault("title", _read(video_dir / "voice_script.txt").split("\n")[0][:95] or vid)

    wanted = set(platforms) if platforms else None
    results: list[dict] = []
    for pub in all_publishers(post_first_comment=post_first_comment or None):
        if wanted is not None and pub.name not in wanted:
            continue
        if wanted is None and pub.name == "webhook" and not has_key("UPLOAD_WEBHOOK_URL"):
            continue
        if live and already_published(vid, pub.name):
            results.append({"platform": pub.name, "status": "skipped", "note": "Sudah pernah terbit (published.json)."})
            continue
        caption = _read(video_dir / f"caption_{pub.name}.txt") or _read(video_dir / "caption_instagram.txt") or draft["title"]
        ready, note = pub.ready()
        if live and not ready:
            results.append({"platform": pub.name, "status": "not-connected", "note": note})
            continue
        try:
            res = pub.publish(draft, caption, dry_run=not live)
        except Exception as exc:  # jangan sampai 1 platform menjatuhkan yang lain
            res = {"platform": pub.name, "status": "error", "note": str(exc)[:300]}
        results.append(res)
        if live and res.get("status") == "published":
            log_published({
                "id": vid,
                "platform": pub.name,
                "status": "published",
                "url": res.get("url"),
                "at": datetime.now().isoformat(timespec="seconds"),
            })
    return results


def publish_video_to_accounts(
    video_dir: Path,
    accounts: list[dict],
    live: bool = False,
    post_first_comment: bool = False,
    owner_tg_id: str = "",
) -> list[dict]:
    """Terbitkan 1 video ke banyak akun pribadi (mis. 10 akun YouTube Shorts sekaligus).

    Anti terbit ganda per `(video_id, platform:account_id)` sehingga retry hanya mengulang akun yang gagal.
    """
    from .queue import already_published, log_published

    video_dir = Path(video_dir)
    vid = video_dir.name
    draft_file = video_dir / "metadata.json"
    draft: dict = {}
    if draft_file.exists():
        try:
            draft = json.loads(draft_file.read_text(encoding="utf-8"))
        except Exception:
            draft = {}
    draft["id"] = vid
    draft.setdefault("title", _read(video_dir / "voice_script.txt").split("\n")[0][:95] or vid)

    results: list[dict] = []
    for idx, acc in enumerate(accounts):
        plat = str(acc.get("platform") or "").strip().lower()
        acc_id = str(acc.get("account_id") or f"acc{idx}")
        acc_label = str(acc.get("label") or plat)
        dedup_key = f"{plat}:{acc_id}"
        if live and already_published(vid, dedup_key):
            results.append({
                "platform": plat,
                "account_id": acc_id,
                "account_label": acc_label,
                "status": "skipped",
                "note": "Sudah pernah terbit di akun ini.",
            })
            continue
        try:
            pub = build_publisher_for_account(acc, post_first_comment=post_first_comment or None)
        except Exception as exc:
            results.append({
                "platform": plat,
                "account_id": acc_id,
                "account_label": acc_label,
                "status": "error",
                "note": str(exc)[:300],
            })
            continue
        caption = _read(video_dir / f"caption_{plat}.txt") or _read(video_dir / "caption_instagram.txt") or draft["title"]
        ready, note = pub.ready()
        if live and not ready:
            results.append({
                "platform": plat,
                "account_id": acc_id,
                "account_label": acc_label,
                "status": "not-connected",
                "note": note,
            })
            continue
        try:
            res = pub.publish(draft, caption, dry_run=not live)
        except Exception as exc:
            res = {"platform": plat, "status": "error", "note": str(exc)[:300]}
        res["account_id"] = acc_id
        res["account_label"] = acc_label
        results.append(res)
        if live and res.get("status") == "published":
            log_published({
                "id": vid,
                "platform": dedup_key,
                "account_id": acc_id,
                "account_label": acc_label,
                "owner_tg_id": str(owner_tg_id or ""),
                "status": "published",
                "url": res.get("url"),
                "at": datetime.now().isoformat(timespec="seconds"),
            })
        if live and idx < len(accounts) - 1:
            time.sleep(1.5)
    return results
