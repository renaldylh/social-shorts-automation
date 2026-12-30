"""Adapter Paket 12 Template Animasi HTML (`app/templates_html/`).

Memuat 12 file HTML mandiri 9:16 unggahan pengguna, mengganti naskah (`SCENES`),
kamera zoom kontinu (`CAM`), ikon semantik, teks papan/label internal, subtitle
karaoke berbasis timestamp kata (`WORDS`), serta menambahkan mode `thumb-clean`
dan `window.__animReady` agar dapat direkam langsung oleh `record_html.mjs`
pada 30-60 FPS halus lengkap dengan thumbnail viral Shorts/TikTok.
"""

from __future__ import annotations

import html as _html
import json
import re
from pathlib import Path
from typing import Optional

from .config import ROOT

TEMPLATES_DIR = ROOT / "app" / "templates_html"

# Registry seluruh 12 template (style_id=None untuk 3 tema yang sudah punya engine kustom di html_studio.py)
TEMPLATE_PACK: dict[str, dict] = {
    "tpl_stickman": {
        "file": "01-stickman.html",
        "style_id": None,
        "cmd": None,
        "name": "HTML Stickman Classic",
        "desc": "Template stickman dengan grid kertas, balon pikir, dan zoom sorotan",
    },
    "tpl_kartun": {
        "file": "02-karakter-kartun.html",
        "style_id": 13,
        "cmd": "/kartun",
        "name": "HTML Kartun 2D",
        "desc": "Karakter kartun 2D ekspresif, langit dinamis, dan zoom sorotan",
    },
    "tpl_chibi": {
        "file": "03-karakter-chibi.html",
        "style_id": 14,
        "cmd": "/chibi",
        "name": "HTML Chibi Anime",
        "desc": "Karakter chibi pastel cerah dengan kilau bintang, hati, dan zoom sorotan",
    },
    "tpl_maskot": {
        "file": "04-maskot-hewan.html",
        "style_id": 15,
        "cmd": "/maskot",
        "name": "HTML Maskot Hewan",
        "desc": "Maskot kucing oranye lucu melompat & berkedip di taman cerah",
    },
    "tpl_robot": {
        "file": "05-robot.html",
        "style_id": 16,
        "cmd": "/robot",
        "name": "HTML Robot Tech",
        "desc": "Robot futuristik & jaringan cyber biru neon dengan zoom teknologi",
    },
    "tpl_whiteboard": {
        "file": "06-whiteboard.html",
        "style_id": None,
        "cmd": None,
        "name": "HTML Whiteboard Classic",
        "desc": "Template whiteboard klasik dengan sorotan stabilo dan zoom sketsa",
    },
    "tpl_papercut": {
        "file": "07-paper-cutout.html",
        "style_id": 17,
        "cmd": "/papercut",
        "name": "HTML Paper Cutout",
        "desc": "Efek lapisan kertas berlapis bayangan hangat (paper craft)",
    },
    "tpl_pixel": {
        "file": "08-pixel-art.html",
        "style_id": 18,
        "cmd": "/pixel",
        "name": "HTML Pixel Art",
        "desc": "Gaya game retro 8-bit piksel dengan awan bergerak & sorotan kotak",
    },
    "tpl_clay": {
        "file": "09-clay.html",
        "style_id": 19,
        "cmd": "/clay",
        "name": "HTML Clay Plastisin",
        "desc": "Gaya plastisin empuk menggemaskan dengan animasi kenyal (squash)",
    },
    "tpl_komik": {
        "file": "10-komik.html",
        "style_id": 20,
        "cmd": "/komik",
        "name": "HTML Komik Panel",
        "desc": "Panel komik halftone pop-art dengan efek suara dinamis & burst zoom",
    },
    "tpl_infografis": {
        "file": "11-infografis.html",
        "style_id": None,
        "cmd": None,
        "name": "HTML Infografis Classic",
        "desc": "Template infografis batang & donat persentase dengan karakter narator",
    },
    "tpl_peta": {
        "file": "12-peta-perjalanan.html",
        "style_id": 21,
        "cmd": "/peta",
        "name": "HTML Peta Perjalanan",
        "desc": "Peta rute perjalanan animasi dengan kendaraan & pin 5 tahap dinamis",
    },
}

TEMPLATE_STYLE_TO_MODE: dict[int, str] = {
    int(info["style_id"]): mode
    for mode, info in TEMPLATE_PACK.items()
    if info["style_id"] is not None
}

_ICON_RULES: list[tuple[tuple[str, ...], str]] = [
    (("mata", "kedip", "berkedip", "kelopak", "pupil", "kornea", "iris", "lihat", "penglihatan"), "eye"),
    (("air mata", "tetes", "lembap", "kering", "basah", "cairan", "pipa", "air"), "drop"),
    (("hujan", "gerimis", "badai"), "rain"),
    (("awan", "langit", "kabut", "uap"), "cloud"),
    (("matahari", "sinar", "panas", "pagi", "vitamin", "cahaya"), "sun"),
    (("malam", "bulan", "gelap", "tidur", "bintang"), "moon"),
    (("angin", "udara", "tiup", "napas"), "wind"),
    (("dingin", "es", "salju", "beku"), "snow"),
    (("ribu", "ribuan", "detik", "menit", "jam", "hari", "waktu", "cepat", "milidetik"), "clock"),
    (("otak", "chip", "sensor", "ai", "komputer", "hp", "smartphone", "baterai", "prosesor"), "chip"),
    (("jaringan", "internet", "sinyal", "koneksi", "wifi", "saraf"), "network"),
    (("listrik", "energi", "daya", "cas", "petir", "aksi"), "bolt"),
    (("kabel", "rute", "jalur", "koridor", "sambung"), "cable"),
    (("kamera", "video", "film", "layar", "edit", "foto", "jeda"), "film"),
    (("jantung", "cinta", "hati", "mood", "ceria", "sehat", "suka"), "heart"),
    (("tulang", "gigi", "tubuh", "otot"), "bone"),
    (("debu", "kotoran", "partikel", "bakteri"), "dots"),
    (("pohon", "daun", "hutan", "alam", "fotosintesis", "tanaman"), "leaf"),
    (("rumah", "kos", "kamar", "bangunan", "warung", "kota"), "home"),
    (("data", "grafik", "angka", "persen", "%", "naik", "rekor", "statistik"), "chart"),
    (("peta", "lokasi", "pulau", "negara", "jakarta", "perjalanan", "kereta"), "pin"),
    (("paket", "kotak", "barang", "kirim"), "packet"),
    (("game", "piksel", "retro", "main"), "pixel"),
    (("plastik", "botol", "minum"), "bottle"),
    (("kantong", "belanja", "tas"), "bag"),
    (("daur ulang", "hemat", "pakai ulang"), "recycle"),
    (("ember", "tampung"), "bucket"),
    (("orang", "manusia", "kita", "kamu"), "person"),
    (("benar", "tepat", "aman", "lindungi", "tameng", "selesai", "beres"), "check"),
]
_ICON_FALLBACKS = ["star", "bolt", "eye", "clock", "chip", "check", "heart", "pin", "chart", "sun"]
_ZOOM_LEVELS = [1.04, 1.38, 1.10, 1.48, 1.14, 1.44, 1.08, 1.46, 1.12, 1.42]


def _guess_template_icon(text: str, idx: int, prev: str = "") -> str:
    low = (text or "").lower()
    for kws, icon in _ICON_RULES:
        if any(k in low for k in kws) and icon != prev:
            return icon
    for off in range(len(_ICON_FALLBACKS)):
        cand = _ICON_FALLBACKS[(idx + off) % len(_ICON_FALLBACKS)]
        if cand != prev:
            return cand
    return "star"


def _extract_anchors(template_src: str) -> list[tuple[int, int, int]]:
    cam_m = re.search(r"const CAM\s*=\s*\[(.*?)\];", template_src, flags=re.S)
    if cam_m:
        found = re.findall(r"x\s*:\s*(\d+)\s*,\s*y\s*:\s*(\d+)\s*,\s*r\s*:\s*(\d+)", cam_m.group(1))
        if found:
            return [(int(x), int(y), int(r)) for x, y, r in found]
    return [(360, 560, 180), (480, 440, 160), (260, 620, 175), (360, 480, 195), (360, 620, 210)]


def _short_badge(text: str, fallback: str = "FAKTA", max_len: int = 16) -> str:
    clean = re.sub(r"[^\w\s.,!?%/+-]", "", str(text or "")).strip().upper()
    if not clean:
        return fallback
    if len(clean) <= max_len:
        return clean
    words = clean.split()
    out = []
    cur = 0
    for w in words:
        add = len(w) + (1 if out else 0)
        if out and cur + add > max_len:
            break
        out.append(w)
        cur += add
    return " ".join(out) if out else clean[:max_len]


def _pick_5_milestones(scenes: list[dict]) -> list[str]:
    if not scenes:
        return ["MULAI", "PROSES", "DETAIL", "FAKTA", "HASIL"]
    out: list[str] = []
    n = len(scenes)
    for k in range(5):
        si = min(n - 1, int(round(k * (n - 1) / 4.0))) if n > 1 else 0
        s = scenes[si]
        cand = _short_badge(s.get("visual_keyword") or s.get("label") or f"POIN {k + 1}", f"TAHAP {k + 1}", max_len=10)
        out.append(cand)
    return out


def _pick_3_info_labels(scenes: list[dict]) -> tuple[str, str, str]:
    cands: list[str] = []
    for s in scenes:
        tok = _short_badge(s.get("visual_keyword") or s.get("label"), "", max_len=9)
        if tok and tok not in cands:
            cands.append(tok)
        if len(cands) >= 3:
            break
    defaults = ["DATA 1", "DATA 2", "DATA 3"]
    while len(cands) < 3:
        cands.append(defaults[len(cands)])
    return cands[0], cands[1], cands[2]


def _js_escape_single(text: str) -> str:
    return str(text or "").replace("\\", "\\\\").replace("'", "\\'").replace("\n", " ").replace("\r", "")


def build_template_pack_html(mode: str, plan: dict, out_html_path: Path) -> Path:
    """Bangun 1 file HTML mandiri berbasis salah satu dari 12 template unggahan pengguna."""
    meta = TEMPLATE_PACK.get(mode)
    if not meta:
        raise ValueError(f"Mode template tidak dikenal: {mode}")
    tpl_path = TEMPLATES_DIR / meta["file"]
    if not tpl_path.exists():
        raise FileNotFoundError(f"File template tidak ditemukan: {tpl_path}")

    src = tpl_path.read_text(encoding="utf-8")
    anchors = _extract_anchors(src)
    plan_scenes = plan.get("scenes") or [
        {"dur": 4.0, "start": 0.0, "label": "FAKTA MENARIK", "text": str(plan.get("title") or "Fakta unik hari ini.")}
    ]

    # 1. Susun SCENES & CAM kontinu sesuai narasi
    dyn_scenes: list[dict] = []
    dyn_cams: list[dict] = []
    prev_icon = ""
    prev_z = _ZOOM_LEVELS[0]
    for i, s in enumerate(plan_scenes):
        st = round(float(s.get("start", 0.0)), 3)
        dur = round(max(0.9, float(s.get("dur", 2.5))), 3)
        lbl = _short_badge(s.get("label") or f"POIN {i + 1}", f"POIN {i + 1}", max_len=24)
        sub = str(s.get("text") or lbl).strip()
        raw_stat = _short_badge(s.get("stat") or "", "", max_len=10)
        badge = raw_stat if (raw_stat and len(raw_stat) >= 2) else f"#{i + 1}"
        dyn_scenes.append({
            "dur": dur,
            "start": st,
            "end": round(st + dur, 3),
            "label": lbl,
            "sub": sub,
            "badge": badge,
        })

        ax, ay, ar = anchors[i % len(anchors)]
        next_z = _ZOOM_LEVELS[(i + 1) % len(_ZOOM_LEVELS)]
        if abs(next_z - prev_z) < 0.22:
            next_z = 1.46 if prev_z < 1.25 else 1.06
        icon = _guess_template_icon(sub, i, prev=prev_icon)
        prev_icon = icon
        dyn_cams.append({
            "x": ax,
            "y": ay,
            "r": ar,
            "z0": round(prev_z, 2),
            "z1": round(next_z, 2),
            "cue": _short_badge(s.get("visual_keyword") or lbl, lbl[:20], max_len=22),
            "icon": icon,
        })
        prev_z = next_z

    scenes_json = json.dumps(dyn_scenes, ensure_ascii=False).replace("</", "<\\/")
    cam_json = json.dumps(dyn_cams, ensure_ascii=False).replace("</", "<\\/")
    words_json = json.dumps(plan.get("words") or [], ensure_ascii=False).replace("</", "<\\/")
    safe_title = _html.escape(str(plan.get("title") or meta["name"]))

    # 2. Patch <title> & CSS record/thumb-clean (penuh tanpa bingkai hitam)
    src = re.sub(r"<title>.*?</title>", f"<title>{safe_title}</title>", src, count=1, flags=re.S)
    src = re.sub(
        r"body\.record\s+#ctl\{display:none\}\s*body\.record\s+canvas\{[^}]*\}",
        "body.record #ctl{display:none} "
        "body.record #wrap{width:100vw;height:100vh;gap:0} "
        "body.record canvas{width:100vw;height:100vh;max-height:100vh;border-radius:0;box-shadow:none}",
        src,
        count=1,
    )

    # 3. Patch SCENES & tambahkan WORDS + _realSi
    scenes_repl = (
        f"const SCENES = {scenes_json};\n"
        f"const WORDS = {words_json};\n"
        "let _realSi = 0;"
    )
    src, n_sc = re.subn(r"const SCENES\s*=\s*\[.*?\];", lambda _m: scenes_repl, src, count=1, flags=re.S)
    if n_sc != 1:
        raise RuntimeError(f"Gagal mengganti SCENES pada {meta['file']}")

    # 4. Patch CAM kontinu
    src, n_cam = re.subn(r"const CAM\s*=\s*\[.*?\];", lambda _m: f"const CAM = {cam_json};", src, count=1, flags=re.S)
    if n_cam != 1:
        raise RuntimeError(f"Gagal mengganti CAM pada {meta['file']}")

    # Hindari karakter memotong bingkai atas pada label pil yang sangat panjang
    src = src.replace(
        "ctx.font='bold 42px Arial';const w=Math.min(660,ctx.measureText(scene.label).width+64);",
        "const _lfs=scene.label.length>19?34:42;ctx.font='bold '+_lfs+'px Arial';const w=Math.min(660,ctx.measureText(scene.label).width+60);",
    )
    src = src.replace("txt(scene.label,0,3,42,'#161616');", "txt(scene.label,0,3,_lfs,'#161616');")

    # 5. Ganti semua array teks contoh [si] di dalam drawStyle()
    src = src.replace("['?','!','~','★','OK'][si]", "['?','!','~','★','OK'][_realSi%5]")
    src = src.replace("['DRIP!','POW!','ZOOM!','YES!','WOW!'][si]", "['WOW!','POW!','ZOOM!','ZAP!','YES!'][_realSi%5]")
    src = re.sub(
        r"\[(?:'[^']*'\s*,\s*){3,}'[^']*'\s*\]\s*\[si\]",
        "((SCENES[_realSi]&&SCENES[_realSi].badge)||'FAKTA')",
        src,
    )
    # Hindari duplikasi & overlap cue-tag dengan papan teks di dalam drawStyle:
    # drawCueTag tetap tampil di luar transform kamera hanya saat bukan thumb-clean,
    # dengan posisi rapi di sisi atas/bawah yang tidak menabrak label pil.
    src = src.replace(
        "let y=cam.sy-c.r*cam.z-38;\n if(y<185)y=cam.sy+c.r*cam.z+38;",
        "let y=cam.sy+c.r*cam.z+40;\n if(y>980)y=Math.max(195,cam.sy-c.r*cam.z-40);",
    )

    # Patch label khusus pada peta perjalanan & infografis agar 100% mengikuti topik
    if meta["file"] == "12-peta-perjalanan.html":
        ms = _pick_5_milestones(plan_scenes)
        ms_js = "[" + ",".join(f"'{_js_escape_single(x)}'" for x in ms) + "]"
        src = src.replace("const names=['JAKARTA','CIREBON','SEMARANG','SOLO','YOGYA'];", f"const names={ms_js};")
    elif meta["file"] == "11-infografis.html":
        l1, l2, l3 = _pick_3_info_labels(plan_scenes)
        src = src.replace("'KANTONG'", f"'{_js_escape_single(l1)}'")
        src = src.replace("'BOTOL'", f"'{_js_escape_single(l2)}'")
        src = src.replace("'MANUSIA'", f"'{_js_escape_single(l3)}'")
        src = src.replace("txt('TAHUN',", "txt('SKOR',")
        src = src.replace("const data=[[150,", "const data=[[150,")

    # 6. Upgrade drawSub agar sinkron ke timestamp kata (WORDS)
    draw_sub_new = r"""function drawSub(scene,p,tNow){
 const words=scene.sub.split(' ');
 let active=Math.min(words.length-1,Math.floor(p*words.length));
 if(WORDS&&WORDS.length&&typeof tNow==='number'){
  let matchedIdx=-1;
  for(let wi=0;wi<WORDS.length;wi++){
   if(tNow>=WORDS[wi].start-0.03&&tNow<=WORDS[wi].end+0.08){
    const wLow=String(WORDS[wi].word||'').toLowerCase().replace(/[^a-z0-9]/g,'');
    if(wLow){
     const localEst=Math.round(((tNow-scene.start)/Math.max(0.2,scene.dur))*Math.max(0,words.length-1));
     let best=-1,bestDist=999;
     for(let j=0;j<words.length;j++){
      const jLow=words[j].toLowerCase().replace(/[^a-z0-9]/g,'');
      if(jLow===wLow&&Math.abs(j-localEst)<bestDist){best=j;bestDist=Math.abs(j-localEst);}
     }
     if(best>=0)matchedIdx=best;
    }
    break;
   }
  }
  if(matchedIdx>=0)active=matchedIdx;
 }
 ctx.font='bold 41px Arial';
 const lines=[];let cur=[];
 words.forEach((w,i)=>{const test=cur.concat([[w,i]]).map(o=>o[0]).join(' ');
   if(ctx.measureText(test).width>600&&cur.length){lines.push(cur);cur=[[w,i]]}else cur.push([w,i])});
 if(cur.length)lines.push(cur);
 const lh=56,boxH=lines.length*lh+34,boxY=H-70-boxH;
 rr(36,boxY,W-72,boxH,26,'rgba(10,10,16,.72)');
 lines.forEach((ln,li)=>{
   const widths=ln.map(o=>ctx.measureText(o[0]).width),tot=widths.reduce((a,b)=>a+b,0)+(ln.length-1)*13;
   let x=(W-tot)/2;const y=boxY+30+li*lh+lh/2-14;
   ln.forEach((o,wi)=>{const w=widths[wi];
     if(o[1]===active)rr(x-7,y-27,w+14,54,12,'#ffd23f');
     ctx.textAlign='left';ctx.textBaseline='middle';
     ctx.font='bold 41px Arial';ctx.fillStyle=o[1]===active?'#161616':'#fff';
     ctx.fillText(o[0],x,y);x+=w+13;});
 });
}"""
    src, n_sub = re.subn(r"function drawSub\(scene,p\)\{.*?\n\}", lambda _m: draw_sub_new, src, count=1, flags=re.S)
    if n_sub != 1:
        raise RuntimeError(f"Gagal mengganti drawSub pada {meta['file']}")

    # 7. Upgrade render(t) untuk _realSi, stageSi 0..4, dan thumb-clean
    render_new = r"""function render(t){
 curT=clamp(t,0,TOTAL-0.001);
 let acc=0,si=0;while(si<SCENES.length-1&&curT>=acc+SCENES[si].dur){acc+=SCENES[si].dur;si++}
 _realSi=si;
 const stageSi=Math.min(4,Math.floor((si/Math.max(1,SCENES.length-1))*4.99));
 const scene=SCENES[si],p=(curT-acc)/scene.dur;
 const _clean=document.body.classList.contains('thumb-clean');
 ctx.clearRect(0,0,W,H);
 const cam=camAt(si,p);
 ctx.save();ctx.translate(cam.tx,cam.ty);ctx.scale(cam.z,cam.z);
 drawStyle(curT,stageSi,p);
 if(!_clean)drawHighlight(curT,si,p,cam);
 ctx.restore();
 if(!_clean){
  drawCueTag(curT,si,p,cam);
  drawLabel(scene,si,p);
  drawSub(scene,p,curT);
  rr(0,0,W*(curT/TOTAL),8,0,'#ffd23f');
 }
 document.getElementById('bar').value=Math.round(curT/TOTAL*1000);
 document.getElementById('tm').textContent=curT.toFixed(1)+'s';
}"""
    src, n_ren = re.subn(r"function render\(t\)\{.*?\n\}", lambda _m: render_new, src, count=1, flags=re.S)
    if n_ren != 1:
        raise RuntimeError(f"Gagal mengganti render() pada {meta['file']}")

    # 8. Upgrade bootstrap record_html.mjs (pause/play/seek/__animReady, tanpa rAF saat record=1)
    boot_new = r"""function seek(t){render(t);return curT} window.seek=seek;
window.play=()=>setPlay(true);
window.pause=()=>setPlay(false);
window.__animReady=false;
function frame(ts){if(lastTs===null)lastTs=ts;const dt=(ts-lastTs)/1000;lastTs=ts;
 if(playing){let nt=curT+dt;if(nt>=TOTAL)nt=0;render(nt)}requestAnimationFrame(frame)}
const btn=document.getElementById('btn');
function setPlay(v){playing=v;btn.textContent=v?'Pause':'Play'}
btn.onclick=()=>setPlay(!playing);
document.getElementById('bar').oninput=e=>{setPlay(false);render(e.target.value/1000*TOTAL)};
const q=new URLSearchParams(location.search);
if(q.has('record')){document.body.classList.add('record');setPlay(false);}
if(q.has('t')){setPlay(false);render(parseFloat(q.get('t'))||0)}else render(0);
window.__animReady=true;
if(!q.has('record'))requestAnimationFrame(frame);
</script></body></html>"""
    src, n_boot = re.subn(r"function seek\(t\)\{.*?</script></body></html>\s*$", lambda _m: boot_new, src, count=1, flags=re.S)
    if n_boot != 1:
        raise RuntimeError(f"Gagal mengganti bootstrap pada {meta['file']}")

    out_html_path = Path(out_html_path)
    out_html_path.parent.mkdir(parents=True, exist_ok=True)
    out_html_path.write_text(src, encoding="utf-8")
    return out_html_path
