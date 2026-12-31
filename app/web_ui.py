"""Web UI Remote (Dashboard Seluler & Web Responsif).
Memungkinkan Anda mengontrol produksi Shorts dari layar HP (Smartphone) atau browser
melalui jaringan Wi-Fi lokal, tanpa harus duduk di depan laptop.
Ditenagai oleh Flask lokal yang ringan dan cepat.
"""

import json
import threading
from pathlib import Path
from flask import Flask, jsonify, render_template_string, request, send_file

from .ai import AIProviderError, check_ai_health
from .local_agent import get_local_agent_status, set_local_agent_mode
from .config import ROOT
from .main import cmd_auto, cmd_batch
from .queue import OUTPUT
from .radar import get_curated_knowledge_bank, get_random_viral_idea, fetch_wikipedia_did_you_know
from .analytics import get_analytics_summary, generate_sequel_topic
from .remotion_bridge import is_remotion_available

app = Flask(__name__)

HTML_TEMPLATE = """<!DOCTYPE html>
<html lang="id">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>🎌 Anime Shorts Studio Web — Mobile Remote</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <style>
    body { background-color: #0b0f19; font-family: system-ui, -apple-system, sans-serif; }
  </style>
</head>
<body class="text-slate-100 min-h-screen p-3 md:p-6 pb-12">
  <div class="max-w-xl mx-auto space-y-5">

    <!-- Header -->
    <div class="bg-slate-900 border border-sky-500/40 rounded-2xl p-5 shadow-xl text-center space-y-2">
      <div class="inline-block bg-sky-950 text-sky-400 text-xs font-bold px-3 py-1 rounded-full border border-sky-700">
        🎌 MOBILE REMOTE DASHBOARD
      </div>
      <h1 class="text-xl md:text-2xl font-black text-transparent bg-clip-text bg-gradient-to-r from-sky-400 via-amber-300 to-emerald-400">
        Anime Shorts Studio Pro
      </h1>
      <p class="text-xs text-slate-400">Generate video otomatis + Photo Carousel dari smartphone Anda!</p>
    </div>

    <!-- Form Kontrol -->
    <div class="bg-slate-900/90 border border-slate-800 rounded-2xl p-5 shadow-lg space-y-4">
      <div>
        <label class="block text-xs font-bold text-sky-400 mb-1">🎏 TOPIK VIDEO SHORTS</label>
        <div class="flex gap-2">
          <input type="text" id="topicInput" placeholder="Ketik topik bebas (Contoh: Kenapa kucing takut air?)..."
                 class="w-full bg-slate-800 border border-slate-700 rounded-xl px-4 py-3 text-sm focus:outline-none focus:border-sky-500 text-white">
          <button onclick="fetchRandomIdea()" title="Acak Ide Viral"
                  class="bg-emerald-600 hover:bg-emerald-500 text-white font-bold px-3 rounded-xl text-xs whitespace-nowrap shadow-md">
            📡 Acak
          </button>
          <button onclick="fetchWikiIdea()" title="Ambil Fakta Wikipedia ID"
                  class="bg-purple-600 hover:bg-purple-500 text-white font-bold px-3 rounded-xl text-xs whitespace-nowrap shadow-md">
            🌐 Wiki
          </button>
        </div>
      </div>

      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="block text-xs font-bold text-amber-400 mb-1">🎨 GAYA ART</label>
          <select id="styleSelect" class="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2.5 text-xs text-white">
            <option value="33" selected>🎬 Hybrid 2.5D Cinema (Gambar AI Per-Shot + Parallax 30fps)</option>
            <option value="22">🧪 3D Kok Bisa (Studio .glb &amp; Tokoh)</option>
            <option value="11">🧊 3D Diorama (.glb Multi-Zone)</option>
            <option value="7">✍️ Whiteboard 2D (SVG + Aset Kaya)</option>
            <option value="8">🧍 Stickman 2D (Auto-Tracking + Aset)</option>
            <option value="12">📊 Infografis 2D Modern</option>
            <option value="6">✨ Motion Graphics 2D Viral 1080p (Remotion)</option>
            <option value="5">🎭 3D Toon Remotion (Three.js)</option>
            <option value="2">🎌 Anime 2D (ZeroGPU)</option>
            <option value="3">🎨 Kartun 2D Datar</option>
            <option value="1">🧊 3D Low-poly (ZeroGPU)</option>
            <option value="4">🎬 Sinematik Sains 4K</option>
          </select>
        </div>
        <div>
          <label class="block text-xs font-bold text-emerald-400 mb-1">🎙️ SUARA</label>
          <select id="voiceSelect" class="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2.5 text-xs text-white">
            <option value="id-ID-ArdiNeural">Ardi (Pria Indo)</option>
            <option value="id-ID-GadisNeural">Gadis (Wanita Indo)</option>
            <option value="en-US-ChristopherNeural">Christopher (US Cuan)</option>
          </select>
        </div>
      </div>

      <!-- Opsi Tambahan -->
      <div class="bg-slate-950/70 p-3 rounded-xl border border-slate-800 space-y-2">
        <div>
          <label class="block text-xs font-bold text-cyan-400 mb-1">🤖 AGENT LOKAL (ANIMASI)</label>
          <select id="localAgentSelect" class="w-full bg-slate-800 border border-slate-700 rounded-xl px-3 py-2 text-xs text-white">
            <option value="auto">Auto (Cloud AI → LLM Lokal → Offline Agent)</option>
            <option value="local">Agent Lokal Utama (LLM Lokal / Offline Built-in)</option>
            <option value="local_only">100% Lokal Offline (0 Token Cloud)</option>
          </select>
        </div>
        <label class="flex items-center gap-2 cursor-pointer text-xs text-sky-300 font-semibold">
          <input type="checkbox" id="globalDubCheck" class="rounded bg-slate-800 border-slate-700 text-sky-500">
          <span>🌎 Auto-Dubbing Global (US English & Spanish) — CPM 10x</span>
        </label>
      </div>

      <!-- Tombol Eksekusi -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-2">
        <button id="btnGenerate" onclick="startGeneration()"
                class="w-full bg-gradient-to-r from-sky-500 to-blue-600 hover:from-sky-400 hover:to-blue-500 text-white font-bold py-3 px-4 rounded-xl shadow-lg transition-all text-xs tracking-wide">
          🚀 BUAT 1 VIDEO (1-KLIK)
        </button>
        <button id="btnBatch" onclick="startBatchWeekly()"
                class="w-full bg-gradient-to-r from-amber-500 to-orange-600 hover:from-amber-400 hover:to-orange-500 text-white font-bold py-3 px-4 rounded-xl shadow-lg transition-all text-xs tracking-wide">
          🏭 PABRIK 21 VIDEO (7 HARI FYP)
        </button>
      </div>

      <!-- Status Progress -->
      <div id="statusBox" class="hidden bg-slate-950 p-4 rounded-xl border border-slate-800 text-center space-y-2">
        <div class="animate-spin inline-block w-6 h-6 border-2 border-sky-400 border-t-transparent rounded-full"></div>
        <p id="statusText" class="text-xs text-sky-300 font-medium">Sedang merakit video di komputer...</p>
      </div>
    </div>

    <!-- Hasil Video Siap Tonton & Asset Multi-Format -->
    <div id="resultBox" class="hidden bg-slate-900 border border-emerald-500/40 rounded-2xl p-5 shadow-xl space-y-4">
      <div class="flex items-center justify-between">
        <span class="text-xs font-bold text-emerald-400">✅ VIDEO FINAL SELESAI</span>
        <span id="videoTitle" class="text-xs text-slate-400 truncate max-w-[200px]"></span>
      </div>

      <video id="videoPlayer" controls class="w-full rounded-xl border border-slate-800 aspect-[9/16] bg-black max-h-[420px] mx-auto"></video>
      
      <div class="flex gap-2">
        <a id="downloadBtn" href="#" download class="w-full text-center bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold py-2.5 rounded-xl shadow">
          ⬇️ Download Video HD
        </a>
        <button onclick="requestSequel()" class="w-full bg-gradient-to-r from-purple-600 to-indigo-600 hover:from-purple-500 hover:to-indigo-500 text-white text-xs font-bold py-2.5 rounded-xl shadow">
          🔮 Buat Sekuel Part 2
        </button>
      </div>

      <!-- Photo Carousel Swipe Cards Section -->
      <div id="carouselBox" class="hidden bg-slate-950 p-3 rounded-xl border border-slate-800 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-sky-400">📸 Photo Carousel 6 Slide (TikTok / IG)</span>
          <span class="text-[10px] text-slate-400">1080x1920 HD Swipe</span>
        </div>
        <div id="carouselSlides" class="grid grid-cols-3 gap-2"></div>
      </div>

      <!-- Affiliate Pinned Comment & Utas Threads/X -->
      <div class="bg-slate-950 p-3 rounded-xl border border-slate-800 space-y-2">
        <div class="flex items-center justify-between">
          <span class="text-xs font-bold text-amber-400">💰 Affiliate Pinned Comment & Utas Threads</span>
          <button onclick="copyAffiliate()" class="text-[10px] bg-slate-800 hover:bg-slate-700 px-2 py-1 rounded text-slate-200">
            Salin Affiliate
          </button>
        </div>
        <textarea id="affiliateText" rows="3" readonly class="w-full bg-slate-900 border border-slate-800 rounded-lg p-2 text-xs text-slate-300"></textarea>
      </div>
    </div>

    <!-- Dashboard Analitik Harian -->
    <div class="bg-slate-900/90 border border-slate-800 rounded-2xl p-4 shadow-lg space-y-3">
      <div class="flex items-center justify-between">
        <span class="text-xs font-bold text-sky-400">📈 RINGKASAN PRODUKSI & ANALITIK</span>
        <button onclick="loadAnalytics()" class="text-[10px] text-sky-400 hover:underline">🔄 Refresh</button>
      </div>
      <div class="grid grid-cols-3 gap-2 text-center text-xs">
        <div class="bg-slate-800/60 p-2.5 rounded-xl border border-slate-700/50">
          <div class="text-[10px] text-slate-400">Total Video</div>
          <div id="statTotal" class="text-base font-black text-sky-300">0</div>
        </div>
        <div class="bg-slate-800/60 p-2.5 rounded-xl border border-slate-700/50">
          <div class="text-[10px] text-slate-400">Est. Tayangan</div>
          <div id="statViews" class="text-base font-black text-emerald-300">0</div>
        </div>
        <div class="bg-slate-800/60 p-2.5 rounded-xl border border-slate-700/50">
          <div class="text-[10px] text-slate-400">Kategori Top</div>
          <div id="statCat" class="text-xs font-bold text-amber-300 truncate">Sains</div>
        </div>
      </div>
    </div>

  </div>

  <script>
    let currentSlug = "";
    let currentTopic = "";

    async function fetchRandomIdea() {
      const res = await fetch('/api/random-idea');
      const data = await res.json();
      if (data.title) {
        document.getElementById('topicInput').value = data.title;
      }
    }

    async function fetchWikiIdea() {
      const res = await fetch('/api/wiki-ideas');
      const data = await res.json();
      if (data && data.length > 0) {
        const rand = data[Math.floor(Math.random() * data.length)];
        document.getElementById('topicInput').value = rand.title;
      }
    }

    async function startBatchWeekly() {
      if (!confirm("Mulai Pabrik Konten 7 Hari?\\nSistem akan memproduksi 21 video dan menjadwalkannya ke jam emas FYP (07:30, 12:15, 19:45 WIB) di background komputer Anda.")) {
        return;
      }
      document.getElementById('btnBatch').disabled = true;
      document.getElementById('statusBox').classList.remove('hidden');
      document.getElementById('statusText').innerText = "Pabrik Konten Aktif! 21 video sedang diproduksi di background...";
      try {
        const res = await fetch('/api/batch-weekly', { method: 'POST' });
        const data = await res.json();
        alert(data.message || 'Pabrik konten telah dimulai di background!');
      } catch (err) {
        alert('Gagal: ' + err.message);
      } finally {
        document.getElementById('btnBatch').disabled = false;
        document.getElementById('statusBox').classList.add('hidden');
        loadAnalytics();
      }
    }

    async function startGeneration() {
      const topic = document.getElementById('topicInput').value.trim();
      if (!topic) {
        alert('Silakan masukkan topik terlebih dahulu!');
        return;
      }

      currentTopic = topic;
      const style = document.getElementById('styleSelect').value;
      const voice = document.getElementById('voiceSelect').value;
      const globalDub = document.getElementById('globalDubCheck').checked;
      const localAgentMode = document.getElementById('localAgentSelect').value;

      document.getElementById('btnGenerate').disabled = true;
      document.getElementById('statusBox').classList.remove('hidden');
      document.getElementById('resultBox').classList.add('hidden');

      try {
        const res = await fetch('/api/generate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ topic, style: parseInt(style), voice, global_dub: globalDub, local_agent_mode: localAgentMode })
        });
        const data = await res.json();
        if (data.success) {
          currentSlug = data.slug;
          document.getElementById('statusBox').classList.add('hidden');
          document.getElementById('resultBox').classList.remove('hidden');
          document.getElementById('videoPlayer').src = '/api/video/' + encodeURIComponent(data.slug);
          document.getElementById('downloadBtn').href = '/api/video/' + encodeURIComponent(data.slug);
          document.getElementById('videoTitle').innerText = data.slug;

          loadPackageInfo(data.slug);
          loadAnalytics();
        } else {
          alert('Gagal: ' + (data.error || 'Terjadi kesalahan'));
          document.getElementById('statusBox').classList.add('hidden');
        }
      } catch (err) {
        alert('Error koneksi: ' + err.message);
        document.getElementById('statusBox').classList.add('hidden');
      } finally {
        document.getElementById('btnGenerate').disabled = false;
      }
    }

    async function loadPackageInfo(slug) {
      try {
        const res = await fetch('/api/package-info/' + encodeURIComponent(slug));
        const info = await res.json();

        // Render Carousel
        const carouselBox = document.getElementById('carouselBox');
        const carouselSlides = document.getElementById('carouselSlides');
        carouselSlides.innerHTML = '';
        if (info.carousel_slides && info.carousel_slides.length > 0) {
          carouselBox.classList.remove('hidden');
          info.carousel_slides.forEach(idx => {
            const a = document.createElement('a');
            a.href = `/api/carousel/${slug}/${idx}`;
            a.target = '_blank';
            a.className = 'block rounded-lg overflow-hidden border border-slate-700 bg-slate-800 hover:border-sky-400';
            a.innerHTML = `<img src="/api/carousel/${slug}/${idx}" class="w-full aspect-[9/16] object-cover"><div class="p-1 text-[10px] text-center text-slate-300">Slide ${idx}</div>`;
            carouselSlides.appendChild(a);
          });
        } else {
          carouselBox.classList.add('hidden');
        }

        // Pinned comment
        document.getElementById('affiliateText').value = info.pinned_comment || info.caption_tiktok || '';
      } catch (err) {
        console.error("Gagal load package info:", err);
      }
    }

    async function requestSequel() {
      if (!currentTopic) {
        alert("Topik belum terpasang.");
        return;
      }
      try {
        const res = await fetch('/api/sequel', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ topic: currentTopic })
        });
        const data = await res.json();
        if (data.sequel) {
          document.getElementById('topicInput').value = data.sequel;
          window.scrollTo({ top: 0, behavior: 'smooth' });
          alert("🔮 Sekuel Part 2 Disiapkan:\\n\\"" + data.sequel + "\\"\\n\\nKlik 'BUAT 1 VIDEO' untuk merakit!");
        }
      } catch (e) {
        alert("Gagal merancang sekuel: " + e.message);
      }
    }

    function copyAffiliate() {
      const txt = document.getElementById('affiliateText');
      txt.select();
      navigator.clipboard.writeText(txt.value);
      alert("Teks affiliate disalin ke clipboard!");
    }

    async function loadAnalytics() {
      try {
        const res = await fetch('/api/analytics');
        const data = await res.json();
        document.getElementById('statTotal').innerText = data.total_productions || 0;
        document.getElementById('statViews').innerText = (data.estimated_total_views || 0).toLocaleString();
        document.getElementById('statCat').innerText = data.top_category || 'Sains';
      } catch (e) {}
    }

    // Load initial analytics
    loadAnalytics();
  </script>
</body>
</html>
"""


@app.route("/")
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route("/api/random-idea")
def api_random_idea():
    idea = get_random_viral_idea()
    return jsonify(idea)


@app.route("/api/wiki-ideas")
def api_wiki_ideas():
    ideas = fetch_wikipedia_did_you_know(limit=6)
    return jsonify(ideas)


@app.route("/api/status")
def api_status():
    health = check_ai_health()
    health["remotion_ready"] = is_remotion_available()
    return jsonify(health)


@app.route("/api/analytics")
def api_analytics():
    summary = get_analytics_summary()
    return jsonify(summary)


@app.route("/api/sequel", methods=["POST"])
def api_sequel():
    data = request.get_json() or {}
    topic = data.get("topic", "").strip()
    if not topic:
        return jsonify({"error": "Topik wajib disertakan"}), 400
    sequel = generate_sequel_topic(topic)
    return jsonify({"sequel": sequel})


@app.route("/api/carousel/<slug>/<int:slide>")
def api_carousel_slide(slug, slide):
    slide_file = OUTPUT / slug / "carousel" / f"slide_{slide:02d}.png"
    if slide_file.exists():
        return send_file(slide_file, mimetype="image/png")
    return "Slide not found", 404


@app.route("/api/package-info/<slug>")
def api_package_info(slug):
    pkg_dir = OUTPUT / slug
    if not pkg_dir.exists():
        return jsonify({"error": "Package not found"}), 404

    slides = []
    carousel_dir = pkg_dir / "carousel"
    if carousel_dir.exists():
        for i in range(1, 10):
            if (carousel_dir / f"slide_{i:02d}.png").exists():
                slides.append(i)

    pinned = (pkg_dir / "pinned_comment.txt").read_text(encoding="utf-8") if (pkg_dir / "pinned_comment.txt").exists() else ""
    threads = (pkg_dir / "thread_x_threads.txt").read_text(encoding="utf-8") if (pkg_dir / "thread_x_threads.txt").exists() else ""
    caption_tiktok = (pkg_dir / "caption_tiktok.txt").read_text(encoding="utf-8") if (pkg_dir / "caption_tiktok.txt").exists() else ""

    return jsonify({
        "slug": slug,
        "carousel_slides": slides,
        "pinned_comment": pinned,
        "thread_x_threads": threads,
        "caption_tiktok": caption_tiktok
    })


@app.route("/api/batch-weekly", methods=["POST"])
def api_batch_weekly():
    def _run():
        class _BatchArgs:
            def __init__(self):
                self.count = 21
                self.weekly = True
                self.style = 6
                self.demo = False
        try:
            cmd_batch(_BatchArgs())
        except Exception as e:
            print(f"[Web Batch Error]: {e}")

    threading.Thread(target=_run, daemon=True).start()
    return jsonify({"success": True, "message": "Pabrik Konten 7 Hari (21 Video) berhasil dijalankan di background!"})


@app.route("/api/local-agent", methods=["GET", "POST"])
def api_local_agent():
    if request.method == "POST":
        data = request.get_json() or {}
        mode = str(data.get("mode") or "auto").strip().lower()
        set_local_agent_mode(mode)
    return jsonify(get_local_agent_status())


@app.route("/api/generate", methods=["POST"])
def api_generate():
    data = request.get_json() or {}
    topic = data.get("topic", "").strip()
    style = int(data.get("style", 6))
    voice = data.get("voice", "id-ID-ArdiNeural")
    global_dub = bool(data.get("global_dub", False))
    demo_mode = bool(data.get("demo", False))
    local_agent_mode = str(data.get("local_agent_mode") or "").strip().lower()
    if local_agent_mode:
        set_local_agent_mode(local_agent_mode)

    if not topic:
        return jsonify({"success": False, "error": "Topik wajib diisi"}), 400

    import os
    os.environ["EDGE_TTS_VOICE"] = voice

    class _Args:
        def __init__(self, t, s, gd, dm):
            self.topic = t
            self.style = s
            self.global_dub = gd
            self.demo = dm
            self.custom_instructions = ""
            self.custom_script = ""

    try:
        out_dir = cmd_auto(_Args(topic, style, global_dub, demo_mode))
        return jsonify({"success": True, "slug": out_dir.name})
    except AIProviderError as exc:
        return jsonify({"success": False, "error": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "error": str(exc)}), 500


@app.route("/api/video/<slug>")
def api_video(slug):
    lang = request.args.get("lang")
    if lang in ["en", "es"]:
        video_path = OUTPUT / slug / f"video-final-{lang}.mp4"
    else:
        video_path = OUTPUT / slug / "video-final.mp4"

    if video_path.exists():
        return send_file(video_path, mimetype="video/mp4")
    return "Video not found", 404


def run_server(host: str = "0.0.0.0", port: int = 5000):
    """Jalankan server web lokal untuk akses seluler."""
    print(f"\n=======================================================")
    print(f"  [WEB UI REMOTE AKTIF]")
    print(f"  - Buka di Komputer: http://localhost:{port}")
    print(f"  - Buka di HP (Wi-Fi): http://<IP_KOMPUTER_ANDA>:{port}")
    print(f"=======================================================\n")
    app.run(host=host, port=port, debug=False)


if __name__ == "__main__":
    run_server()
