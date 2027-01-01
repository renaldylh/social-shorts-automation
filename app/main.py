"""CLI utama sistem otomatisasi video Shorts pengetahuan umum (1080p Motion Graphics).
Mendukung:
- Pembuatan naskah & koreografi beat visual cerdas (Groq, Gemini, OpenRouter, DeepSeek, Ollama)
- Mode ketat anti-video-sampah: berhenti dengan panduan jelas jika seluruh provider AI gagal (gunakan `--demo` untuk pratinjau topik kurasi)
- Voiceover neural Microsoft Edge TTS + timestamp kata WordBoundary milidetik (bebas typo)
- Mesin Animasi 2D Motion Graphics 1080x1920 @ 30fps via Remotion (Style 6 - Default)
"""
import argparse
import json
import sys
from datetime import datetime
from pathlib import Path

from .ai import AIProviderError, build_custom_script_data, check_ai_health, generate_script
from .config import ROOT, env, load_config, load_env
from .image_gen import generate_all_scenes_images, generate_cover_image
from .publishers import all_publishers
from .queue import OUTPUT, already_published, approve as do_approve, list_drafts, load_draft, log_published, save_draft, slugify
from .storyboard import captions_for_platform, generate_prompt_markdown, make_scenes
from .video import ANIMATION_STYLES, assemble_video, create_motion_clips_from_images
from .voice import make_voiceover_with_timings

load_env()
CONFIG = load_config()


def cmd_topics(_args):
    topics = json.loads((ROOT / "data" / "topics.json").read_text(encoding="utf-8"))
    print("\n=== DAFTAR TOPIK SHORTS EDUKASI ===")
    for i, t in enumerate(topics, 1):
        print(f"{i:2d}. {t['title']} (Fokus: {t['topic']})")
    print("\nJalankan: python -m app.main auto --topic \"<judul-atau-topik>\"")
    return 0


def cmd_generate(args):
    title = args.topic
    style = getattr(args, "style", 6)
    strict = not getattr(args, "demo", False)
    style_info = ANIMATION_STYLES.get(int(style), ANIMATION_STYLES[6])
    style_name = style_info["name"]

    print(f"\n[1/3] Menghasilkan naskah untuk: '{title}'...")
    script_data = generate_script(args.topic, title, style_name=style_name, strict=strict)

    draft_id = slugify(title)
    draft = {
        "id": draft_id,
        "title": title,
        "topic": args.topic,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "animation_style": style,
        "animation_style_name": style_name,
        "script_data": script_data,
    }
    if web_research_data is not None:
        draft["web_research"] = web_research_data

    print("[2/3] Menyusun storyboard & caption media sosial...")
    draft["scenes"] = make_scenes(draft, style=style)
    draft["captions"] = {p.name: captions_for_platform(draft, p.name) for p in all_publishers() if p.name != "webhook"}

    path = save_draft(draft)
    print(f"[3/3] Draf berhasil dibuat: {draft_id}")
    print(f"- Lokasi file: {path}")
    print(f"- Provider AI: {script_data.get('_ai', 'unknown')}")
    print(f"- Hook: \"{script_data.get('hook', '')}\"")
    print(f"- Gaya Visual: {style_name}")
    print(f"\nLangkah berikutnya:")
    print(f"1. Periksa/edit file draf: {path}")
    print(f"2. Setujui draf: python -m app.main approve {draft_id}")
    return 0


def cmd_list(_args):
    drafts = list_drafts()
    if not drafts:
        print("Belum ada draf. Buat dengan: python -m app.main generate --topic \"...\"")
        return 0
    print("\n=== DAFTAR DRAF & STATUS ===")
    for d in drafts:
        print(f"[{d['_status'].upper():8s}] {d['id']} — {d['title']}")
    return 0


def cmd_approve(args):
    path = do_approve(args.id)
    print(f"\n[OK] Draf disetujui: {path}")
    print(f"Langkah berikutnya:")
    print(f"- Buat paket upload & suara: python -m app.main publish {args.id} --dry-run")
    return 0


def build_output_package(draft: dict, rate_override: str | None = None, generate_pil_cover: bool = True, language: str = "id") -> tuple[Path, list[dict]]:
    out = OUTPUT / draft["id"]
    out.mkdir(parents=True, exist_ok=True)

    (out / "metadata.json").write_text(json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8")
    (out / "voice_script.txt").write_text(draft["script_data"]["script"], encoding="utf-8")

    for platform, caption in draft["captions"].items():
        (out / f"caption_{platform}.txt").write_text(caption, encoding="utf-8")

    (out / "prompts_for_video_ai.md").write_text(generate_prompt_markdown(draft), encoding="utf-8")

    storyboard = "\n\n".join(
        f"Scene {s['scene']} ({s['duration_seconds']} dtk)\nVisual: {s['visual_prompt']}\nTeks layar: {s['on_screen_text']}"
        for s in draft["scenes"]
    )
    (out / "storyboard.md").write_text(storyboard, encoding="utf-8")

    if generate_pil_cover:
        try:
            generate_cover_image(draft["title"], draft["script_data"]["hook"], out / "cover.jpg")
        except Exception as exc:
            print(f"[Cover] Catatan: {exc}")

    print("Memproses voiceover audio + WordBoundary timestamps...")
    from .voice import _split_sentences_for_tts
    beat_speakers: list[str] = []
    beats = draft.get("script_data", {}).get("beats") or []
    for b in beats:
        if isinstance(b, dict) and b.get("narration_segment"):
            sp = b.get("speaker") or ""
            n_sent = len(_split_sentences_for_tts(str(b["narration_segment"]), max_chars=900))
            beat_speakers.extend([sp] * max(1, n_sent))

    voice_status, word_timings = make_voiceover_with_timings(
        draft["script_data"]["script"],
        out / "voiceover.mp3",
        rate_override=rate_override,
        beat_speakers=beat_speakers if any(beat_speakers) else None,
        language=language,
    )
    (out / "voice_status.txt").write_text(voice_status, encoding="utf-8")
    return out, word_timings


def cmd_prompts(args):
    draft = load_draft(args.id)
    md = generate_prompt_markdown(draft)
    print("\n" + md)
    return 0


def cmd_publish(args):
    draft = load_draft(args.id)
    is_approved = (ROOT / "data" / "approved" / f"{args.id}.json").exists()
    if args.live and not is_approved:
        print("DITOLAK: draf belum disetujui (approved). Jalankan: python -m app.main approve " + args.id)
        return 2

    out, _timings = build_output_package(draft)
    voice_status = (out / "voice_status.txt").read_text(encoding="utf-8")
    print(f"\n[OK] Paket output siap di: {out}")
    print(f"- Status Suara: {voice_status}")
    print(f"- Panduan Prompt Video AI: {out / 'prompts_for_video_ai.md'}")
    print(f"- Naskah Narasi: {out / 'voice_script.txt'}")

    results = []
    print("\n=== STATUS PUBLISHER ===")
    for pub in all_publishers():
        if pub.name not in CONFIG["platforms"] or not CONFIG["platforms"][pub.name].get("enabled", True):
            continue
        if already_published(args.id, pub.name):
            print(f"- {pub.name:10s}: dilewati, sudah pernah diterbitkan (cek published.json)")
            continue
        ready, note = pub.ready()
        if args.live and not ready:
            print(f"- {pub.name:10s}: dilewati, {note}")
            continue
        result = pub.publish(draft, draft["captions"].get(pub.name) or captions_for_platform(draft, pub.name), dry_run=not args.live)
        results.append(result)
        print(f"- {pub.name:10s}: [{result['status']}] -> {result['note']}")
        if args.live and result["status"] == "published":
            log_published({"id": args.id, "platform": pub.name, "status": "published", "at": datetime.now().isoformat(timespec="seconds")})

    if not args.live:
        print("\nMode dry-run selesai. Semua paket caption dan naskah telah siap di folder output.")
    return 0


def cmd_assemble(args):
    clips_dir = Path(args.clips)
    clips = sorted(p for p in clips_dir.glob("*.mp4") if "final" not in p.name)
    narration = Path(args.narration)
    script_text = Path(args.script).read_text(encoding="utf-8") if args.script else ""
    if not script_text:
        print("DITOLAK: --script (voice_script.txt) wajib agar subtitle sinkron dengan narasi suara.")
        return 2

    style = getattr(args, "style", 6)
    style_name = ANIMATION_STYLES.get(int(style), ANIMATION_STYLES[6])["name"]
    info = assemble_video(clips, narration, script_text, Path(args.output))
    info["animation_style"] = style
    info["animation_style_name"] = style_name

    print("\n[SUKSES] VIDEO FINAL BERHASIL DIRAKIT!")
    print(f"- File Output: {info['output']}")
    print(f"- Durasi: {info['duration_seconds']:.2f} detik (Narasi: {info['narration_seconds']:.2f} dtk)")
    print(f"- Gaya Visual: Opsi {style} ({style_name})")
    return 0


def cmd_auto(args):
    print("\n========================================================")
    print("  MEMULAI PIPELINE SHORTS OTOMATIS 1080p")
    print("========================================================")
    title = args.topic
    style = int(getattr(args, "style", 6))
    strict = not getattr(args, "demo", False)
    style_info = ANIMATION_STYLES.get(style, ANIMATION_STYLES[6])
    style_name = style_info["name"]
    custom_script = getattr(args, "custom_script", None)
    custom_instructions = getattr(args, "custom_instructions", "")
    language = str(getattr(args, "language", "id") or "id").strip().lower()
    if language not in ("id", "en", "zh", "ja"):
        language = "id"

    if style in (6, 9):
        from .remotion_bridge import is_remotion_available
        if not is_remotion_available():
            raise RuntimeError(
                "Mesin Remotion 1080p belum terpasang (node / remotion_engine/node_modules tidak ditemukan)."
            )

    web_research_data = None
    if style == 34:
        from .web_footage import fetch_web_research_data
        print(f"\n[Riset Web] Mengumpulkan fakta & sumber internet untuk: '{args.topic}'...")
        web_research_data = fetch_web_research_data(args.topic, language=language)
        if web_research_data.get("facts_text"):
            src_names = ", ".join(s.get("source", "Web") for s in (web_research_data.get("sources") or [])[:3])
            print(f"[Riset Web] Ditemukan fakta dari: {src_names}")
            custom_instructions = (
                (custom_instructions + "\n\n" if custom_instructions.strip() else "")
                + "FAKTA INTERNET TERVERIFIKASI (gunakan sebagai landasan utama naskah):\n"
                + web_research_data["facts_text"]
            )
        if "GAYA VOICE CERITA" not in custom_instructions:
            custom_instructions = (
                (custom_instructions + "\n\n" if custom_instructions.strip() else "")
                + "GAYA VOICE CERITA (WAJIB — BUKAN ANIMASI):\n"
                + "- Tulis naskah seperti pendongeng dokumenter nyata yang hangat, mengalir, dan enak didengar (bukan daftar poin/slide kaku).\n"
                + "- Alur 4 babak alami: (1) pembuka cerita penuh rasa ingin tahu, (2) latar kisah & fakta nyata dari internet, (3) puncak/twist mengejutkan, (4) penutup reflektif yang membekas.\n"
                + "- Gunakan kalimat visual alami yang cocok dipasangkan dengan rekaman video/foto asli dari internet."
            )

    if custom_script and custom_script.strip():
        print(f"\n[Langkah 1/5] Menggunakan naskah kustom pengguna untuk: '{title}'...")
        script_data = build_custom_script_data(title, custom_script, custom_hook=getattr(args, "custom_hook", ""))
    else:
        print(f"\n[Langkah 1/5] Menghasilkan naskah & koreografi beat ({language.upper()}) untuk: '{title}'...")
        script_data = generate_script(
            args.topic,
            title,
            style_name=style_name,
            custom_instructions=custom_instructions,
            strict=strict,
            duration_mode=getattr(args, "duration_mode", "auto"),
            language=language,
        )

    # Normalisasi angka -> kata lisan khusus Style 9 (aturan 3D Engineering untuk sinkronisasi 1:1)
    if style == 9 and script_data.get("script"):
        from .engineering_3d import normalize_numbers_for_tts
        script_data["script"] = normalize_numbers_for_tts(str(script_data["script"]))

    draft_id = slugify(title)
    draft = {
        "id": draft_id,
        "title": title,
        "topic": args.topic,
        "language": language,
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "animation_style": style,
        "animation_style_name": style_name,
        "script_data": script_data,
    }
    if web_research_data is not None:
        draft["web_research"] = web_research_data

    print("[Langkah 2/5] Menyusun metadata scene & caption sosial media...")
    draft["scenes"] = make_scenes(draft, style=style)
    draft["captions"] = {p.name: captions_for_platform(draft, p.name) for p in all_publishers() if p.name != "webhook"}
    save_draft(draft)
    try:
        do_approve(draft_id)
    except Exception:
        pass

    configured_rate = env("EDGE_TTS_RATE").strip()
    rate_override = None
    if style in (6, 7, 8) and configured_rate in ("", "+0%", "0%"):
        rate_override = env("EXPLAINER_TTS_RATE").strip() or "+12%"
    elif style == 34 and configured_rate in ("", "+0%", "0%"):
        rate_override = env("STORY_TTS_RATE").strip() or "-2%"

    print(f"[Langkah 3/5] Menyiapkan paket output & memproses suara natural ({language.upper()})...")
    out_dir, word_timings = build_output_package(
        draft,
        rate_override=rate_override,
        generate_pil_cover=(style not in (1, 2, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 33, 34)),
        language=language,
    )

    final_video = out_dir / "video-final.mp4"
    narration_path = out_dir / "voiceover.mp3"
    script_text = draft["script_data"]["script"]

    if style in (1, 2, 9):
        from .blender_cinema import assemble_blender_cinema_short
        from .remotion_bridge import assemble_engineering_3d_short, resolve_preset
        preset = resolve_preset("fast" if getattr(args, "fast", False) else getattr(args, "preset", None))
        forced_theme = "diorama" if style == 1 else ("anime" if style == 2 else "auto")
        print(f"\n[Langkah 4/5 & 5/5] Merender 3D Blender Cinema (ZeroGPU H200, theme={forced_theme}, preset={preset})...")
        try:
            info = assemble_blender_cinema_short(
                draft=draft,
                out_dir=out_dir,
                narration_path=narration_path,
                word_timings=word_timings,
                final_video_path=final_video,
                style=style,
                preset=preset,
                theme=forced_theme,
            )
        except Exception as cinema_exc:
            if style == 9:
                print(f"[Blender Cinema] Fallback ke Three.js 3D lokal ({cinema_exc})")
                info = assemble_engineering_3d_short(
                    draft=draft,
                    out_dir=out_dir,
                    narration_path=narration_path,
                    word_timings=word_timings,
                    final_video_path=final_video,
                    scale=1.0,
                    preset=preset,
                )
            else:
                raise
    elif style == 6:
        from .remotion_bridge import assemble_explainer_short, resolve_preset
        preset = resolve_preset("fast" if getattr(args, "fast", False) else getattr(args, "preset", None))
        label = "720p @ 24fps (FAST)" if preset == "fast" else f"1080p @ 30fps ({preset.upper()})"
        print(f"\n[Langkah 4/5 & 5/5] Merender Motion Graphics 2D {label} (Remotion)...")
        info = assemble_explainer_short(
            draft=draft,
            out_dir=out_dir,
            narration_path=narration_path,
            word_timings=word_timings,
            final_video_path=final_video,
            scale=1.0,
            preset=preset,
        )
    elif style in (7, 8, 11, 12, 13, 14, 15, 16, 17, 18, 19, 20, 21, 22, 23, 24, 25, 26, 27, 28, 29, 30, 31, 32, 33):
        from .html_studio import assemble_html_studio_short
        from .html_templates import TEMPLATE_STYLE_TO_MODE
        from .remotion_bridge import resolve_preset
        preset = resolve_preset("fast" if getattr(args, "fast", False) else getattr(args, "preset", None))
        mode_map = {
            7: "html_whiteboard",
            8: "html_stickman",
            11: "html_diorama",
            12: "html_infografis",
            22: "html_nala_3d",
            23: "html_dinamis",
            24: "html_rube",
            25: "html_morph",
            26: "html_fpv",
            27: "html_popup",
            28: "html_origami",
            29: "html_dapur",
            30: "html_siklus",
            31: "html_platformer",
            32: "html_tutorial",
            33: "html_hybrid_25d",
            **TEMPLATE_STYLE_TO_MODE,
        }
        mode = mode_map[style]
        print(f"\n[Langkah 4/5 & 5/5] Merakit & merekam HTML Studio dinamis AI ({mode}, preset={preset})...")
        info = assemble_html_studio_short(
            draft=draft,
            out_dir=out_dir,
            narration_path=narration_path,
            word_timings=word_timings,
            final_video_path=final_video,
            mode=mode,
            preset=preset,
            aspect_ratio=getattr(args, "aspect_ratio", "9:16"),
            character=getattr(args, "character", "nala"),
            thumb_theme=getattr(args, "thumb_theme", "auto"),
            language=language,
        )
    elif style == 34:
        from .web_footage import assemble_web_footage_short
        from .remotion_bridge import resolve_preset
        preset = resolve_preset("fast" if getattr(args, "fast", False) else getattr(args, "preset", None))
        print(f"\n[Langkah 4/5 & 5/5] Merakit Video Data Internet (klip & foto asli + riset web, preset={preset})...")
        info = assemble_web_footage_short(
            draft=draft,
            out_dir=out_dir,
            narration_path=narration_path,
            word_timings=word_timings,
            final_video_path=final_video,
            preset=preset,
            aspect_ratio=getattr(args, "aspect_ratio", "9:16"),
            language=language,
        )
    elif style == 5:
        from .remotion_bridge import assemble_remotion_short, is_remotion_available
        if not is_remotion_available():
            raise RuntimeError("Remotion engine belum terpasang untuk Style 5.")
        print("\n[Langkah 4/5 & 5/5] Mengaktifkan Mesin 3D Three.js Remotion...")
        assemble_remotion_short(out_dir, narration_path, script_text, final_video, frames_limit=300, scale=0.5)
        from .video import _duration
        info = {"output": final_video, "duration_seconds": _duration(final_video)}
    else:
        print(f"[Langkah 4/5] Mengunduh 4 gambar visual AI (Gaya: {style_name})...")
        images_dir = out_dir / "images"
        allow_fb = bool(getattr(args, "allow_image_fallback", False))
        images = generate_all_scenes_images(draft["scenes"], images_dir, style=style, allow_fallback=allow_fb)
        if not images:
            raise RuntimeError("Tidak dapat mengunduh gambar AI untuk scene.")

        print("[Langkah 5/5] Membuat gerakan kamera sinematik (Ken Burns) & merakit video...")
        clips_dir = out_dir / "clips"
        clips = create_motion_clips_from_images(images, draft["scenes"], clips_dir)
        scene_durs = [float(s.get("duration_seconds", 5)) for s in draft["scenes"]]
        info = assemble_video(
            clips, narration_path, script_text, final_video,
            include_bgm=True, include_sfx=True, scene_durations=scene_durs
        )

    from .uploader import generate_affiliate_and_thread_assets, prepare_upload_manifest
    from .carousel import generate_carousel_slides
    from .analytics import record_production_event
    from .multilang import export_global_variants

    carousel_slides = []
    try:
        carousel_slides = generate_carousel_slides(out_dir, title, draft["script_data"], use_3d=False)
    except Exception as exc:
        print(f"[Peringatan Carousel]: {exc}")

    try:
        generate_affiliate_and_thread_assets(out_dir, title, draft["script_data"])
        prepare_upload_manifest(out_dir)
    except Exception as exc:
        print(f"[Peringatan Uploader] Gagal menyusun manifest upload: {exc}")

    global_dub = getattr(args, "global_dub", False)
    langs_used = ["id"]
    if global_dub:
        try:
            print("\n[Global Exporter] Menghasilkan varian US English & Spanish...")
            res_global = export_global_variants(out_dir, draft, languages=["en", "es"])
            langs_used.extend(list(res_global.keys()))
        except Exception as exc:
            print(f"[Peringatan Global Exporter]: {exc}")

    audit = {}
    try:
        from .analytics import analyze_video_package
        audit = analyze_video_package(out_dir)
    except Exception as exc:
        print(f"[Peringatan Audit]: {exc}")

    try:
        record_production_event(
            out_dir.name, title, category=draft.get("topic", "sains"), languages=langs_used,
            render_seconds=info.get("render_seconds"),
            duration_sec=info.get("duration_seconds"),
            viral_score=audit.get("viral_score"),
            preset=info.get("preset"),
        )
    except Exception:
        pass

    print("\n========================================================")
    print("  [SUKSES] VIDEO SHORTS FINAL BERHASIL DIRAKIT PENUH!")
    print("========================================================")
    print(f"- File Video Final: {info['output']}")
    print(f"- Resolusi        : {info.get('resolution', '720x1280')} @ {info.get('fps', 25)}fps")
    print(f"- Durasi Video    : {info['duration_seconds']:.2f} detik")
    if info.get("render_seconds") is not None:
        print(f"- Waktu Render    : {info['render_seconds']:.1f} detik (preset {info.get('preset')})")
    if audit:
        print(f"- Skor Viral      : {audit.get('viral_score')}/100")
    print(f"- Total Beat      : {info.get('beat_count', len(draft['scenes']))} segmen")
    print(f"- Photo Carousel  : {len(carousel_slides)} Slide PNG di {out_dir / 'carousel'}")
    print(f"- Cover Thumbnail : {out_dir / 'cover.jpg'}")
    print(f"- Gaya Visual     : Opsi {style} ({style_name})")
    print(f"- Folder Paket    : {out_dir}")
    print("========================================================\n")
    return out_dir


def cmd_batch(args):
    """Buat beberapa video Shorts sekaligus secara batch otomatis."""
    from .radar import get_curated_knowledge_bank, fetch_wikipedia_did_you_know, fetch_google_trends_id
    from .uploader import schedule_weekly_batch

    count = getattr(args, "count", 3)
    is_weekly = getattr(args, "weekly", False) or count >= 21
    if is_weekly:
        count = 21

    print(f"\n========================================================")
    print(f"  MEMULAI BATCH GENERATOR: {count} VIDEO OTOMATIS SEKALIGUS")
    if is_weekly:
        print(f"  [MODE PABRIK 7 HARI]: Dijadwalkan ke Jam Emas FYP (07:30, 12:15, 19:45 WIB)")
    print(f"========================================================")

    pool = []
    try:
        wiki_items = fetch_wikipedia_did_you_know(limit=7)
        pool.extend([w["title"] for w in wiki_items])
    except Exception:
        pass

    try:
        trends = fetch_google_trends_id(limit=5)
        pool.extend(trends)
    except Exception:
        pass

    curated = get_curated_knowledge_bank()
    pool.extend([c["title"] for c in curated])

    topics_file = ROOT / "data" / "topics.json"
    if topics_file.exists():
        try:
            t_data = json.loads(topics_file.read_text(encoding="utf-8"))
            pool.extend([t["title"] for t in t_data])
        except Exception:
            pass

    seen = set()
    unique_topics = []
    for t in pool:
        if t and t not in seen:
            seen.add(t)
            unique_topics.append(t)

    class _BatchArgs:
        def __init__(self, topic, style=6, demo=False, preset=None, fast=False):
            self.topic = topic
            self.style = style
            self.demo = demo
            self.preset = preset
            self.fast = fast

    created_dirs = []
    for idx in range(count):
        topic = unique_topics[idx % len(unique_topics)]
        print(f"\n>>> [BATCH {idx+1}/{count}] Memproses: \"{topic}\"")
        a = _BatchArgs(topic, style=getattr(args, "style", 6), demo=getattr(args, "demo", False),
                       preset=getattr(args, "preset", None), fast=getattr(args, "fast", False))
        try:
            res_dir = cmd_auto(a)
            if res_dir and isinstance(res_dir, Path) and (res_dir / "video-final.mp4").exists():
                created_dirs.append(res_dir)
        except Exception as exc:
            print(f"[Peringatan Batch] Gagal merakit topik '{topic}': {exc}")

    if created_dirs and is_weekly:
        print("\n[Penjadwalan] Mengatur antrean 7 hari (07:30, 12:15, 19:45 WIB)...")
        schedule_weekly_batch(created_dirs)

    print(f"\n========================================================")
    print(f"  BATCH SELESAI: {len(created_dirs)}/{count} Video Berhasil Dibuat!")
    print(f"  Lokasi Output : {OUTPUT}")
    print(f"  Antrean Jadwal: data/upload_queue.json")
    print(f"========================================================\n")
    return 0


def cmd_status(_args):
    from .remotion_bridge import is_remotion_available

    drafts = list_drafts()
    health = check_ai_health()
    remotion_ok = is_remotion_available()

    print("\n=== STATUS SISTEM SHORTS AUTOMATION (1080p MOTION GRAPHICS) ===")
    print(f"AI Provider Aktif    : {health['active_provider']} ({health['model']})")
    print(f"Endpoint AI          : {health['base_url']}")
    print(f"Key Cloud Tersedia   : {', '.join(health['configured_providers']) or 'Belum ada'}")
    print(f"Model Lokal          : {health['local_llm'] or 'Tidak aktif'}")
    print(f"Status AI Naskah     : {'SIAP' if health['ready'] else 'BELUM SIAP'} — {health['guidance']}")
    print(f"Remotion 1080p Engine: {'SIAP (1080x1920 @ 30fps)' if remotion_ok else 'BELUM SIAP'}")
    print(f"Suara & Timestamp    : Microsoft Edge TTS + WordBoundary (Gratis)")
    print(f"Total Draf Pending   : {sum(1 for d in drafts if d['_status'] == 'draft')}")
    print(f"Total Draf Approved  : {sum(1 for d in drafts if d['_status'] == 'approved')}")
    print("\nKesiapan Platform:")
    for pub in all_publishers():
        ready, note = pub.ready()
        print(f"- {pub.name:10s}: {'SIAP' if ready else note}")
    return 0


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Sistem Otomatisasi Shorts Motion Graphics 1080p")
    sub = parser.add_subparsers(dest="cmd", required=True)

    sub.add_parser("topics")

    g = sub.add_parser("generate")
    g.add_argument("--topic", required=True, help="Topik atau judul pertanyaan Shorts")
    g.add_argument("--style", type=int, default=6, choices=[1, 2, 3, 4, 5, 6],
                   help="6: Motion Graphics 2D 1080p (Default), 1..5: Legacy/3D")
    g.add_argument("--demo", action="store_true", help="Izinkan naskah kurasi demo offline saat API AI tidak tersedia")

    sub.add_parser("list")

    a = sub.add_parser("approve")
    a.add_argument("id")

    pm = sub.add_parser("prompts")
    pm.add_argument("id", help="ID draf untuk mencetak panduan prompt AI video")

    p = sub.add_parser("publish")
    p.add_argument("id")
    p.add_argument("--live", action="store_true")
    p.add_argument("--dry-run", action="store_true")

    sub.add_parser("status")

    asm = sub.add_parser("assemble")
    asm.add_argument("--clips", required=True, help="Folder berisi klip scene .mp4")
    asm.add_argument("--narration", required=True, help="File voiceover .mp3")
    asm.add_argument("--script", required=True, help="File voice_script.txt")
    asm.add_argument("--output", required=True, help="File video final .mp4")
    asm.add_argument("--style", type=int, default=6, choices=[1, 2, 3, 4, 5, 6])

    auto_p = sub.add_parser("auto", help="Jalankan otomatisasi penuh 1 klik dari naskah sampai video final 1080p")
    auto_p.add_argument("--topic", required=True, help="Topik atau judul pertanyaan Shorts")
    auto_p.add_argument("--style", type=int, default=6, choices=[1, 2, 3, 4, 5, 6],
                        help="6: Motion Graphics 2D Viral 1080p (Default), 1..5: Gaya lama")
    auto_p.add_argument("--global-dub", action="store_true", help="Otomatis hasilkan video varian US English & Spanish")
    auto_p.add_argument("--demo", action="store_true", help="Pakai naskah kurasi demo offline jika API AI belum diisi")
    auto_p.add_argument("--fast", action="store_true", help="Render cepat 720p @ 24fps (~3x lebih cepat)")
    auto_p.add_argument("--preset", choices=["fast", "balanced", "ultra"], default=None,
                        help="Preset render: fast (720p), balanced (1080p, default), ultra (1080p kualitas maks)")

    batch_p = sub.add_parser("batch", help="Jalankan pembuatan beberapa video sekaligus")
    batch_p.add_argument("--count", type=int, default=3, help="Jumlah video yang ingin dibuat (default: 3)")
    batch_p.add_argument("--style", type=int, default=6, choices=[1, 2, 3, 4, 5, 6])
    batch_p.add_argument("--weekly", action="store_true", help="Buat 21 video untuk 7 hari dan jadwalkan ke jam emas FYP")
    batch_p.add_argument("--demo", action="store_true", help="Izinkan naskah kurasi demo offline")
    batch_p.add_argument("--fast", action="store_true", help="Render cepat 720p @ 24fps")
    batch_p.add_argument("--preset", choices=["fast", "balanced", "ultra"], default=None)

    sub.add_parser("telegram", help="Jalankan Telegram Studio Bot (polling)")

    args = parser.parse_args(argv)
    try:
        if args.cmd == "telegram":
            from .telegram_bot import main as telegram_main
            telegram_main()
            return 0
        if args.cmd == "auto":
            res = cmd_auto(args)
            return 0 if res else 1
        elif args.cmd == "batch":
            return cmd_batch(args)
        elif args.cmd == "topics":
            return cmd_topics(args)
        elif args.cmd == "generate":
            return cmd_generate(args)
        elif args.cmd == "list":
            return cmd_list(args)
        elif args.cmd == "approve":
            return cmd_approve(args)
        elif args.cmd == "prompts":
            return cmd_prompts(args)
        elif args.cmd == "publish":
            args.live = bool(args.live and not args.dry_run)
            return cmd_publish(args)
        elif args.cmd == "status":
            return cmd_status(args)
        elif args.cmd == "assemble":
            return cmd_assemble(args)
    except AIProviderError as exc:
        print(f"\n[BERHENTI] {exc}", file=sys.stderr)
        return 2
    except Exception as exc:
        print(f"\n[ERROR] {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
