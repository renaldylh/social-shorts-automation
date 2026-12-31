import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.ai import get_ai_config  # noqa: E402
from app.prompts import fallback_script  # noqa: E402
from app.queue import slugify  # noqa: E402
from app.storyboard import captions_for_platform, generate_prompt_markdown, make_scenes  # noqa: E402
from app.subtitles import extract_word_timestamps, make_karaoke_ass, phrase_timings, split_phrases  # noqa: E402
from app.video import find_font  # noqa: E402
from app.voice import split_text  # noqa: E402
from app.radar import get_curated_knowledge_bank, get_random_viral_idea  # noqa: E402
from app.quiz import is_quiz_topic, build_quiz_script  # noqa: E402
from app.infographics import detect_statistics  # noqa: E402
from app.audio_assets import ensure_audio_assets, detect_contextual_sfx  # noqa: E402
from app.splitscreen import ASSETS_SPLIT_DIR  # noqa: E402
from app.mascot import ensure_mascot_sprites  # noqa: E402
from app.multilang import translate_script_content, get_voice_for_language  # noqa: E402
from app.uploader import prepare_upload_manifest  # noqa: E402


def test_captions():
    draft = {"title": "Kenapa X?", "script_data": {"hook": "Kenapa X?", "closing": "Selesai.", "facts": ["fakta 1"]}}
    assert captions_for_platform(draft, "instagram")
    assert len(captions_for_platform(draft, "x")) <= 280
    assert captions_for_platform(draft, "tiktok")
    assert captions_for_platform(draft, "youtube")


def test_prompts_and_scenes():
    fb = fallback_script("Kenapa air kloset sengaja disisain?", "Kenapa air kloset sengaja disisain?")
    assert "hook" in fb
    assert "script" in fb
    assert len(fb["facts"]) >= 1

    draft = {
        "id": "test-slug",
        "title": "Kenapa air kloset sengaja disisain?",
        "topic": "air kloset",
        "animation_style": 1,
        "script_data": fb,
    }
    scenes = make_scenes(draft, style=1)
    assert len(scenes) == 4
    assert scenes[0]["scene"] == 1
    assert "visual_prompt" in scenes[0]

    draft["scenes"] = scenes
    md = generate_prompt_markdown(draft)
    assert "PANDUAN PROMPT VIDEO AI" in md
    assert "SCENE 1" in md


def test_subtitles():
    text = "Halo ini tes subtitle pendek. Apakah ini bisa berjalan dengan lancar dan baik?"
    phrases = split_phrases(text)
    assert len(phrases) >= 1
    assert all(len(p) <= 45 for p in phrases)

    timings = phrase_timings(phrases, 10.0)
    assert len(timings) == len(phrases)
    assert timings[0][0] < timings[0][1]


def test_karaoke_ass():
    script = "Kenapa AC tidak dingin? Ternyata ini penyebab utamanya!"
    words = extract_word_timestamps(None, script_text=script, total_seconds=5.0)
    assert len(words) > 0
    assert words[0]["word"] == "Kenapa"
    assert words[0]["start"] < words[0]["end"]

    test_ass_file = ROOT / "data" / "test_karaoke_smoke.ass"
    try:
        make_karaoke_ass(words, test_ass_file)
        assert test_ass_file.exists()
        content = test_ass_file.read_text(encoding="utf-8")
        assert "[Script Info]" in content
        assert "Style: Hormozi" in content
        assert "Dialogue:" in content
        assert "\\c&H0000FFFF&" in content
        assert "\\fscx115\\fscy115" in content
    finally:
        test_ass_file.unlink(missing_ok=True)


def test_voice_split():
    long_text = "Kalimat pertama. " * 30
    chunks = split_text(long_text, max_chars=200)
    assert len(chunks) > 1
    assert all(len(c) <= 200 for c in chunks)


def test_find_font():
    font = find_font()
    assert Path(font).exists()


def test_ai_config_and_slugify():
    base_url, model, _key = get_ai_config()
    assert base_url
    assert model
    assert slugify("Kenapa Air Kloset Sengaja Disisain?") == "kenapa-air-kloset-sengaja-disisain"


def test_radar_and_quiz():
    ideas = get_curated_knowledge_bank()
    assert len(ideas) >= 30
    prop_ideas = get_curated_knowledge_bank("properti")
    biz_ideas = get_curated_knowledge_bank("bisnis")
    assert len(prop_ideas) >= 10
    assert len(biz_ideas) >= 10
    assert any("tusuk sate" in x["title"].lower() for x in prop_ideas)
    random_idea = get_random_viral_idea()
    assert "title" in random_idea

    assert is_quiz_topic("Kuis 3 detik: Manakah yang lebih cepat?")
    assert not is_quiz_topic("Tutorial memasak telur dadar")

    quiz_script = build_quiz_script("Pilihan mana?", "A", "B", "A", "Karena A lebih akurat")
    assert "hook" in quiz_script
    assert len(quiz_script["facts"]) == 3


def test_infographics_and_sfx():
    stats = detect_statistics("Sebanyak 98.4% orang tidak tahu kalau suhu mobil bisa 60 derajat!")
    assert "98.4%" in stats
    assert any("60 derajat" in s for s in stats)

    words = [
        {"word": "uang", "start": 1.2, "end": 1.5},
        {"word": "salah", "start": 3.0, "end": 3.4},
        {"word": "rahasia", "start": 5.0, "end": 5.5},
    ]
    sfx_events = detect_contextual_sfx(words)
    assert len(sfx_events) == 3
    assert sfx_events[0][1] == "kaching"
    assert sfx_events[1][1] == "buzzer"
    assert sfx_events[2][1] == "ding"

    assets = ensure_audio_assets()
    assert "bgm" in assets
    assert "whoosh" in assets
    assert "ding" in assets
    assert "kaching" in assets
    assert "buzzer" in assets
    assert "tick" in assets


def test_new_pro_features():
    # 1. Test mascot sprites
    closed_p, open_p = ensure_mascot_sprites()
    assert closed_p.exists()
    assert open_p.exists()

    # 2. Test multilang voices
    assert get_voice_for_language("en") == "en-US-ChristopherNeural"
    assert get_voice_for_language("es") == "es-ES-AlvaroNeural"
    assert get_voice_for_language("id") == "id-ID-ArdiNeural"
    trans = translate_script_content("Kuis 3 detik!", target_lang="en")
    assert len(trans) > 0

    # 3. Test Hermes, GLM-4, and Qwen in DEFAULT_PROVIDERS
    from app.ai import DEFAULT_PROVIDERS
    assert "hermes" in DEFAULT_PROVIDERS
    assert "hermes3" in DEFAULT_PROVIDERS["hermes-ollama"]["model"]
    assert "huggingface" in DEFAULT_PROVIDERS
    assert "glm-4" in DEFAULT_PROVIDERS
    assert "qwen-2.5" in DEFAULT_PROVIDERS
    assert "deepseek-r1" in DEFAULT_PROVIDERS

    # Test B-roll contextual keyword extraction
    from app.broll import extract_keywords_from_scene
    kw = extract_keywords_from_scene({"visual_prompt": "Vertical short video showing human brain neuroscience macro"})
    assert "brain" in kw or "neuroscience" in kw or len(kw) > 0

    # 4. Test Telegram agent initialization without crashing
    from app.telegram_bot import TelegramShortsAgent
    agent = TelegramShortsAgent(token="dummy_token_test")
    kb = agent.get_main_keyboard()
    assert "inline_keyboard" in kb
    assert len(kb["inline_keyboard"]) >= 2

    # 5. Test Wikipedia Radar Scraper
    from app.radar import fetch_wikipedia_did_you_know
    wiki_facts = fetch_wikipedia_did_you_know(limit=3)
    assert len(wiki_facts) > 0
    assert "title" in wiki_facts[0]

    # 6. Test Affiliate & Thread Generator
    from app.uploader import generate_affiliate_and_thread_assets, schedule_weekly_batch
    test_dir = ROOT / "data" / "output" / "test_smoke_pkg"
    test_dir.mkdir(parents=True, exist_ok=True)
    try:
        pinned, thread = generate_affiliate_and_thread_assets(
            test_dir, "Kenapa Kloset Disisain Air?",
            {"hook": "Kenapa air kloset?", "facts": ["Fakta A", "Fakta B"], "twist": "Twist C", "closing": "Closing D"}
        )
        assert pinned.exists()
        assert "REKOMENDASI PRODUK" in pinned.read_text(encoding="utf-8")
        assert thread.exists()
        assert "THREAD FAKTA" in thread.read_text(encoding="utf-8")

        # 7. Test Seamless Infinite Loop in fallback
        fb = fallback_script("Kenapa kloset tidak habis?", "Kenapa kloset?")
        assert "..." in fb["closing"] or "alasan" in fb["closing"].lower() or "rahasia" in fb["closing"].lower()

        # 8. Test Carousel Slide Generation (fast fallback inside smoke test; 3D HTML tested in test_3d_carousel_upgrade)
        from app.carousel import generate_carousel_slides
        slides = generate_carousel_slides(
            test_dir / "carousel",
            "Kenapa Kloset Disisain Air?",
            {"hook": "Kenapa kloset ada airnya?", "facts": ["Mencegah bau got", "Menahan gas metana"], "twist": "Ditemukan abad 18", "closing": "Jangan dikuras!"},
            use_3d=False,
        )
        assert len(slides) == 6
        assert all(s.exists() for s in slides)

        # 9. Test Analytics & Sequel Generation
        from app.analytics import record_production_event, get_analytics_summary, generate_sequel_topic, format_daily_dispatch_report
        record_production_event("test_smoke_slug", "Kenapa Kloset Disisain Air?", category="sains", languages=["id", "en"])
        summary = get_analytics_summary()
        assert summary["total_productions"] >= 1
        sequel = generate_sequel_topic("Kenapa Kloset Disisain Air?")
        title = sequel.get("sequel_title", str(sequel)) if isinstance(sequel, dict) else str(sequel)
        assert "Part 2" in title or "Bagian 2" in title or len(title) > 10
        report = format_daily_dispatch_report()
        assert "LAPORAN HARIAN" in report

        # 10. Test Web UI Endpoints with Test Client
        from app.web_ui import app as flask_app
        client = flask_app.test_client()
        res_ana = client.get("/api/analytics")
        assert res_ana.status_code == 200
        assert "total_productions" in res_ana.get_json()

        res_seq = client.post("/api/sequel", json={"topic": "Kenapa Kucing Takut Air?"})
        assert res_seq.status_code == 200
        assert "sequel" in res_seq.get_json()

        # 11. Test Remotion Three.js Engine Style 5
        from app.remotion_bridge import is_remotion_available
        from app.video import ANIMATION_STYLES, visual_prompt_for_style
        assert is_remotion_available()
        assert 5 in ANIMATION_STYLES
        assert "3D Toon Remotion" in ANIMATION_STYLES[5]["name"]
        vp = visual_prompt_for_style(5, "London Bridge", "Soldiers marching")
        assert "Three.js" in vp

        # 12. Test faster-whisper transcriber module
        from app.whisper_transcriber import transcribe_audio_with_whisper
        assert transcribe_audio_with_whisper(Path("nonexistent_test.wav")) == []

        # 13. Test yt-dlp B-roll module
        import yt_dlp
        assert yt_dlp is not None
        from app.broll_downloader import download_broll_clip
        assert callable(download_broll_clip)

    finally:
        import json
        import shutil
        shutil.rmtree(test_dir, ignore_errors=True)
        try:
            from app.analytics import ANALYTICS_FILE
            if ANALYTICS_FILE.exists():
                hist = json.loads(ANALYTICS_FILE.read_text(encoding="utf-8"))
                cleaned = [h for h in hist if h.get("id") != "test_smoke_slug"]
                if len(cleaned) != len(hist):
                    ANALYTICS_FILE.write_text(json.dumps(cleaned, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass


def test_explainer_upgrade_features():
    import os
    from app.ai import AIProviderError, _clean_json_response, generate_script
    from app.explainer_director import build_explainer_props
    from app.prompts import VALID_ILLUSTRATIONS, VALID_LAYOUTS, VALID_THEMES, fallback_script
    from app.storyboard import _get_contextual_settings
    from app.subtitles import group_words_into_captions
    from app.video import ANIMATION_STYLES

    # 1. Style 6 terdaftar
    assert 6 in ANIMATION_STYLES
    assert "Motion Graphics 2D" in ANIMATION_STYLES[6]["name"]

    # 2. _clean_json_response membuang blok <think>...</think>
    raw = '<think>Sedang berpikir panjang...</think>\n```json\n{"hook":"Halo","script":"Tes naskah."}\n```'
    assert _clean_json_response(raw) == '{"hook":"Halo","script":"Tes naskah."}'

    # 3. Storyboard kucing tidak salah masuk ke kloset/pipa
    cat_settings = _get_contextual_settings("Kenapa kucing takut air?")
    joined_cat = " ".join(s[0] + " " + s[1] for s in cat_settings).lower()
    assert "toilet" not in joined_cat and "septic" not in joined_cat
    assert "cat" in joined_cat

    # 4. Strict AI mode melempar AIProviderError jika semua provider gagal/kosong
    old_env = {k: os.environ.get(k) for k in ["AI_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY", "HF_TOKEN", "AI_PROVIDER", "AI_BASE_URL"]}
    try:
        for k in ["AI_API_KEY", "GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY", "HF_TOKEN"]:
            os.environ[k] = ""
        os.environ["AI_PROVIDER"] = "groq"
        os.environ["AI_BASE_URL"] = "https://api.groq.com/openai/v1"
        raised = False
        try:
            generate_script("Kenapa langit biru?", "Kenapa langit biru?", strict=True)
        except AIProviderError as exc:
            raised = True
            assert "GROQ_API_KEY" in str(exc) or "GEMINI_API_KEY" in str(exc)
        assert raised
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    # 5. Explainer director: penyelarasan beat kontinu & custom script tanpa beats
    fb = fallback_script("Kenapa otak bisa lupa apa yang mau diambil saat lewat pintu?", "Doorway Effect")
    assert fb["theme"] in VALID_THEMES
    assert len(fb["beats"]) >= 8
    words = fb["script"].split()
    t = 0.1
    word_timings = []
    for w in words:
        word_timings.append({"word": w, "start": round(t, 3), "end": round(t + 0.28, 3)})
        t += 0.30
    props = build_explainer_props({"title": "Doorway", "topic": "otak lupa pintu", "script_data": fb}, word_timings, t + 0.2)
    assert props["width"] == 1080 and props["height"] == 1920 and props["fps"] == 30
    assert props["beats"][0]["startSec"] == 0.0
    assert abs(props["beats"][-1]["endSec"] - props["durationSec"]) < 0.01
    for i, b in enumerate(props["beats"]):
        assert b["layout"] in VALID_LAYOUTS
        assert b["illustration"] in VALID_ILLUSTRATIONS
        if i > 0:
            assert b["startSec"] == props["beats"][i - 1]["endSec"]

    custom_props = build_explainer_props(
        {"title": "Tes", "topic": "baterai hp", "script_data": {"script": "Kenapa baterai cepat habis? Karena layar menyala terang 90% sepanjang hari. Solusinya redupkan layar sekarang."}},
        [
            {"word": w, "start": i * 0.35, "end": i * 0.35 + 0.3}
            for i, w in enumerate("Kenapa baterai cepat habis? Karena layar menyala terang 90% sepanjang hari. Solusinya redupkan layar sekarang.".split())
        ],
        6.5,
    )
    assert len(custom_props["beats"]) >= 3

    # 6. Group kinetic captions 2-3 kata
    bursts = group_words_into_captions(word_timings[:10], max_chars=20, max_words=3)
    assert len(bursts) >= 3
    assert all(1 <= len(b["words"]) <= 3 for b in bursts)

    # 7. World / Country story demo & scene_setting choreography
    from app.prompts import VALID_SCENE_SETTINGS
    jp_script = fallback_script("Kenapa Jepang hampir tidak punya tempat sampah?", "Jepang Bersih")
    assert jp_script["theme"] == "world_atlas"
    assert len(jp_script["beats"]) >= 8
    assert any(b.get("layout") in ("world_spotlight", "story_panel") for b in jp_script["beats"])
    assert all(b.get("scene_setting") in VALID_SCENE_SETTINGS for b in jp_script["beats"])
    jp_words = [
        {"word": w, "start": round(i * 0.28 + 0.1, 3), "end": round(i * 0.28 + 0.34, 3)}
        for i, w in enumerate(jp_script["script"].split())
    ]
    jp_props = build_explainer_props(
        {"title": "Jepang Bersih", "topic": "Kenapa Jepang hampir tidak punya tempat sampah?", "script_data": jp_script},
        jp_words,
        jp_words[-1]["end"] + 0.3,
    )
    assert all(b.get("sceneSetting") in VALID_SCENE_SETTINGS for b in jp_props["beats"])

    # 8. Natural sentence-level prosody variation & human voice presets in app.voice
    from app.voice import HUMAN_VOICE_PRESETS, _classify_sentence_prosody
    assert "emma" in HUMAN_VOICE_PRESETS and "ava" in HUMAN_VOICE_PRESETS and "thalita" in HUMAN_VOICE_PRESETS
    q_prosody = _classify_sentence_prosody("Kok bisa bersih banget ya?", 0, 5, base_rate_pct=3)
    e_prosody = _classify_sentence_prosody("Ternyata ada alasannya!", 1, 5, base_rate_pct=3)
    s_prosody = _classify_sentence_prosody("Warga membawa kantong sendiri.", 2, 5, base_rate_pct=3)
    assert len({q_prosody, e_prosody, s_prosody}) == 3
    assert q_prosody[1] != s_prosody[1] and e_prosody[0] != s_prosody[0]

    # 9. Smart hashtags, A/B titles, monetization publishers, deep video audit & Telegram Studio Center
    from app.storyboard import _smart_hashtags, generate_ab_titles
    from app.publishers import get_monetization_platforms_status, publish_video_package
    from app.analytics import analyze_video_package, format_video_audit_html
    from app.telegram_bot import TelegramShortsAgent

    jp_tags = _smart_hashtags("Kenapa Jepang bersih?", "Fakta Jepang")
    assert "#jepang" in jp_tags and "#shorts" in jp_tags
    ab_titles = generate_ab_titles({"title": "Kenapa Jepang Bersih?", "topic": "Jepang bersih", "script_data": {"hook": "Kok nggak ada tong sampah?"}})
    assert len(ab_titles) == 3 and all(len(t) <= 95 for t in ab_titles)

    plat_rows = get_monetization_platforms_status()
    assert len(plat_rows) >= 6
    assert plat_rows[0]["name"] == "youtube" and plat_rows[0]["monetization_tier"] == 5

    # Uji analyze_video_package & dry-run publish_video_package pada folder output yang ada
    sample_dir = ROOT / "data" / "output" / "kenapa-jepang-hampir-tidak-punya-tempat-sampah-tapi-negarany"
    if sample_dir.exists() and (sample_dir / "video-final.mp4").exists():
        audit = analyze_video_package(sample_dir)
        assert 0 <= audit["viral_score"] <= 100
        assert audit["exists"] is True
        audit_html = format_video_audit_html(audit)
        assert "AUDIT VIRAL VIDEO" in audit_html
        dry_results = publish_video_package(sample_dir, live=False)
        assert len(dry_results) >= 5
        assert all(r["status"] == "dry-run" for r in dry_results)

    # Uji TelegramShortsAgent short-token callback (<= 64 byte) & HTML escape tanpa koneksi internet
    tg = TelegramShortsAgent(token="dummy_token_test")
    sent_messages = []
    tg.api_call = lambda method, data=None, files=None, timeout=None: (sent_messages.append((method, data)) or {"message_id": 1})
    cb_tok = tg._cb_put("gen_fast", "Kenapa <script> & 'topik' sangat panjang sekali lebih dari 64 byte" * 2)
    assert len(cb_tok.encode("utf-8")) <= 32
    assert tg._cb_get(cb_tok)[0] == "gen_fast"
    tg.handle_message(12345, "/sosmed")
    tg.handle_message(12345, "/help")
    tg.handle_message(12345, "/dunia")
    tg.handle_message(12345, "/suara")
    tg.handle_message(12345, "/clip")
    tg.handle_message(12345, "/gaya")
    tg.handle_message(12345, "/whiteboard")
    tg.handle_message(12345, "/stickman")
    tg.handle_message(12345, "/3d")
    tg.handle_message(12345, "/diorama")
    tg.handle_message(12345, "/anime")
    tg.handle_callback(12345, "style_7")
    assert tg.active_style == 7
    tg.handle_callback(12345, "style_9")
    assert tg.active_style == 9
    assert any(m == "sendMessage" for m, _ in sent_messages)

    # 10. Uji AI Viral Clipper Anti-Gagal Monet (potong video asli + Hook Banner + Subtitle Karaoke)
    from app.clipper import (
        _compute_clip_windows,
        _create_hook_banner_overlay,
        _extract_segment_subtitles,
        _fallback_viral_clips,
        extract_youtube_id,
        fmt_timestamp,
        is_youtube_url,
    )

    assert extract_youtube_id("https://www.youtube.com/watch?v=sNhhvQGsMEc&t=12s") == "sNhhvQGsMEc"
    assert extract_youtube_id("https://youtu.be/RLmKfXwWQtE?si=abc123") == "RLmKfXwWQtE"
    assert extract_youtube_id("https://www.youtube.com/shorts/dQw4w9WgXcQ") == "dQw4w9WgXcQ"
    assert is_youtube_url("Cek video ini https://youtu.be/sNhhvQGsMEc keren banget")
    assert not is_youtube_url("Kenapa kucing takut air?")
    assert fmt_timestamp(125) == "02:05"
    assert fmt_timestamp(3665) == "01:01:05"

    win = _compute_clip_windows(600, [], max_clips=3)
    assert len(win) == 3 and all(en > st for st, en, _ in win)
    sample_intel = {
        "video_id": "sNhhvQGsMEc",
        "url": "https://www.youtube.com/watch?v=sNhhvQGsMEc",
        "title": "Isenmulang Kalteng FC vs Borneo FC Samarinda | Highlight",
        "channel": "Borneo FC Official",
        "duration_sec": 600,
        "chapters": [],
        "transcript_segments": [
            {"start": 60.0, "end": 65.0, "text": "Serangan cepat dari sayap kanan menuju kotak penalti!"},
            {"start": 65.0, "end": 70.0, "text": "Tendangan keras langsung mengarah ke sudut gawang!"},
        ],
    }
    fb_clips = _fallback_viral_clips(sample_intel, max_clips=3)
    assert len(fb_clips) == 3
    assert all(c["viral_score"] >= 85 and c["hook_title"] for c in fb_clips)
    sub_words = _extract_segment_subtitles(sample_intel, 58.0, 100.0, fb_clips[0]["hook_title"], fb_clips[0]["why_viral"])
    assert len(sub_words) >= 5 and sub_words[0]["word"] == "Serangan"
    test_ov = ROOT / "data" / "test_hook_overlay.png"
    try:
        _create_hook_banner_overlay(test_ov, fb_clips[0]["hook_title"], sample_intel["channel"], "00:58 - 01:40")
        assert test_ov.exists() and test_ov.stat().st_size > 2000
    finally:
        test_ov.unlink(missing_ok=True)


def test_director_engines_upgrade():
    import shutil
    import subprocess
    from app.engineering_3d import (
        build_engineering_3d_props,
        export_blender_cutaway_script,
        normalize_numbers_for_tts,
        select_engineering_archetype,
    )
    from app.stickman_engine import assemble_stickman_short
    from app.video import ANIMATION_STYLES

    # 1. Gaya baru 7, 8, 9 terdaftar tanpa mengganggu 5 & 6
    assert 7 in ANIMATION_STYLES and 8 in ANIMATION_STYLES and 9 in ANIMATION_STYLES
    assert "3D Toon Remotion" in ANIMATION_STYLES[5]["name"]
    assert "Motion Graphics 2D" in ANIMATION_STYLES[6]["name"]

    # 2. Normalisasi angka -> kata lisan Indonesia (aturan 3D Engineering)
    norm = normalize_numbers_for_tts("Ada 17.000 pulau, 1.000 tenaga kuda, 270°, 99%, dan 3x lebih cepat!")
    assert "tujuh belas ribu" in norm
    assert "seribu" in norm
    assert "dua ratus tujuh puluh derajat" in norm
    assert "sembilan puluh sembilan persen" in norm
    assert "tiga kali" in norm

    # 3. Arketipe 3D cutaway + diorama Indonesia + street sim + builder props + Blender bpy export
    assert select_engineering_archetype("Tanah segitiga di tikungan buat rumah dan 7 kamar kos") == "diorama_architecture_id"
    assert select_engineering_archetype("Cara bikin ulang game nyelip jalanan Jakarta pakai Three.js") == "street_3d_sim_id"
    assert select_engineering_archetype("Kenapa air kloset disisain?") == "fluid_pipe_system"
    assert select_engineering_archetype("Mesin CR-V tembus turbo 1000 hp") == "engine_piston_turbo"
    assert select_engineering_archetype("Kenapa baterai HP cepat habis?") == "battery_circuit_chip"
    assert select_engineering_archetype("Kenapa otak lupa lewat pintu?") == "bio_organ_cutaway"

    sample_draft = {
        "title": "Cara Kerja Mesin Turbo",
        "topic": "mesin turbo mobil",
        "script_data": {
            "script": "Piston bergerak cepat naik turun. Turbo memaksa udara masuk lebih banyak. Hasilnya tenaga melonjak drastis!",
            "twist": "Turbo memutar bilah pakai gas buang!",
        },
    }
    words = [
        {"word": w, "start": round(i * 0.25, 2), "end": round(i * 0.25 + 0.22, 2)}
        for i, w in enumerate(sample_draft["script_data"]["script"].split())
    ]
    props = build_engineering_3d_props(sample_draft, words, 4.0, preset="fast")
    assert props["archetype"] == "engine_piston_turbo"
    assert len(props["cues"]) >= 1
    assert len(props["captions"]) >= 1

    tmp_dir = ROOT / "data" / "output" / "_test_director_engines"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        bpy_out = export_blender_cutaway_script(props, tmp_dir / "blender_cutaway_scene.py")
        assert bpy_out.exists()
        assert "import bpy" in bpy_out.read_text(encoding="utf-8")

        # 4. Render nyata 2.2 detik untuk Mode 7 (Whiteboard B9) dan Mode 8 (Stickman B1)
        dummy_audio = tmp_dir / "tone.wav"
        subprocess.run(
            ["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono", "-t", "2.2", str(dummy_audio)],
            check=True,
        )
        for mode in ("whiteboard", "stickman"):
            out_mp4 = tmp_dir / f"{mode}_final.mp4"
            info = assemble_stickman_short(
                draft=sample_draft,
                out_dir=tmp_dir,
                narration_path=dummy_audio,
                word_timings=words[:8],
                final_video_path=out_mp4,
                mode=mode,
                preset="fast",
            )
            assert out_mp4.exists() and out_mp4.stat().st_size > 15_000
            assert info["resolution"] == "720x1280"
            assert (tmp_dir / "cover.jpg").exists()
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_free_gemini_pro_and_elevenlabs_stack():
    import os
    from unittest.mock import MagicMock, patch
    from app.ai import DEFAULT_PROVIDERS, _collect_cloud_candidates
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent
    import app.voice as voice_mod

    # 1. Model Gemini 3 aktif & fallback alias terdaftar
    assert "gemini" in DEFAULT_PROVIDERS
    assert DEFAULT_PROVIDERS["gemini"]["model"] == "gemini-3-flash-preview"
    assert "gemini-flash-lite" in DEFAULT_PROVIDERS
    assert DEFAULT_PROVIDERS["gemini-flash-lite"]["model"] == "gemini-3.1-flash-lite"
    assert "gemini-lite-latest" in DEFAULT_PROVIDERS
    assert DEFAULT_PROVIDERS["gemini-lite-latest"]["model"] == "gemini-flash-lite-latest"
    assert "gemini-pro" in DEFAULT_PROVIDERS
    assert DEFAULT_PROVIDERS["gemini-pro"]["model"] == "gemini-pro-latest"

    keys_to_restore = [
        "AI_PROVIDER", "AI_BASE_URL", "AI_MODEL", "AI_API_KEY",
        "GEMINI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY", "HF_TOKEN",
        "ELEVENLABS_API_KEY", "ELEVENLABS_VOICE_ID", "ELEVENLABS_MODEL", "VOICE_PROVIDER",
        "EDGE_TTS_VOICE", "VOICE_DIALOGUE",
    ]
    old_env = {k: os.environ.get(k) for k in keys_to_restore}
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        # 2. Prioritas Gemini 3 Flash -> 3.1 Flash-Lite -> Lite Latest -> Pro sebelum HuggingFace
        for k in ["AI_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY"]:
            os.environ[k] = ""
        os.environ["AI_PROVIDER"] = "huggingface"
        os.environ["GEMINI_API_KEY"] = "AIza_dummy_test_secret_12345"
        os.environ["HF_TOKEN"] = "hf_dummy_test_token"
        cands = _collect_cloud_candidates()
        models = [m for (_p, _u, m, _k) in cands]
        assert models[:4] == [
            "gemini-3-flash-preview",
            "gemini-3.1-flash-lite",
            "gemini-flash-lite-latest",
            "gemini-pro-latest",
        ], f"Urutan salah: {models}"
        assert any(m == DEFAULT_PROVIDERS["huggingface"]["model"] for m in models[4:])

        # 3. get_voice_status() tidak membocorkan API key & pakai default Sarah + eleven_flash_v2_5
        os.environ["ELEVENLABS_API_KEY"] = "sk_el_dummy_super_secret_999"
        os.environ["ELEVENLABS_VOICE_ID"] = ""
        os.environ["ELEVENLABS_MODEL"] = ""
        os.environ["VOICE_PROVIDER"] = "auto"
        vs = voice_mod.get_voice_status()
        assert vs["elevenlabs_ready"] is True
        assert vs["elevenlabs_model"] == "eleven_flash_v2_5"
        assert vs["elevenlabs_voice_id"] == voice_mod.DEFAULT_ELEVENLABS_VOICE_ID
        assert "sk_el_dummy_super_secret_999" not in str(vs)
        assert "AIza_dummy_test_secret_12345" not in str(vs)

        # 4. _elevenlabs() 429 & make_voiceover_with_timings() auto fallback mulus ke _edge_tts
        mock_resp = MagicMock()
        mock_resp.status_code = 429
        mock_resp.text = "quota_exceeded"
        tmp_mp3 = ROOT / "data" / "output" / "_test_el_fallback.mp3"
        tmp_mp3.parent.mkdir(parents=True, exist_ok=True)
        try:
            with patch.object(voice_mod.requests, "post", return_value=mock_resp):
                raised_quota = False
                try:
                    voice_mod._elevenlabs("Halo dunia edukasi!", tmp_mp3)
                except ValueError as exc:
                    raised_quota = "quota" in str(exc).lower()
                assert raised_quota

                fake_words = [{"word": "Halo", "start": 0.0, "end": 0.3}]
                with patch.object(voice_mod, "_edge_tts", return_value=("saved via Edge mock", fake_words)) as mock_edge:
                    status, words = voice_mod.make_voiceover_with_timings("Halo dunia edukasi!", tmp_mp3)
                    assert status == "saved via Edge mock"
                    assert words == fake_words
                    assert mock_edge.called
        finally:
            tmp_mp3.unlink(missing_ok=True)
            (tmp_mp3.parent / "word_timings.json").unlink(missing_ok=True)

        # 5. Callback Telegram veng_* dan elvoice_* memperbarui state tanpa error
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})
        tg.handle_callback(12345, "veng_edge")
        assert tg.state["voice_engine"] == "edge"
        tg.handle_callback(12345, "veng_gemini")
        assert tg.state["voice_engine"] == "gemini"
        tg.handle_callback(12345, "veng_auto")
        assert tg.state["voice_engine"] == "auto"
        tg.handle_callback(12345, "elvoice_sarah")
        assert tg.state["el_voice"] == "sarah"
        assert os.environ.get("ELEVENLABS_VOICE_ID") == voice_mod.ELEVENLABS_VOICE_PRESETS["sarah"][0]
        tg.handle_message(12345, "/start")
        assert any("sendMessage" == m for m, _ in sent)
    finally:
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_muse_autonomous_agent():
    import json
    import os
    import shutil
    from unittest.mock import patch
    from app.ai import AIProviderError
    import app.agent_brain as ab
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent

    env_keys = ["VOICE_PROVIDER", "EDGE_TTS_VOICE", "ELEVENLABS_VOICE_ID", "VOICE_DIALOGUE"]
    old_env = {k: os.environ.get(k) for k in env_keys}
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    old_cal = ab.CALENDAR_FILE.read_bytes() if ab.CALENDAR_FILE.exists() else None
    pub_dir = ROOT / "data" / "output" / "_test_muse_pub"
    try:
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})
        tg.state["agent_memory"] = []
        tg.state["agent_history"] = []
        tg.state["agent_mode"] = True

        # 1. Loop multi-langkah ReAct JSON: remember_preference -> update_studio_settings -> final_answer
        replies = [
            (json.dumps({
                "thought": "Simpan preferensi dulu.",
                "plan": ["Simpan memori", "Ganti gaya ke Stickman", "Balas"],
                "action": "remember_preference",
                "args": {"note": "Fokus edukasi sains & arsitektur ringan"},
            }), "gemini-2.5-pro via gemini-pro"),
            (json.dumps({
                "thought": "Ubah gaya aktif ke 8 (Stickman).",
                "action": "update_studio_settings",
                "args": {"style": 8, "preset": "fast"},
            }), "gemini-2.5-pro via gemini-pro"),
            (json.dumps({
                "thought": "Semua langkah selesai.",
                "action": "final_answer",
                "args": {},
                "reply": "Siap! Preferensi disimpan dan gaya diubah ke Stickman.",
                "quick_actions": [{"label": "🚀 Buat Video Stickman", "prompt": "Buatkan video stickman tentang gravitasi"}],
            }), "gemini-2.5-pro via gemini-pro"),
        ]
        toolbox = ab.StudioToolbox(tg, 12345)
        orch = ab.MuseAgentOrchestrator(toolbox)
        with patch.object(ab, "chat_completion", side_effect=replies):
            res = orch.run("Ingat niche saya sains & arsitektur, lalu ubah gaya ke Stickman kilat!")
        assert len(res["steps"]) == 2
        assert res["steps"][0]["action"] == "remember_preference"
        assert res["steps"][1]["action"] == "update_studio_settings"
        assert "arsitektur" in " ".join(tg.state["agent_memory"]).lower()
        assert tg.active_style == 8
        assert tg.preset == "fast"
        assert len(tg.state["agent_history"]) == 2

        # 2. Gerbang persetujuan manusia untuk publish_video(live=True)
        pub_dir.mkdir(parents=True, exist_ok=True)
        (pub_dir / "video-final.mp4").write_bytes(b"\x00" * 64)
        (pub_dir / "metadata.json").write_text(json.dumps({"title": "Tes Gerbang LIVE"}), encoding="utf-8")
        with patch.object(ab, "publish_video_package") as mock_pub:
            pub_res = toolbox.execute("publish_video", {"video_id": "_test_muse_pub", "live": True})
            assert pub_res["status"] == "awaiting_user_approval"
            assert not mock_pub.called
        assert any(
            m == "sendMessage" and d and "vupl" in str(tg._cb_store)
            for m, d in sent
        )

        # 3. Fallback planner deterministik saat AI cloud limit/offline
        with patch.object(ab, "chat_completion", side_effect=AIProviderError("limit")), \
             patch.object(ab, "fetch_google_trends_id", return_value=["Rumah Minimalis"]):
            r1 = orch.run("ingat niche channel saya arsitektur rumah minimalis")
            assert r1["steps"][0]["action"] == "remember_preference"
            assert any("arsitektur rumah minimalis" in x.lower() for x in tg.state["agent_memory"])

            r2 = orch.run("ganti suara ke edge biar hemat kuota")
            assert r2["steps"][0]["action"] == "update_studio_settings"
            assert tg.voice_engine == "edge"

            r3 = orch.run("buatkan kalender konten 5 hari")
            assert r3["steps"][0]["action"] == "create_content_calendar"
            assert ab.CALENDAR_FILE.exists()
            assert "Hari 5" in ab.CALENDAR_FILE.read_text(encoding="utf-8")

        # 4. Perintah & callback Telegram baru
        tg.handle_message(12345, "/memori")
        tg.handle_callback(12345, "muse_memory")
        tg.handle_callback(12345, "muse_toggle_mode")
        assert tg.agent_mode is False
        tg.handle_callback(12345, "muse_toggle_mode")
        assert tg.agent_mode is True
        tg.handle_message(12345, "/reset")
        assert tg.state["agent_history"] == []
        tg.handle_message(12345, "/agent")
        assert any("MUSE AI AGENT" in str(d.get("text", "")) for m, d in sent if m == "sendMessage" and d)
    finally:
        shutil.rmtree(pub_dir, ignore_errors=True)
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)
        if old_cal is None:
            ab.CALENDAR_FILE.unlink(missing_ok=True)
        else:
            ab.CALENDAR_FILE.write_bytes(old_cal)


def test_blender_cinema_and_human_voice():
    import os
    import shutil
    from pathlib import Path
    from unittest.mock import MagicMock, patch
    from PIL import Image
    from app.blender_cinema import (
        detect_blender_theme,
        render_viral_cover,
        render_viral_header_overlay,
    )
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent
    import app.voice as voice_mod

    # 1. Deteksi tema otomatis Kalau Boleh Tau (diorama) vs kilas60detik (street)
    assert detect_blender_theme("Tanah segitiga di tikungan buat rumah & 7 kamar kos", style=9) == "diorama"
    assert detect_blender_theme("Trik baju kusut rapi tanpa setrika", style=9) == "diorama"
    assert detect_blender_theme("Cara bikin ulang game nyelip jalanan Jakarta", style=9) == "street"
    assert detect_blender_theme("Apapun", style=1) == "diorama"
    assert detect_blender_theme("Apapun", style=2) == "anime"

    # 2. Header Viral & Cover asli di atas gambar 3D (tema diorama & street)
    tmp_dir = ROOT / "data" / "output" / "_test_blender_cinema"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    env_keys = ["VOICE_PROVIDER", "GEMINI_API_KEY", "GEMINI_TTS_ENABLED", "GEMINI_TTS_VOICE", "ELEVENLABS_API_KEY", "EDGE_TTS_VOICE", "VOICE_DIALOGUE"]
    old_env = {k: os.environ.get(k) for k in env_keys}
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        scene_img = tmp_dir / "scene_01.jpg"
        Image.new("RGB", (768, 1344), (120, 180, 230)).save(scene_img, quality=90)
        for th, l1, l2, l3 in [
            ("diorama", "Tanah segitiga,", "dibangun apa?", ""),
            ("street", "BIKIN ULANG", "GAME NYELIP", "PAKAI AI"),
        ]:
            hdr = tmp_dir / f"hdr_{th}.png"
            cov = tmp_dir / f"cov_{th}.jpg"
            render_viral_header_overlay(hdr, l1, l2, l3, theme=th, width=720, height=1280)
            render_viral_cover(scene_img, hdr, cov, width=720, height=1280)
            assert hdr.exists() and hdr.stat().st_size > 5000
            assert cov.exists() and cov.stat().st_size > 8000

        # 3. Preset suara Indonesia asli & Gemini Native TTS aktif
        assert "ardi" in voice_mod.HUMAN_VOICE_PRESETS
        assert voice_mod.HUMAN_VOICE_PRESETS["ardi"][0] == "id-ID-ArdiNeural"
        assert "gadis" in voice_mod.HUMAN_VOICE_PRESETS
        assert voice_mod.HUMAN_VOICE_PRESETS["gadis"][0] == "id-ID-GadisNeural"
        assert "puck" in voice_mod.GEMINI_TTS_VOICE_PRESETS

        # Mode auto memanggil _gemini_tts otomatis saat GEMINI_API_KEY terisi & ELEVENLABS kosong
        os.environ["VOICE_PROVIDER"] = "auto"
        os.environ["ELEVENLABS_API_KEY"] = ""
        os.environ["GEMINI_API_KEY"] = "AIza_dummy_voice_test"
        os.environ["GEMINI_TTS_ENABLED"] = "true"
        fake_mp3 = tmp_dir / "gm_test.mp3"
        with patch.object(voice_mod, "_gemini_tts", return_value="saved via Gemini Native TTS mock") as mock_gm, \
             patch.object(voice_mod, "_probe_audio_duration", return_value=5.0):
            status, words = voice_mod.make_voiceover_with_timings("Halo dunia edukasi Indonesia!", fake_mp3)
            assert mock_gm.called
            assert "Gemini Native TTS" in status
            assert len(words) == 4

        # 4. _gemini_tts menangani header RIFF WAV asli & raw PCM 24kHz tanpa double-wrap
        import base64
        for is_riff, sample_bytes in [
            (True, b"RIFF\x24\x00\x00\x00WAVEfmt " + b"\x00" * 40),
            (False, b"\x00\x00" * 4800),
        ]:
            mock_r = MagicMock()
            mock_r.status_code = 200
            mock_r.json.return_value = {
                "candidates": [{
                    "content": {
                        "parts": [{
                            "inlineData": {
                                "mimeType": "audio/wav" if is_riff else "audio/L16;codec=pcm;rate=24000",
                                "data": base64.b64encode(sample_bytes).decode("ascii"),
                            }
                        }]
                    }
                }]
            }
            captured_wav = {}

            def _fake_ff(cmd, check=True, capture_output=True):
                in_idx = cmd.index("-i") + 1
                captured_wav["bytes"] = Path(cmd[in_idx]).read_bytes()
                Path(cmd[-1]).write_bytes(b"ID3" + b"\x00" * 600)

            with patch.object(voice_mod.requests, "post", return_value=mock_r), \
                 patch.object(voice_mod.subprocess, "run", side_effect=_fake_ff):
                st = voice_mod._gemini_tts("Tes suara Indonesia.", tmp_dir / f"out_{int(is_riff)}.mp3")
                assert "Gemini Native TTS" in st
                assert captured_wav["bytes"][:4] == b"RIFF"
                if is_riff:
                    assert captured_wav["bytes"] == sample_bytes

        # 5. Callback Telegram gmvoice_puck & voice_ardi
        tg = TelegramShortsAgent(token="dummy_token_test")
        tg.api_call = lambda method, data=None, files=None, timeout=None: {"message_id": 1}
        tg.handle_callback(12345, "gmvoice_puck")
        assert tg.state["gemini_voice"] == "puck"
        assert os.environ.get("GEMINI_TTS_VOICE") == "Puck"
        tg.handle_callback(12345, "voice_ardi")
        assert tg.state["voice"] == "ardi"
        assert os.environ.get("EDGE_TTS_VOICE") == "id-ID-ArdiNeural"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_html_studio_and_clean_menus():
    import shutil
    from unittest.mock import patch
    from app.agent_brain import MuseAgentOrchestrator, StudioToolbox
    from app.html_studio import _detect_diorama_world, build_html_animation
    from app.telegram_bot import STATE_FILE, STYLE_PRESETS, TelegramShortsAgent
    from app.video import ANIMATION_STYLES

    # 1. Style registry intact + HTML Studio modes registered
    assert "3D Toon Remotion" in ANIMATION_STYLES[5]["name"]
    assert "Motion Graphics 2D" in ANIMATION_STYLES[6]["name"]
    for sid in (7, 8, 9, 11, 12):
        assert sid in ANIMATION_STYLES
        assert sid in STYLE_PRESETS

    # 2. World detection for HTML 3D Diorama
    assert _detect_diorama_world("Tanah bentuk L untuk rumah, kosan, dan warung kopi") == "architecture"
    assert _detect_diorama_world("Tanah bentuk L di pinggir jalan untuk rumah, kosan, dan warung kopi") == "architecture"
    assert _detect_diorama_world("Rekor dunia bus TransJakarta Jakarta") == "city_traffic"
    assert _detect_diorama_world("Cara kerja baterai HP dan listrik") == "science_lab"
    assert _detect_diorama_world("Kenapa Indonesia punya ribuan pulau") == "nature_world"

    # 3. Build standalone HTML for all 4 modes
    tmp_dir = ROOT / "data" / "output" / "_test_html_studio"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        script = (
            "Tahukah kamu bus biru-putih di Jakarta memegang rekor dunia? "
            "Sistem TransJakarta membentang lebih dari 251 kilometer dengan belasan koridor. "
            "Bedanya dengan bus biasa, jalur khususnya membuat perjalanan jauh lebih cepat. "
            "Cara kerjanya mirip roda gigi kota yang rapi tanpa macet. "
            "Ada tiga manfaat besar: hemat biaya, tepat waktu, dan kurangi polusi. "
            "Itulah kenapa Jakarta mencetak rekor BRT terpanjang di dunia!"
        )
        words = [
            {"word": w, "start": round(i * 0.25, 3), "end": round(i * 0.25 + 0.22, 3)}
            for i, w in enumerate(script.split())
        ]
        draft = {
            "title": "Rekor Dunia TransJakarta",
            "topic": "Rekor Dunia TransJakarta Jakarta",
            "script_data": {"hook": script.split(".")[0], "script": script},
        }
        with patch("app.html_studio.chat_completion", side_effect=RuntimeError("offline unit test")):
            for mode, min_bytes in [
                ("html_diorama", 600000),
                ("html_whiteboard", 12000),
                ("html_stickman", 10000),
                ("html_infografis", 10000),
            ]:
                out_html = tmp_dir / f"{mode}.html"
                _, plan = build_html_animation(draft, words, 14.0, out_html, mode=mode)
                assert out_html.exists() and out_html.stat().st_size >= min_bytes, f"{mode} too small"
                src = out_html.read_text(encoding="utf-8")
                assert "window.seek" in src and "__animReady" in src and "subtitle" in src
                assert len(plan["scenes"]) >= 4
                if mode == "html_whiteboard":
                    archs = {s.get("archetype") for s in plan["scenes"]}
                    assert len(archs) >= 4, f"Expected >=4 distinct archetypes, got {archs}"
                elif mode == "html_stickman":
                    poses = {s.get("pose") for s in plan["scenes"]}
                    assert len(poses) >= 3
                elif mode == "html_infografis":
                    layouts = {s.get("layout") for s in plan["scenes"]}
                    assert len(layouts) >= 3

        # 4. Telegram clean menus (4 rows x 2 buttons) & callbacks
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})

        kb = tg.get_main_keyboard()
        assert len(kb["inline_keyboard"]) == 2
        assert sum(len(row) for row in kb["inline_keyboard"]) == 4

        tg.handle_message(12345, "/html")
        assert any("Studio Animasi" in str((d or {}).get("text", "")) for m, d in sent if m == "sendMessage")
        tg.handle_message(12345, "/lainnya")
        for cb in ("menu_html", "menu_create", "menu_more", "menu_library", "menu_ideas", "menu_settings", "style_11", "style_12", "style_7", "style_8"):
            tg.handle_callback(12345, cb)
        assert tg.active_style == 8
        tg.handle_callback(12345, "ask_topic")
        assert tg.state.get("awaiting_topic") is True
        tg.handle_message(12345, "/html")
        assert tg.state.get("awaiting_topic") is False

        # 5. Agent style detection includes new HTML styles
        orch = MuseAgentOrchestrator(StudioToolbox(tg, 12345))
        assert orch._detect_style_from_text("buat video html diorama tanah l") == 11
        assert orch._detect_style_from_text("buat video infografis modern") == 12
        assert orch._detect_style_from_text("buat video whiteboard") == 7
        assert orch._detect_style_from_text("buat video stickman") == 8
        assert orch._detect_style_from_text("buat video blender 3d") == 9
        assert orch._detect_style_from_text("buat video diorama ai") == 1
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_3d_carousel_upgrade():
    import shutil
    from unittest.mock import patch
    from app.carousel import _resolve_carousel_dir, build_carousel_3d_html, generate_carousel_slides
    from app.html_studio import _detect_diorama_subtheme
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent

    # 1. Subtheme battery detection
    assert _detect_diorama_subtheme("Rahasia baterai HP awet bertahun-tahun: Stop ngecas sampai 100%") == "battery"
    assert _detect_diorama_subtheme("Tanah bentuk L untuk rumah, kosan, dan warung kopi") == ""

    tmp_dir = ROOT / "data" / "output" / "_test_3d_carousel"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        # 2. Non-nested directory resolution for both out_dir and out_dir/carousel
        d1 = _resolve_carousel_dir(tmp_dir)
        d2 = _resolve_carousel_dir(tmp_dir / "carousel")
        assert d1 == d2 == (tmp_dir / "carousel")

        # 3. Standalone 3D HTML validation (Three.js embedded + showSlide + battery cutaway)
        sd = {
            "hook": "Berhenti mengecas HP sampai 100%!",
            "facts": ["Tegangan tinggi menekan sel baterai.", "Charger 20W mengalir lewat kumparan daya."],
            "twist": "Cas 100% justru mempercepat degradasi.",
            "closing": "Cabut di kisaran 80% agar awet.",
        }
        html_p = build_carousel_3d_html(d1 / "carousel_3d.html", "Rahasia baterai HP awet", sd)
        assert html_p.exists() and html_p.stat().st_size >= 600000
        src = html_p.read_text(encoding="utf-8")
        assert "window.showSlide" in src and "__carouselReady" in src
        assert '"subtheme": "battery"' in src
        assert "80% OPTIMAL" in src

        # 4. Pillow bright fallback returns 6 PNGs cleanly when use_3d=False & removes .rendered_3d marker
        pngs = generate_carousel_slides(tmp_dir, "Rahasia baterai HP awet", sd, use_3d=False)
        assert len(pngs) == 6 and all(p.exists() and p.stat().st_size > 10000 for p in pngs)
        assert not (d1 / "carousel").exists()
        assert not (d1 / ".rendered_3d").exists()

        # 5. Telegram /carousel command wired cleanly
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})
        tg.handle_message(12345, "/carousel")
        assert any("/carousel" in str((d or {}).get("text", "")) for m, d in sent if m == "sendMessage")
        with patch.object(tg, "execute_carousel_3d") as mock_exec:
            tg.handle_message(12345, "/carousel Rahasia baterai HP awet")
            assert mock_exec.called
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_telegram_video_size_cap():
    import shutil
    import subprocess
    import app.telegram_bot as tb_mod

    tmp_dir = ROOT / "data" / "output" / "_test_tg_compress"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    old_limit = tb_mod.MAX_UPLOAD_BYTES
    try:
        src_mp4 = tmp_dir / "big_sample.mp4"
        subprocess.run(
            [
                "ffmpeg", "-y", "-v", "error",
                "-f", "lavfi", "-i", "testsrc=duration=4:size=720x1280:rate=24",
                "-f", "lavfi", "-i", "anullsrc=r=44100:cl=mono:d=4",
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12",
                "-pix_fmt", "yuv420p", "-c:a", "aac", "-shortest",
                str(src_mp4),
            ],
            check=True,
        )
        orig_sz = src_mp4.stat().st_size
        assert orig_sz > 100_000
        # Paksa ambang kecil agar cabang kompresi otomatis teruji nyata pada 1 file utuh
        cap = max(60_000, int(orig_sz * 0.65))
        tb_mod.MAX_UPLOAD_BYTES = cap
        tg = tb_mod.TelegramShortsAgent(token="dummy_token_test")
        calls = []

        def _fake_api(method, data=None, files=None, timeout=None):
            uploaded_name = files["video"].name if files and "video" in files else None
            calls.append((method, data, uploaded_name))
            return {"message_id": 1}

        tg.api_call = _fake_api
        ok = tg.send_video(12345, src_mp4, caption="Tes kompres")
        assert ok is True
        vid_calls = [c for c in calls if c[0] == "sendVideo"]
        assert len(vid_calls) == 1
        sent_path = Path(vid_calls[0][2])
        assert sent_path.name == "big_sample.tg.mp4"
        assert sent_path.exists() and sent_path.stat().st_size <= cap
        assert "Dikompres otomatis" in str((vid_calls[0][1] or {}).get("caption", ""))
    finally:
        tb_mod.MAX_UPLOAD_BYTES = old_limit
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_dynamic_unlimited_html_and_viral_thumbnails():
    import shutil
    from unittest.mock import patch
    from PIL import Image
    from app.html_studio import (
        DYNAMIC_3D_KITS,
        WB_ARCHETYPES,
        _detect_diorama_world,
        _sanitize_objects_3d,
        _sanitize_svg_markup,
        _split_script_into_scenes,
        build_html_animation,
        resolve_html_render_profile,
    )
    from app.subtitles import extract_word_timestamps
    from app.thumbnail_studio import THUMBNAIL_THEMES, generate_viral_thumbnail

    # 1. General topics use dynamic_3d (never default to Tanah L architecture)
    assert _detect_diorama_world("Kenapa mata berkedip ribuan kali sehari tapi kita gak sadar?") == "dynamic_3d"
    assert _detect_diorama_world("Tanah bentuk L untuk rumah, kosan, dan warung kopi") == "architecture"
    assert _detect_diorama_world("Rekor dunia bus TransJakarta Jakarta") == "city_traffic"
    assert _detect_diorama_world("Cara kerja baterai HP dan listrik") == "science_lab"
    assert _detect_diorama_world("Kenapa Indonesia punya ribuan pulau") == "nature_world"

    # 2. Dense phrase-level beats snapped to word_timings (>= 8 beats for 26s script)
    script = (
        "Tahukah kamu mata kita berkedip sampai 15.000 kali setiap hari? "
        "Setiap kedipan menyapu air mata agar kornea tetap lembap dan jernih. "
        "Kelopak mata bekerja seperti tameng cepat yang menahan debu dan bakteri. "
        "Saat mata tertutup sepersekian detik, layar dunia tidak pernah gelap. "
        "Itu karena otak kita mematikan sensor gelap seperti tombol jeda kamera. "
        "Otak menyambung gambar sebelum dan sesudah kedipan supaya tetap mulus!"
    )
    words = extract_word_timestamps(None, script_text=script, total_seconds=26.0)
    beats = _split_script_into_scenes(script, 26.0, word_timings=words)
    assert len(beats) >= 8, f"Expected >=8 dense beats, got {len(beats)}"
    assert abs((beats[-1]["start"] + beats[-1]["dur"]) - 26.0) < 0.05

    # 3. Strict SVG sanitizer strips scripts/handlers/foreignObject
    dirty_svg = (
        '<svg viewBox="0 0 100 100" onclick="alert(1)"><script>evil()</script>'
        '<foreignObject><div/></foreignObject>'
        '<circle cx="50" cy="50" r="30" fill="#38bdf8" stroke="#1e293b"/>'
        '<rect x="10" y="10" width="20" height="20" fill="#fde047"/>'
        '<path d="M10 80 L90 80" stroke="#e4572e" stroke-width="6"/></svg>'
    )
    assert _sanitize_svg_markup(dirty_svg) == ""
    clean_svg = (
        '<svg viewBox="0 0 560 440">'
        '<circle cx="280" cy="220" r="120" fill="#ffffff" stroke="#1e293b" stroke-width="8"/>'
        '<circle cx="280" cy="220" r="55" fill="#38bdf8" stroke="#0284c7" stroke-width="6"/>'
        '<circle cx="280" cy="220" r="24" fill="#0f172a"/></svg>'
    )
    san = _sanitize_svg_markup(clean_svg)
    assert "<svg" in san and "viewBox=\"0 0 560 440\"" in san and "<script" not in san.lower()

    # 4. 3D primitive sanitizer validates & clamps
    valid_objs = _sanitize_objects_3d([
        {"t": "sphere", "p": [0, 3, 0], "s": [2, 2, 2], "c": "#ffffff", "anim": "pulse"},
        {"t": "box", "p": [99, 50, -99], "s": [1, 1, 1], "c": "#0284c7", "anim": "blink_top"},
        {"t": "invalid_shape", "p": [0, 1, 0]},
        {"t": "torus", "p": [0, 3, 0], "s": [3, 0.2, 3], "c": "#facc15", "anim": "spin_z"},
    ])
    assert len(valid_objs) == 3
    assert valid_objs[1]["p"][0] == 7.5 and valid_objs[1]["p"][1] == 8.5

    # 5. Enforce >= 30 FPS across ALL presets & ALL 4 HTML modes + sharp native 3D capture
    for mode in ("html_diorama", "html_whiteboard", "html_stickman", "html_infografis"):
        for preset in ("fast", "balanced", "ultra"):
            prof = resolve_html_render_profile(mode, preset)
            assert prof["cap_fps"] >= 30 and prof["out_fps"] >= 30, f"{mode}/{preset} below 30fps: {prof}"
    for preset in ("fast", "balanced", "ultra"):
        p3d = resolve_html_render_profile("html_diorama", preset)
        assert p3d["cap_w"] >= 720 and p3d["pr"] >= 1.0, f"html_diorama/{preset} too low-res: {p3d}"

    # 5b. 30-40 dense scenes for a ~38s Indonesian script
    dense_script = (
        "Banyak orang beli tanah bentuk L tapi bingung membagi ruang agar menghasilkan uang. "
        "Kalau bagian depan dipakai rumah tinggal, peluang bisnis strategis malah hilang begitu saja. "
        "Solusi paling cerdas: taruh warung kopi atau ruko kecil tepat di pinggir jalan utama. "
        "Sediakan jalur akses motor selebar dua meter di sisi kiri menuju area belakang. "
        "Di bagian tengah bangun kos minimalis empat pintu agar pemasukan pasif mengalir tiap bulan. "
        "Sementara rumah pemilik tetap nyaman, tenang, dan privat paling belakang dekat taman kecil. "
        "Pisahkan meteran listrik dan air supaya perhitungan operasional rapi tanpa konflik tetangga. "
        "Dengan pembagian zona tepat, satu bidang tanah sempit bisa mencetak tiga sumber penghasilan!"
    )
    dense_words = extract_word_timestamps(None, script_text=dense_script, total_seconds=38.0)
    dense_beats = _split_script_into_scenes(dense_script, 38.0, word_timings=dense_words)
    assert 30 <= len(dense_beats) <= 40, f"Expected 30..40 dense beats for 38s script, got {len(dense_beats)}"

    # 6. Dynamic 3D HTML build for eye-blinking topic uses dynamic_3d + diverse kits
    tmp_dir = ROOT / "data" / "output" / "_test_dyn_studio"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    try:
        draft = {
            "title": "Kenapa Mata Berkedip 15.000x?",
            "topic": "Kenapa mata berkedip ribuan kali sehari tapi kita gak sadar?",
            "script_data": {"hook": "15.000x sehari!", "script": script},
        }
        with patch("app.html_studio.chat_completion", side_effect=RuntimeError("offline unit test")):
            out_html, plan = build_html_animation(draft, words, 26.0, tmp_dir / "eye_3d.html", mode="html_diorama")
        assert plan["world"] == "dynamic_3d"
        assert len(plan["scenes"]) >= 8
        kits = {s["subject_3d"] for s in plan["scenes"]}
        assert len(kits) >= 4 and "eye_blink" in kits
        assert all(k in DYNAMIC_3D_KITS for k in kits)
        for i in range(1, len(plan["scenes"])):
            assert plan["scenes"][i]["subject_3d"] != plan["scenes"][i - 1]["subject_3d"]
            assert plan["scenes"][i]["camera"] != plan["scenes"][i - 1]["camera"]
        html_src = out_html.read_text(encoding="utf-8")
        assert '"world": "dynamic_3d"' in html_src and "thumb-clean" in html_src and "cuePop" in html_src
        assert len(WB_ARCHETYPES) >= 20

        # 7. Viral thumbnail Pillow path produces 6 distinct vibrant 1080x1920 JPEGs
        raw_img = tmp_dir / "raw_hero.jpg"
        Image.new("RGB", (720, 1280), (45, 130, 220)).save(raw_img)
        for tidx in range(len(THUMBNAIL_THEMES)):
            t_out = tmp_dir / f"thumb_{tidx}.jpg"
            generate_viral_thumbnail(
                raw_img, t_out, title="Kenapa Mata Berkedip 15.000x?",
                script_data=draft["script_data"], theme_idx=tidx, use_browser=False,
            )
            assert t_out.exists() and t_out.stat().st_size > 10_000
            with Image.open(t_out) as im:
                assert im.size == (1080, 1920)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def test_html_template_pack_12_themes():
    import json
    import re
    import shutil
    from unittest.mock import patch
    from app.agent_brain import STYLE_NAMES, MuseAgentOrchestrator, StudioToolbox
    from app.html_studio import build_html_animation
    from app.html_templates import TEMPLATES_DIR, TEMPLATE_PACK, TEMPLATE_STYLE_TO_MODE
    from app.subtitles import extract_word_timestamps
    from app.telegram_bot import STATE_FILE, STYLE_PRESETS, TelegramShortsAgent
    from app.video import ANIMATION_STYLES

    # 1. All 12 uploaded HTML template files exist
    assert len(TEMPLATE_PACK) == 12
    for mode, info in TEMPLATE_PACK.items():
        p = TEMPLATES_DIR / info["file"]
        assert p.exists() and p.stat().st_size > 10_000, f"Missing template {p}"

    # 2. Styles 13..21 registered across ANIMATION_STYLES, STYLE_PRESETS, STYLE_NAMES
    for sid in range(13, 22):
        assert sid in TEMPLATE_STYLE_TO_MODE
        assert sid in ANIMATION_STYLES
        assert sid in STYLE_PRESETS
        assert sid in STYLE_NAMES

    # 3. Build standalone HTML for ALL 12 tpl_* modes on eye-blinking topic
    script = (
        "Tahukah kamu mata kita berkedip sampai 15.000 kali setiap hari? "
        "Setiap kedipan menyapu air mata agar kornea tetap lembap dan jernih. "
        "Kelopak mata bekerja seperti tameng cepat menahan debu dan bakteri. "
        "Saat mata tertutup sepersekian detik, layar dunia tidak pernah gelap. "
        "Otak kita mematikan sensor gelap seperti tombol jeda kamera!"
    )
    words = extract_word_timestamps(None, script_text=script, total_seconds=20.0)
    draft = {
        "title": "Kenapa Mata Berkedip 15.000x?",
        "topic": "Kenapa mata berkedip ribuan kali sehari?",
        "script_data": {"hook": "15.000x sehari!", "script": script},
    }
    tmp_dir = ROOT / "data" / "output" / "_test_tpl_pack"
    tmp_dir.mkdir(parents=True, exist_ok=True)
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        with patch("app.html_studio.chat_completion", side_effect=RuntimeError("offline unit test")):
            for mode in TEMPLATE_PACK:
                out_html, plan = build_html_animation(draft, words, 20.0, tmp_dir / f"{mode}.html", mode=mode)
                assert out_html.exists() and out_html.stat().st_size > 15_000
                src = out_html.read_text(encoding="utf-8")
                assert "window.__animReady=true" in src and "thumb-clean" in src
                assert "CIREBON" not in src and "PLASTIK" not in src and "undefined" not in src
                m_cam = re.search(r"const CAM = (\[.*?\]);", src)
                assert m_cam, f"CAM missing in {mode}"
                cams = json.loads(m_cam.group(1))
                assert len(cams) >= 8
                for i in range(1, len(cams)):
                    assert abs(cams[i]["z0"] - cams[i - 1]["z1"]) < 0.001, f"Non-continuous zoom in {mode}"

        # 4. Telegram /html, /kartun../peta, callbacks style_13..21, main menu 2x2
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})
        kb = tg.get_main_keyboard()
        assert len(kb["inline_keyboard"]) == 2
        assert sum(len(row) for row in kb["inline_keyboard"]) == 4

        tg.handle_message(12345, "/html")
        for cmd in ("/kartun", "/chibi", "/maskot", "/robot", "/papercut", "/pixel", "/clay", "/komik", "/peta"):
            tg.handle_message(12345, cmd)
        for sid in range(13, 22):
            tg.handle_callback(12345, f"style_{sid}")
            assert tg.active_style == sid

        # 5. Agent brain detects all 9 new themes
        orch = MuseAgentOrchestrator(StudioToolbox(tg, 12345))
        expected = {
            "buat video kartun 2d": 13,
            "buat video chibi lucu": 14,
            "buat video maskot hewan": 15,
            "buat video robot": 16,
            "buat video paper cutout": 17,
            "buat video pixel art": 18,
            "buat video clay plastisin": 19,
            "buat video komik panel": 20,
            "buat video peta perjalanan": 21,
            "buat video anime": 2,
            "buat video whiteboard": 7,
            "buat video stickman": 8,
            "buat video html diorama": 11,
            "buat video infografis": 12,
        }
        for phrase, exp_sid in expected.items():
            got = orch._detect_style_from_text(phrase)
            assert got == exp_sid, f"'{phrase}' -> got {got}, expected {exp_sid}"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_bespoke_ai_scene_coder_and_no_silent_fallback():
    import shutil
    import tempfile
    from unittest.mock import patch

    from app.agent_brain import MuseAgentOrchestrator, StudioToolbox
    from app.ai import AIProviderError
    from app.ai_scene_coder import _validate_js_safety, generate_validated_bespoke_html
    from app.html_studio import build_html_animation, plan_html_scenes
    from app.subtitles import extract_word_timestamps
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent
    from app.thumbnail_studio import _build_thumb_copy

    # 1. Validasi keamanan JS & kontrak fungsi wajib
    for bad in (
        "window.buildWorld=function(){}; window.updateWorld=function(){}; <script>alert(1)</script>" + " " * 120,
        "window.buildWorld=function(){}; window.updateWorld=function(){}; fetch('https://x.test');" + " " * 120,
        "window.buildWorld=function(){}; window.updateWorld=function(){}; eval('1+1');" + " " * 120,
    ):
        try:
            _validate_js_safety(bad, "3d")
            raise AssertionError(f"Should reject unsafe JS: {bad[:60]}")
        except ValueError:
            pass

    for miss_mode, miss_js in (
        ("3d", "window.buildWorld = function(H){ " + "H.box(H.world,1,1,1,0,0,0,0xff0000); " * 5 + "};"),
        ("2d", "window.drawSomethingElse = function(ctx){ " + "ctx.fillRect(0,0,10,10); " * 10 + "};"),
    ):
        try:
            _validate_js_safety(miss_js, miss_mode)
            raise AssertionError(f"Should reject missing required handler for {miss_mode}")
        except ValueError:
            pass

    tmp_dir = Path(tempfile.mkdtemp(prefix="bespoke_ai_test_"))
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        topic = "Bagaimana mobil sport melaju stabil di jalan raya?"
        script = "Mobil sport melesat di jalan raya dan tetap menempel aspal berkat sayap belakang dan aliran udara downforce."
        draft = {"title": "Rahasia Mobil Sport Stabil", "topic": topic, "script_data": {"script": script}}
        words = extract_word_timestamps(None, script_text=script, total_seconds=12.0)
        plan = plan_html_scenes(draft, words, 12.0, mode="html_diorama", skip_llm=True)

        # 2. Self-healing retry loop + validasi Headless Chromium nyata (tolak gelap/2-mesh -> sukses diorama Tusuk Sate cerah!)
        calls = []

        def _fake_ai(sys_p, usr_p, **kwargs):
            calls.append(usr_p)
            if len(calls) == 1:
                dark_2mesh = (
                    "window.buildWorld = function(H, DATA){\n"
                    "  H._envBuilt = true;\n"
                    "  H.scene.background = new H.THREE.Color(0x050510);\n"
                    "  H.sphere(H.world, 1, 0, 1, 0, 0x00aa55);\n"
                    "  H.box(H.world, 0.4, 0.4, 0.4, 0, 2.2, 0, 0x94a3b8);\n"
                    "};\n"
                    "window.updateWorld = function(t, si, p, sc, H, DATA){\n"
                    "  H.trackCam(0, 1, 0, si * 25, 22, 14, 48);\n"
                    "};\n"
                )
                return dark_2mesh, "mock/dark_lazy"
            assert "PERBAIKI ERROR" in usr_p, "Attempt 2 wajib menerima umpan balik error!"
            n = len(plan["scenes"])
            meta = ", ".join(f"{{ label: 'BEAT {i + 1}', cue: 'TUSUK SATE' }}" for i in range(n))
            valid_js = (
                "window.THUMB_META = { line1: 'TUSUK SATE', line2: 'JADI CUAN', hook: 'Ubah rumah jadi kedai kopi', stat: '3X RAMAI' };\n"
                f"window.SCENE_META = [{meta}];\n"
                "var _S = {};\n"
                "window.buildWorld = function(H, DATA){\n"
                "  H.tJunction(H.world);\n"
                "  _S.shop = H.shop(H.world, 0, 0, 1.5, { name: 'KEDAI KOPI' });\n"
                "  _S.p1 = H.person(H.world, -3.5, 0, 5.2, { shirt: 0x2563eb, pose: 'wave' });\n"
                "  _S.p2 = H.person(H.world, 3.6, 0, 5.2, { shirt: 0xe11d48, hijab: 0xf472b6, pose: 'cheer' });\n"
                "  _S.flag = H.flag(H.world, 5.8, 0, 1.5, { scale: 0.72 });\n"
                "  _S.coins = H.coinStack(H.world, 0, 3.8, 1.5, 6);\n"
                "};\n"
                "window.updateWorld = function(t, si, p, sc, H, DATA){\n"
                "  if (_S.p1) _S.p1.pose(t, si % 2 === 0 ? 'wave' : 'talk');\n"
                "  H.trackCam(0, 1.6, 2.5, -28 + si * 18, 26, 16 + (si % 2) * 7, 46);\n"
                "};\n"
            )
            return valid_js, "mock/fixed"

        out_html = tmp_dir / "animation.html"
        with patch("app.ai_scene_coder.ai_code_completion", side_effect=_fake_ai):
            res_path, res_plan = generate_validated_bespoke_html("html_diorama", plan, out_html, max_attempts=3)
        assert len(calls) == 2, f"Expected 2 attempts (self-heal), got {len(calls)}"
        assert res_path.exists() and res_plan.get("bespoke_ai") is True
        assert res_plan.get("ai_coder_model") == "mock/fixed"
        html_3d = res_path.read_text(encoding="utf-8")
        assert (
            "_liftSkyColor" in html_3d
            and "tJunction: function(" in html_3d
            and "fruit: function(" in html_3d
            and "archipelago: function(" in html_3d
            and "showBeat: function(" in html_3d
            and "barChart3D: function(" in html_3d
            and "drivePath: function(" in html_3d
            and "nalaChar: function(" in html_3d
            and "gableRoof: function(" in html_3d
            and "flowPath: function(" in html_3d
            and "wrongX: function(" in html_3d
            and "skyDome" in html_3d
            and "antialias: true" in html_3d
            and "minDist = H._isCozyRoom ? 7.5 : 8.5" in html_3d
            and "PCFSoftShadowMap" in html_3d
            and "neighborHouse: function(" in html_3d
            and "narrowLot: function(" in html_3d
            and "fence: function(" in html_3d
        )

        # 2b. Pastikan lingkaran kuning (drawHighlight / drawCueTag) sudah dihapus dari render(t) 2D & template pack
        from app.ai_scene_coder import build_bespoke_2d_html
        sample_2d = build_bespoke_2d_html("html_whiteboard", plan, "window.drawCustomScene = function(){};")
        assert "nalaMascot2D: function(" in sample_2d and "particles2D: function(" in sample_2d
        assert "src.z1 <= 1.42" in sample_2d
        render_tail = sample_2d.split("function render(t){", 1)[1].split("function seek(", 1)[0]
        assert "drawHighlight(" not in render_tail and "drawCueTag(" not in render_tail

        # 2c. Pastikan gaya Cerita 3D NALA (22), Animasi Dinamis Mix (23), & 9 gaya baru (24..32) terdaftar lengkap
        from app.ai_scene_coder import STYLE_ART_DIRECTIONS
        from app.html_studio import resolve_html_render_profile
        from app.telegram_bot import STYLE_PRESETS
        assert 22 in STYLE_PRESETS and 23 in STYLE_PRESETS
        assert resolve_html_render_profile("html_nala_3d", "balanced")["render_mode"] == "3d"
        assert resolve_html_render_profile("html_dinamis", "balanced")["render_mode"] == "2d"
        new_modes = (
            (24, "html_rube"),
            (25, "html_morph"),
            (26, "html_fpv"),
            (27, "html_popup"),
            (28, "html_origami"),
            (29, "html_dapur"),
            (30, "html_siklus"),
            (31, "html_platformer"),
            (32, "html_tutorial"),
        )
        for sid, mname in new_modes:
            assert sid in STYLE_PRESETS, f"Style {sid} missing from STYLE_PRESETS"
            assert mname in STYLE_ART_DIRECTIONS, f"Mode {mname} missing from STYLE_ART_DIRECTIONS"
            assert resolve_html_render_profile(mname, "balanced")["render_mode"] == "2d"
        sample_pack = build_bespoke_2d_html("html_popup", plan, "window.drawCustomScene = function(){};")
        for needle in (
            "popupBook: function(",
            "phoneUI: function(",
            "rubeStage: function(",
            "platformerStage: function(",
            "origamiShape: function(",
            "morphShape: function(",
            "fpvStage: function(",
            "kitchenStage: function(",
            "weatherStage: function(",
            "stepCard: function(",
        ):
            assert needle in sample_pack, f"Missing H2 helper: {needle}"

        tpl_html = tmp_dir / "tpl_check.html"
        build_html_animation(draft, words, 12.0, tpl_html, mode="tpl_clay", require_ai=False)
        tpl_tail = tpl_html.read_text(encoding="utf-8").split("function render(t){", 1)[1].split("function seek(", 1)[0]
        assert "drawHighlight(" not in tpl_tail and "drawCueTag(" not in tpl_tail

        # 3. Strict NO silent fallback ke template lokal statis
        fail_html = tmp_dir / "fail.html"
        with patch("app.ai_scene_coder.ai_code_completion", side_effect=AIProviderError("quota habis")):
            try:
                build_html_animation(draft, words, 12.0, fail_html, mode="tpl_clay", require_ai=True)
                raise AssertionError("Harus raise AIProviderError saat AI gagal dan require_ai=True!")
            except AIProviderError:
                pass
        assert not fail_html.exists(), "Tidak boleh menulis HTML statis cadangan saat require_ai=True!"

        # 4. Copy thumbnail Indonesia 17.000 pulau utuh (bukan PUNYA LEBIH)
        id_copy = _build_thumb_copy(
            "Kenapa Indonesia bisa punya lebih dari 17.000 pulau?",
            topic="Kenapa Indonesia bisa punya lebih dari 17.000 pulau?",
            stat_hint="17.000+",
        )
        combined = f"{id_copy['line1']} {id_copy['line2']}".upper()
        assert "17.000" in combined and "INDONESIA" in combined, f"Bad copy: {id_copy}"
        assert not combined.strip().endswith("LEBIH"), f"Dangling headline: {id_copy}"

        # 5. Routing topik standalone langsung ke create_video + menu /properti /bisnis (home tetap 2x2)
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 1})
        kb = tg.get_main_keyboard()
        assert len(kb["inline_keyboard"]) == 2
        assert sum(len(row) for row in kb["inline_keyboard"]) == 4
        tg.handle_message(12345, "/properti")
        tg.handle_message(12345, "/bisnis")
        tg.handle_callback(12345, "prop_biz_topics")
        assert any("Properti" in str((d or {}).get("text", "")) for m, d in sent if m == "sendMessage")
        tg.handle_callback(12345, "menu_create", message_id=77)
        assert any(m == "editMessageText" and (d or {}).get("message_id") == 77 for m, d in sent)
        tg.handle_callback(12345, "ask_topic", message_id=77)
        assert any(m == "deleteMessage" and (d or {}).get("message_id") == 77 for m, d in sent)
        orch = MuseAgentOrchestrator(StudioToolbox(tg, 12345))
        act, _args, _note = orch._fallback_plan_action("Bagaimana mobil sport melaju stabil di jalan raya?")
        assert act == "create_video", f"Expected create_video, got {act}"
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_multi_account_social_vault_and_upload_queue():
    """Uji brankas akun sosmed privat (maks 10 YouTube/user), Composio, antrean upload lintas user, & proteksi DM."""
    import shutil
    from unittest.mock import patch
    import app.social_vault as sv
    from app.publishers import ComposioPublisher, publish_video_to_accounts
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent
    from app.upload_queue import UploadQueueManager

    tmp_dir = ROOT / "data" / "output" / "_test_multi_vault_queue"
    tmp_vault = ROOT / "data" / "_test_social_accounts"
    tmp_q_file = tmp_vault / "queue_jobs.json"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    shutil.rmtree(tmp_vault, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    tmp_vault.mkdir(parents=True, exist_ok=True)
    (tmp_dir / "video-final.mp4").write_bytes(b"fake-mp4-data")
    (tmp_dir / "caption_youtube.txt").write_text("Judul YT #shorts", encoding="utf-8")

    old_acc_dir = sv.ACCOUNTS_DIR
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    sv.ACCOUNTS_DIR = tmp_vault
    try:
        # 1. Maks 10 akun YouTube per user & isolasi ketat antar user Telegram
        for i in range(10):
            acc = sv.add_user_account("111001", "youtube", f"YT Channel {i+1}", {"refresh_token": f"rt_{i}"})
            assert acc["platform"] == "youtube"
        assert len(sv.get_user_accounts_for_platform("111001", "youtube")) == 10
        assert len(sv.get_user_accounts_for_platform("222002", "youtube")) == 0
        try:
            sv.add_user_account("111001", "youtube", "YT Channel 11", {"refresh_token": "rt_11"})
            raise AssertionError("Harus menolak akun YouTube ke-11!")
        except ValueError:
            pass

        # 2. Parse Composio + dry-run multi-account publish
        lbl, creds = sv.parse_credential_input("composio", "comp_api_123|conn_abc_999|YOUTUBE_UPLOAD_VIDEO")
        assert creds["api_key"] == "comp_api_123" and creds["connected_account_id"] == "conn_abc_999"
        c_acc = sv.add_user_account("222002", "composio", lbl, creds)
        cp = ComposioPublisher(creds=c_acc["credentials"])
        assert cp.ready()[0] is True
        dry_res = publish_video_to_accounts(tmp_dir, [c_acc], live=False, owner_tg_id="222002")
        assert len(dry_res) == 1 and dry_res[0]["status"] == "dry-run"

        # 3. Antrean upload persisten lintas user dengan retry otomatis & anti double-post
        events = []
        qm = UploadQueueManager(jobs_file=tmp_q_file, on_event=lambda ev, j: events.append((ev, j["job_id"], j["status"])), retry_delays=(0.05,))
        call_count = {"n": 0}

        def _mock_publish(vdir, accs, live=False, post_first_comment=False, owner_tg_id=""):
            call_count["n"] += 1
            if owner_tg_id == "111001" and call_count["n"] == 1:
                return [{"platform": "youtube", "account_id": "a1", "account_label": "YT 1", "status": "error", "note": "transient 503"}]
            return [{"platform": a["platform"], "account_id": a["account_id"], "account_label": a["label"], "status": "published", "note": "OK"} for a in accs]

        with patch("app.publishers.publish_video_to_accounts", side_effect=_mock_publish):
            j1, p1 = qm.enqueue("111001", "111001", tmp_dir.name, "Video User 1", live=True)
            j2, p2 = qm.enqueue("222002", "222002", tmp_dir.name, "Video User 2", live=True)
            assert p1 >= 1 and p2 >= 2
            assert qm.wait_until_idle(timeout=10.0)
        qm.stop(wait=True, timeout=5.0)
        jobs1 = qm.list_jobs("111001")
        jobs2 = qm.list_jobs("222002")
        assert jobs1[0]["status"] == "done" and jobs1[0]["attempts"] == 2
        assert jobs2[0]["status"] == "done" and jobs2[0]["attempts"] == 1

        # 4. Proteksi chat grup: menu_accounts ditolak di grup, diizinkan di DM
        tg = TelegramShortsAgent(token="dummy_token_test")
        sent = []
        tg.api_call = lambda method, data=None, files=None, timeout=None: (sent.append((method, data)) or {"message_id": 99})
        tg._chat_types["-100999"] = "supergroup"
        tg.show_accounts_menu("-100999")
        assert any("Khusus Chat Pribadi" in str((d or {}).get("text", "")) for m, d in sent if m == "sendMessage")
        tg.upload_queue.stop(wait=True, timeout=3.0)
    finally:
        sv.ACCOUNTS_DIR = old_acc_dir
        shutil.rmtree(tmp_dir, ignore_errors=True)
        shutil.rmtree(tmp_vault, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_voice_thumbnail_multiact_and_ratios():
    """Uji fix suara anti-bocor prompt, thumbnail setia judul, engine multi-babak/hewan 3D, rasio layar, & menu bersih."""
    from app.ai_scene_coder import build_bespoke_3d_html
    from app.html_studio import resolve_html_render_profile
    from app.telegram_bot import STATE_FILE, STYLE_PRESETS, TelegramShortsAgent
    from app.thumbnail_studio import _build_thumb_copy

    voice_src = (ROOT / "app" / "voice.py").read_text(encoding="utf-8")
    assert "Say enthusiastically" not in voice_src, "Prompt bahasa Inggris masih ada di app/voice.py!"

    copy_meta = _build_thumb_copy(
        "Mengapa Kuda Nil Disebut Kuda?",
        topic="Mengapa Kuda Nil Disebut Kuda?",
        thumb_meta={"line1": "BUKAN KUDA", "line2": "PAUS & LUMBA", "stat": "100% NON-KUDA"},
    )
    joined_thumb = (copy_meta["line1"] + " " + copy_meta["line2"] + " " + copy_meta.get("stat", "")).upper()
    assert "KUDA NIL" in joined_thumb, f"Thumbnail seharusnya memuat 'KUDA NIL', dapat: {copy_meta}"
    assert "PAUS" not in joined_thumb and "LUMBA" not in joined_thumb and "NON-KUDA" not in joined_thumb, f"Thumbnail ngarang: {copy_meta}"

    expected_dims = {
        "9:16": (720, 1280),
        "16:9": (1280, 720),
        "1:1": (720, 720),
        "4:5": (720, 900),
    }
    for ar, (ew, eh) in expected_dims.items():
        prof = resolve_html_render_profile("html_diorama", "fast", aspect_ratio=ar)
        assert (prof["out_w"], prof["out_h"]) == (ew, eh), f"Dimensi rasio {ar} salah: {prof}"

    dummy_plan = {
        "title": "Mengapa Kuda Nil Disebut Kuda?",
        "topic": "Mengapa Kuda Nil Disebut Kuda?",
        "aspect_ratio": "16:9",
        "duration": 10.0,
        "scenes": [{"label": "KUDA NIL", "start": 0.0, "dur": 10.0, "text": "Kuda nil bukan kuda."}],
        "words": [],
    }
    html_3d = build_bespoke_3d_html(dummy_plan, "window.buildWorld=function(){};window.updateWorld=function(){};")
    for tok in ("animal: function(", "createAct: function(", "setAct: function(", "_cssCol", 'class="landscape"', "trans-fx"):
        assert tok in html_3d, f"Token wajib {tok!r} tidak ditemukan di HTML 3D!"

    for sid, (lbl, _desc) in STYLE_PRESETS.items():
        assert "HTML " not in lbl and "HTML" != lbl.strip(), f"Label style {sid} masih memuat kata HTML: {lbl}"

    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        tg = TelegramShortsAgent(token="dummy_token_test")
        tg.api_call = lambda method, data=None, files=None, timeout=None: {"message_id": 5}
        tg.handle_callback(12345, "ratio_16:9")
        assert tg.aspect_ratio == "16:9", f"Callback ratio_16:9 gagal persist: {tg.aspect_ratio}"
        tg.handle_callback(12345, "ratio_9:16")
        assert tg.aspect_ratio == "9:16"
        tg.upload_queue.stop(wait=True, timeout=3.0)
    finally:
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_turbo_cover_picker_style_guides_nala_duration_and_sequel():
    """Uji preset turbo 480p, panduan/batasan gaya, pilih tema cover, tokoh NALA, durasi dinamis, & sekuel baru."""
    import inspect
    from app.ai import generate_script
    from app.ai_scene_coder import build_bespoke_3d_html
    from app.analytics import generate_sequel_topic
    from app.html_studio import (
        CHARACTER_PRESETS,
        STYLE_GUIDES,
        recommend_style_for_topic,
        resolve_html_render_profile,
    )
    from app.remotion_bridge import resolve_preset
    from app.telegram_bot import DURATION_PRESETS, STATE_FILE, STYLE_PRESETS, TelegramShortsAgent
    from app.thumbnail_studio import THUMBNAIL_THEME_PRESETS, _pick_theme

    # 1. Preset turbo 480p lintas rasio + resolve_preset mempertahankan 'turbo'
    assert resolve_preset("turbo") == "turbo"
    for ar, (tw, th) in {"9:16": (480, 854), "16:9": (854, 480), "1:1": (480, 480), "4:5": (480, 600)}.items():
        p = resolve_html_render_profile("html_diorama", "turbo", aspect_ratio=ar)
        assert (p["out_w"], p["out_h"]) == (tw, th) and p["workers"] == 2, f"Turbo {ar} salah: {p}"

    # 2. Panduan & batasan semua gaya + deteksi kecocokan topik
    for sid in STYLE_PRESETS:
        assert sid in STYLE_GUIDES and STYLE_GUIDES[sid]["best_for"] and STYLE_GUIDES[sid]["avoid"], f"STYLE_GUIDES kurang sid={sid}"
    r_app = recommend_style_for_topic("Tutorial cara daftar aplikasi WhatsApp di HP", 11)
    assert not r_app["ok"] and r_app["recommended_style"] == 32
    r_prop = recommend_style_for_topic("Desain rumah lahan sempit 4 meter", 22)
    assert not r_prop["ok"] and r_prop["recommended_style"] == 11
    r_ok = recommend_style_for_topic("Desain rumah lahan sempit 4 meter", 11)
    assert r_ok["ok"]

    # 3. Tema thumbnail & override theme_index
    assert len(THUMBNAIL_THEME_PRESETS) == 7
    idx, th = _pick_theme("apapun", "judul", theme_idx=3)
    assert idx == 3 and th["name"] == "Volt Emerald"

    # 4. Karakter yang dapat dipilih & tertanam di HTML 3D
    assert set(CHARACTER_PRESETS.keys()) >= {"nala", "raka", "siti", "prof", "koko", "robo"}
    html_nala = build_bespoke_3d_html(
        {"title": "Tes", "topic": "Tes", "character": "prof", "aspect_ratio": "9:16", "duration": 8.0, "scenes": [{"label": "TES", "start": 0, "dur": 8, "text": "Tes."}], "words": []},
        "window.buildWorld=function(){};window.updateWorld=function(){};",
    )
    assert "prof:" in html_nala and "robo:" in html_nala and "hijab" in html_nala and "FAST_REC ? 4 : 2" in html_nala

    # 5. Durasi dinamis (>1 menit / <1 menit) & sekuel baru (tanpa ketergantungan jaringan saat unit test)
    from unittest.mock import patch
    assert "duration_mode" in inspect.signature(generate_script).parameters
    assert set(DURATION_PRESETS.keys()) == {"auto", "short", "medium", "long"}
    with patch("app.ai.chat_completion", return_value=('{"sequel_title": "Perbandingan Kuda Nil vs Badak di Sungai Afrika", "hook": "Sama-sama besar, siapa lebih kuat?"}', "mock")):
        sq = generate_sequel_topic("Mengapa Kuda Nil Disebut Kuda?", exclude_titles=["Mengapa Kuda Nil Disebut Kuda?"])
    assert isinstance(sq, dict) and sq.get("sequel_title") and sq["sequel_title"].strip().lower() != "mengapa kuda nil disebut kuda?"
    assert "Bagian 2:" not in sq["sequel_title"]

    # 6. Callback Telegram baru (preset_turbo, dur_long, char_prof, thumb_2, vcov)
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        tg = TelegramShortsAgent(token="dummy_token_test")
        tg.api_call = lambda method, data=None, files=None, timeout=None: {"message_id": 8}
        tg.handle_callback(12345, "preset_turbo")
        assert tg.preset == "turbo"
        tg.handle_callback(12345, "dur_long")
        assert tg.duration_mode == "long"
        tg.handle_callback(12345, "char_prof")
        assert tg.character == "prof"
        tg.handle_callback(12345, "thumb_2")
        assert tg.thumb_theme == "2"
        tg.upload_queue.stop(wait=True, timeout=3.0)
    finally:
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_round3_lang_seo_zoom_kokbisa_autosend():
    """Uji fitur Round 3: multi-bahasa, helper objek nyata 3D + Kok Bisa hijab, SEO viral, sekuel nyambung, & fallback sendDocument."""
    import shutil
    from unittest.mock import patch
    from app.ai_scene_coder import build_bespoke_3d_html
    from app.analytics import generate_sequel_topic
    from app.radar import generate_viral_seo_ideas
    from app.telegram_bot import STATE_FILE, TelegramShortsAgent
    from app.voice import LANGUAGE_PRESETS

    # 1. Multi-bahasa id/en/zh/ja
    assert set(LANGUAGE_PRESETS.keys()) >= {"id", "en", "zh", "ja"}

    # 2. Objek nyata 3D (plant, bowl, sun3D, crowd) + fix hijab Siti (z=-0.28)
    html_3d = build_bespoke_3d_html(
        {
            "title": "Bagaimana matahari dan tanaman memberi makanan?",
            "topic": "Bagaimana matahari dan tanaman memberi makanan?",
            "character": "siti",
            "aspect_ratio": "9:16",
            "duration": 12.0,
            "scenes": [{"label": "MATAHARI", "start": 0, "dur": 12, "text": "Matahari membantu tanaman."}],
            "words": [],
        },
        "window.buildWorld=function(){};window.updateWorld=function(){};",
    )
    for tok in ("plant: function(", "bowl: function(", "sun3D: function(", "crowd: function(", "z=-0.28"):
        assert tok in html_3d, f"Token Round 3 hilang di HTML 3D: {tok!r}"

    # 3. Ide SEO viral (mock chat_completion)
    mock_seo = '[{"title":"Kenapa Uang Bisa Hilang Pelan-pelan?","hook":"Inflasi diam-diam memakan tabunganmu!","keywords":["inflasi","uang","keuangan"],"viral_score":93,"best_style":12}]'
    with patch("app.ai.chat_completion", return_value=(mock_seo, "mock")):
        ideas = generate_viral_seo_ideas(niche="sains", language="en", count=5)
    assert ideas and ideas[0]["title"] and ideas[0]["keywords"] and ideas[0]["viral_score"] >= 75

    # 4. Sekuel nyambung membaca script Part 1 & mengembalikan continuity_brief
    mock_seq = '{"sequel_title":"Rahasia Klorofil Saat Malam Hari","hook":"Di Part 1 kita bahas matahari, lalu bagaimana malam hari?","continuity_brief":"Lanjutkan proses fotosintesis dari Part 1 menuju respirasi malam."}'
    with patch("app.ai.chat_completion", return_value=(mock_seq, "mock")):
        sq = generate_sequel_topic(
            "Bagaimana matahari dan tanaman memberi makanan?",
            parent_script="Matahari menyinari daun hijau agar tanaman memasak glukosa.",
            language="id",
        )
    assert sq.get("continuity_brief") and sq.get("sequel_title")

    # 5. Fallback sendVideo -> sendDocument + callbacks bahasa & SEO
    tmp_dir = ROOT / "data" / "output" / "_test_round3_autosend"
    shutil.rmtree(tmp_dir, ignore_errors=True)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    fake_mp4 = tmp_dir / "video-final.mp4"
    fake_mp4.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"0" * 2048)
    old_state = STATE_FILE.read_bytes() if STATE_FILE.exists() else None
    try:
        tg = TelegramShortsAgent(token="dummy_token_test")
        calls = []

        def _fake_api(method, data=None, files=None, timeout=None):
            calls.append((method, data))
            if method == "sendVideo":
                return None
            if method == "sendDocument":
                return {"message_id": 101}
            return {"message_id": 102}

        tg.api_call = _fake_api
        with patch("time.sleep"):
            ok = tg.send_video(12345, fake_mp4, caption="Tes kirim")
        assert ok is True, "send_video harus fallback ke sendDocument dan return True!"
        assert sum(1 for m, _ in calls if m == "sendVideo") == 3
        assert any(m == "sendDocument" for m, _ in calls)

        tg.handle_callback(12345, "lang_en")
        assert tg.language == "en"
        tg.handle_callback(12345, "lang_ja")
        assert tg.language == "ja"
        with patch("app.ai.chat_completion", return_value=(mock_seo, "mock")):
            tg.handle_callback(12345, "seo_ideas")
        assert any("SEO" in str((d or {}).get("text", "")) for m, d in calls if m == "sendMessage")
        tg.upload_queue.stop(wait=True, timeout=3.0)
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)
        if old_state is None:
            STATE_FILE.unlink(missing_ok=True)
        else:
            STATE_FILE.write_bytes(old_state)


def test_round4_storyboard_tracking_and_antirepeat():
    """Uji storyboard berurutan 8-12 shot, tracking objek 3D/2D, props baru, & validator anti-pengulangan modulo."""
    from unittest.mock import patch
    from app.ai_scene_coder import (
        _validate_js_safety,
        build_bespoke_2d_html,
        build_bespoke_3d_html,
        plan_storyboard_from_voice,
    )

    # 1. Storyboard 42s / 36 beat -> 8..12 shot berurutan tanpa celah
    scenes = [
        {"start": round(i * 1.16, 2), "dur": 1.16, "text": f"Beat narasi nomor {i + 1} tentang topik."}
        for i in range(36)
    ]
    plan = {
        "title": "Kenapa baru gajian saldo ATM langsung bocor?",
        "topic": "Kenapa baru gajian saldo ATM langsung bocor?",
        "duration": 42.0,
        "language": "id",
        "scenes": scenes,
        "words": [],
    }
    mock_sb = '{"shots": [' + ",".join(
        f'{{"shot_id":{k},"scene_title":"SHOT {k+1}","hero_object":"Objek Unik {k+1}","props":["p{k}"],"cam_motion":"wide_to_closeup","cam_focus_2d":{{"x":360,"y":540,"z0":0.96,"z1":1.30}},"cam_focus_3d":{{"az":10,"el":20,"dist_wide":22,"dist_close":9.5}}}}'
        for k in range(10)
    ) + ']}'
    with patch("app.ai_scene_coder.chat_completion", return_value=(mock_sb, "mock")):
        shots = plan_storyboard_from_voice(plan, "html_nala_3d")
    assert 8 <= len(shots) <= 12, f"Expected 8..12 shots, got {len(shots)}"
    assert shots[0]["start_si"] == 0 and shots[-1]["end_si"] == 35
    for i in range(1, len(shots)):
        assert shots[i]["start_si"] == shots[i - 1]["end_si"] + 1, "Storyboard ada celah/overlap!"

    # 2. Validator menolak modulo si % 4 pada 2D & createAct < 6 pada 3D (saat storyboard_len >= 6)
    bad_2d = "window.drawCustomScene = function(ctx,t,si,p,H2,DATA){ switch(si % 4){ case 0: break; } " + ("// pad\n" * 15) + "};"
    try:
        _validate_js_safety(bad_2d, "2d", storyboard_len=10)
        raise AssertionError("Harus menolak switch(si % 4) saat storyboard_len=10!")
    except ValueError as exc:
        assert "modulo" in str(exc).lower()

    good_2d = "window.drawCustomScene = function(ctx,t,si,p,H2,DATA){ var s=H2.shotIndex(si); switch(s){ case 0: break; } " + ("// pad\n" * 15) + "};"
    _validate_js_safety(good_2d, "2d", storyboard_len=10)

    bad_3d = "window.buildWorld=function(H){H.createAct(0);H.createAct(1);H.createAct(2);};window.updateWorld=function(){};" + ("// pad\n" * 15)
    try:
        _validate_js_safety(bad_3d, "3d", storyboard_len=10)
        raise AssertionError("Harus menolak < 6 createAct saat storyboard_len=10!")
    except ValueError as exc:
        assert "createAct" in str(exc)

    # 3. Runtime 3D & 2D memuat helper tracking objek, shotIndex, shotProgress, & props sehari-hari
    html_3d = build_bespoke_3d_html(plan, "window.buildWorld=function(){};window.updateWorld=function(){};")
    for tok in ("shotIndex: function(", "shotProgress: function(", "focusObj: function(", "camShot: function(", 'k === "wallet"', 'k === "atm"', 'k === "trash"', 'k === "laptop"', 'k === "bag"', 'k === "ticket"', 'k === "cup"'):
        assert tok in html_3d, f"Token 3D Round 4 hilang: {tok!r}"

    html_2d = build_bespoke_2d_html("html_stickman", plan, "window.drawCustomScene=function(){};")
    for tok in ("shotIndex: function(", "shotProgress: function(", "sbShot.cam_focus_2d", "bonus"):
        assert tok in html_2d, f"Token 2D Round 4 hilang: {tok!r}"


if __name__ == "__main__":
    test_captions()
    test_prompts_and_scenes()
    test_subtitles()
    test_voice_split()
    test_find_font()
    test_ai_config_and_slugify()
    test_karaoke_ass()
    test_radar_and_quiz()
    test_infographics_and_sfx()
    test_new_pro_features()
    test_explainer_upgrade_features()
    test_director_engines_upgrade()
    test_free_gemini_pro_and_elevenlabs_stack()
    test_muse_autonomous_agent()
    test_blender_cinema_and_human_voice()
    test_html_studio_and_clean_menus()
    test_3d_carousel_upgrade()
    test_telegram_video_size_cap()
    test_dynamic_unlimited_html_and_viral_thumbnails()
    test_html_template_pack_12_themes()
    test_bespoke_ai_scene_coder_and_no_silent_fallback()
    test_multi_account_social_vault_and_upload_queue()
    test_voice_thumbnail_multiact_and_ratios()
    test_turbo_cover_picker_style_guides_nala_duration_and_sequel()
    test_round3_lang_seo_zoom_kokbisa_autosend()
    test_round4_storyboard_tracking_and_antirepeat()
    print("[OK] SEMUA UNIT TESTS BERHASIL 100%!")
