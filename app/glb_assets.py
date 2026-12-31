"""Pure-Python offline glTF 2.0 binary (.glb) starter asset pack & loader.

Memungkinkan animasi 3D Three.js memuat model `.glb` nyata (termasuk model `.glb`
kustom yang ditaruh pengguna di `data/assets_3d/`) secara 100% offline tanpa CDN.
"""

from __future__ import annotations

import base64
import json
import math
import struct
from pathlib import Path

from .config import ROOT

ASSETS_3D_DIR = ROOT / "data" / "assets_3d"


def _rot_vec(v: tuple[float, float, float], rot: tuple[float, float, float]) -> tuple[float, float, float]:
    """Putar vektor 3D menggunakan urutan Euler XYZ (radian)."""
    x, y, z = v
    rx, ry, rz = rot
    if rx:
        cx, sx = math.cos(rx), math.sin(rx)
        y, z = y * cx - z * sx, y * sx + z * cx
    if ry:
        cy, sy = math.cos(ry), math.sin(ry)
        x, z = x * cy + z * sy, -x * sy + z * cy
    if rz:
        cz, sz = math.cos(rz), math.sin(rz)
        x, y = x * cz - y * sz, x * sz + y * cz
    return (x, y, z)


def _sub(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _cross(a: tuple[float, float, float], b: tuple[float, float, float]) -> tuple[float, float, float]:
    return (
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    )


def _norm(v: tuple[float, float, float]) -> tuple[float, float, float]:
    ln = math.sqrt(v[0] * v[0] + v[1] * v[1] + v[2] * v[2])
    if ln < 1e-9:
        return (0.0, 1.0, 0.0)
    return (v[0] / ln, v[1] / ln, v[2] / ln)


def _box_mesh(
    w: float,
    h: float,
    d: float,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[int]]:
    hw, hh, hd = w * 0.5, h * 0.5, d * 0.5
    corners = [
        (-hw, -hh, hd), (hw, -hh, hd), (hw, hh, hd), (-hw, hh, hd),
        (-hw, -hh, -hd), (hw, -hh, -hd), (hw, hh, -hd), (-hw, hh, -hd),
    ]
    faces = [
        (0, 1, 2, 3),  # +Z
        (5, 4, 7, 6),  # -Z
        (1, 5, 6, 2),  # +X
        (4, 0, 3, 7),  # -X
        (3, 2, 6, 7),  # +Y
        (4, 5, 1, 0),  # -Y
    ]
    verts: list[tuple[float, float, float]] = []
    norms: list[tuple[float, float, float]] = []
    idxs: list[int] = []
    cx, cy, cz = center
    for a, b, c, e in faces:
        p0, p1, p2, p3 = (_rot_vec(corners[k], rot) for k in (a, b, c, e))
        n = _norm(_cross(_sub(p1, p0), _sub(p2, p0)))
        base = len(verts)
        for p in (p0, p1, p2, p3):
            verts.append((p[0] + cx, p[1] + cy, p[2] + cz))
            norms.append(n)
        idxs.extend((base, base + 1, base + 2, base, base + 2, base + 3))
    return verts, norms, idxs


def _cyl_mesh(
    r_top: float,
    r_bot: float,
    h: float,
    segs: int = 12,
    center: tuple[float, float, float] = (0.0, 0.0, 0.0),
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
) -> tuple[list[tuple[float, float, float]], list[tuple[float, float, float]], list[int]]:
    segs = max(4, min(28, int(segs)))
    hh = h * 0.5
    verts: list[tuple[float, float, float]] = []
    norms: list[tuple[float, float, float]] = []
    idxs: list[int] = []
    cx, cy, cz = center

    def _add_tri(p0, p1, p2):
        rp0, rp1, rp2 = _rot_vec(p0, rot), _rot_vec(p1, rot), _rot_vec(p2, rot)
        n = _norm(_cross(_sub(rp1, rp0), _sub(rp2, rp0)))
        base = len(verts)
        for p in (rp0, rp1, rp2):
            verts.append((p[0] + cx, p[1] + cy, p[2] + cz))
            norms.append(n)
        idxs.extend((base, base + 1, base + 2))

    for i in range(segs):
        a0 = (i / segs) * math.tau
        a1 = ((i + 1) / segs) * math.tau
        c0, s0 = math.cos(a0), math.sin(a0)
        c1, s1 = math.cos(a1), math.sin(a1)
        b0 = (c0 * r_bot, -hh, s0 * r_bot)
        b1 = (c1 * r_bot, -hh, s1 * r_bot)
        t0 = (c0 * r_top, hh, s0 * r_top)
        t1 = (c1 * r_top, hh, s1 * r_top)
        if r_bot > 1e-4 or r_top > 1e-4:
            if r_bot > 1e-4:
                _add_tri(b0, t0, b1)
            if r_top > 1e-4:
                _add_tri(b1, t0, t1)
        if r_top > 1e-4:
            _add_tri((0.0, hh, 0.0), t1, t0)
        if r_bot > 1e-4:
            _add_tri((0.0, -hh, 0.0), b0, b1)
    return verts, norms, idxs


def _rgba(hex_rgb: int, alpha: float = 1.0) -> list[float]:
    r = ((hex_rgb >> 16) & 0xFF) / 255.0
    g = ((hex_rgb >> 8) & 0xFF) / 255.0
    b = (hex_rgb & 0xFF) / 255.0
    # sRGB -> linear approximation so Three.js SRGB output matches expected vivid tones
    return [round(r ** 2.2, 4), round(g ** 2.2, 4), round(b ** 2.2, 4), round(float(alpha), 4)]


def _part_box(
    w: float,
    h: float,
    d: float,
    cx: float,
    cy: float,
    cz: float,
    hex_rgb: int,
    *,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    metallic: float = 0.05,
    roughness: float = 0.72,
    emissive: tuple[float, float, float] | None = None,
) -> dict:
    return {
        "kind": "box",
        "w": w, "h": h, "d": d,
        "center": (cx, cy, cz),
        "rot": rot,
        "rgba": _rgba(hex_rgb),
        "metallic": metallic,
        "roughness": roughness,
        "emissive": emissive,
    }


def _part_cyl(
    r_top: float,
    r_bot: float,
    h: float,
    cx: float,
    cy: float,
    cz: float,
    hex_rgb: int,
    *,
    segs: int = 12,
    rot: tuple[float, float, float] = (0.0, 0.0, 0.0),
    metallic: float = 0.05,
    roughness: float = 0.72,
    emissive: tuple[float, float, float] | None = None,
) -> dict:
    return {
        "kind": "cyl",
        "r_top": r_top, "r_bot": r_bot, "h": h, "segs": segs,
        "center": (cx, cy, cz),
        "rot": rot,
        "rgba": _rgba(hex_rgb),
        "metallic": metallic,
        "roughness": roughness,
        "emissive": emissive,
    }


def build_glb_bytes(parts: list[dict]) -> bytes:
    """Bangun file biner glTF 2.0 (.glb) valid dari daftar part primitif berwarna."""
    bin_buf = bytearray()
    buffer_views: list[dict] = []
    accessors: list[dict] = []
    materials: list[dict] = []
    primitives: list[dict] = []

    def _pad4():
        while len(bin_buf) % 4 != 0:
            bin_buf.append(0)

    for idx, part in enumerate(parts):
        if part.get("kind") == "cyl":
            verts, norms, idxs = _cyl_mesh(
                float(part["r_top"]), float(part["r_bot"]), float(part["h"]),
                segs=int(part.get("segs", 12)),
                center=tuple(part.get("center", (0.0, 0.0, 0.0))),
                rot=tuple(part.get("rot", (0.0, 0.0, 0.0))),
            )
        else:
            verts, norms, idxs = _box_mesh(
                float(part["w"]), float(part["h"]), float(part["d"]),
                center=tuple(part.get("center", (0.0, 0.0, 0.0))),
                rot=tuple(part.get("rot", (0.0, 0.0, 0.0))),
            )
        if not verts or not idxs:
            continue

        # Positions
        _pad4()
        pos_off = len(bin_buf)
        xs = [v[0] for v in verts]
        ys = [v[1] for v in verts]
        zs = [v[2] for v in verts]
        for vx, vy, vz in verts:
            bin_buf.extend(struct.pack("<fff", vx, vy, vz))
        pos_len = len(bin_buf) - pos_off
        pos_bv = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": pos_off, "byteLength": pos_len, "target": 34962})
        pos_acc = len(accessors)
        accessors.append({
            "bufferView": pos_bv,
            "componentType": 5126,
            "count": len(verts),
            "type": "VEC3",
            "min": [min(xs), min(ys), min(zs)],
            "max": [max(xs), max(ys), max(zs)],
        })

        # Normals
        _pad4()
        nrm_off = len(bin_buf)
        for nx, ny, nz in norms:
            bin_buf.extend(struct.pack("<fff", nx, ny, nz))
        nrm_len = len(bin_buf) - nrm_off
        nrm_bv = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": nrm_off, "byteLength": nrm_len, "target": 34962})
        nrm_acc = len(accessors)
        accessors.append({
            "bufferView": nrm_bv,
            "componentType": 5126,
            "count": len(norms),
            "type": "VEC3",
        })

        # Indices (UNSIGNED_SHORT)
        _pad4()
        idx_off = len(bin_buf)
        for k in idxs:
            bin_buf.extend(struct.pack("<H", k))
        idx_len = len(bin_buf) - idx_off
        _pad4()
        idx_bv = len(buffer_views)
        buffer_views.append({"buffer": 0, "byteOffset": idx_off, "byteLength": idx_len, "target": 34963})
        idx_acc = len(accessors)
        accessors.append({
            "bufferView": idx_bv,
            "componentType": 5123,
            "count": len(idxs),
            "type": "SCALAR",
            "min": [min(idxs)],
            "max": [max(idxs)],
        })

        mat_def: dict = {
            "name": f"mat_{idx}",
            "pbrMetallicRoughness": {
                "baseColorFactor": list(part.get("rgba", [0.8, 0.8, 0.8, 1.0])),
                "metallicFactor": float(part.get("metallic", 0.05)),
                "roughnessFactor": float(part.get("roughness", 0.72)),
            },
            "doubleSided": True,
        }
        if part.get("emissive"):
            em = part["emissive"]
            mat_def["emissiveFactor"] = [float(em[0]), float(em[1]), float(em[2])]
        mat_idx = len(materials)
        materials.append(mat_def)

        primitives.append({
            "attributes": {"POSITION": pos_acc, "NORMAL": nrm_acc},
            "indices": idx_acc,
            "material": mat_idx,
        })

    _pad4()
    gltf_json = {
        "asset": {"version": "2.0", "generator": "social-shorts-automation/glb_assets"},
        "scene": 0,
        "scenes": [{"nodes": [0]}],
        "nodes": [{"mesh": 0, "name": "root"}],
        "meshes": [{"primitives": primitives}],
        "materials": materials,
        "buffers": [{"byteLength": len(bin_buf)}],
        "bufferViews": buffer_views,
        "accessors": accessors,
    }
    json_bytes = bytearray(json.dumps(gltf_json, separators=(",", ":")).encode("utf-8"))
    while len(json_bytes) % 4 != 0:
        json_bytes.append(0x20)

    total_len = 12 + 8 + len(json_bytes) + 8 + len(bin_buf)
    header = struct.pack("<III", 0x46546C67, 2, total_len)
    json_chunk = struct.pack("<II", len(json_bytes), 0x4E4F534A) + bytes(json_bytes)
    bin_chunk = struct.pack("<II", len(bin_buf), 0x004E4942) + bytes(bin_buf)
    return header + json_chunk + bin_chunk


def _starter_definitions() -> dict[str, list[dict]]:
    return {
        "house_void": [
            _part_box(1.9, 0.14, 1.45, 0.0, 0.07, 0.0, 0x94A3B8, roughness=0.85),
            _part_box(1.82, 1.15, 0.12, 0.0, 0.71, -0.64, 0xFFF3D6, roughness=0.88),
            _part_box(0.12, 1.15, 1.32, -0.85, 0.71, 0.0, 0xFDE68A, roughness=0.88),
            _part_box(0.12, 1.15, 1.32, 0.85, 0.71, 0.0, 0xFDE68A, roughness=0.88),
            _part_box(0.08, 0.46, 0.54, -0.90, 0.76, 0.05, 0x38BDF8, roughness=0.25, emissive=(0.06, 0.35, 0.55)),
            _part_box(0.84, 0.14, 1.62, -0.58, 1.42, 0.0, 0xC8553D, rot=(0.0, 0.0, 0.38), roughness=0.78),
            _part_box(0.84, 0.14, 1.62, 0.58, 1.42, 0.0, 0xC8553D, rot=(0.0, 0.0, -0.38), roughness=0.78),
            _part_cyl(0.07, 0.07, 0.90, 0.0, 1.25, 0.05, 0x10B981, segs=10, emissive=(0.04, 0.38, 0.22)),
            _part_cyl(0.0, 0.21, 0.38, 0.0, 1.85, 0.05, 0x10B981, segs=10, emissive=(0.04, 0.42, 0.24)),
        ],
        "modern_car": [
            _part_box(1.18, 0.42, 2.25, 0.0, 0.46, 0.0, 0xE4572E, metallic=0.35, roughness=0.32),
            _part_box(1.02, 0.36, 1.12, 0.0, 0.84, -0.10, 0xE4572E, metallic=0.35, roughness=0.32),
            _part_box(1.05, 0.26, 0.96, 0.0, 0.84, -0.10, 0x7DD3FC, metallic=0.25, roughness=0.18),
            _part_box(0.26, 0.12, 0.08, -0.36, 0.48, 1.14, 0xFEF08A, emissive=(0.8, 0.72, 0.2)),
            _part_box(0.26, 0.12, 0.08, 0.36, 0.48, 1.14, 0xFEF08A, emissive=(0.8, 0.72, 0.2)),
            _part_box(0.28, 0.12, 0.08, -0.36, 0.50, -1.14, 0xEF4444, emissive=(0.7, 0.12, 0.12)),
            _part_box(0.28, 0.12, 0.08, 0.36, 0.50, -1.14, 0xEF4444, emissive=(0.7, 0.12, 0.12)),
            _part_cyl(0.26, 0.26, 0.18, -0.60, 0.26, 0.68, 0x1E293B, segs=12, rot=(0.0, 0.0, math.pi / 2)),
            _part_cyl(0.26, 0.26, 0.18, 0.60, 0.26, 0.68, 0x1E293B, segs=12, rot=(0.0, 0.0, math.pi / 2)),
            _part_cyl(0.26, 0.26, 0.18, -0.60, 0.26, -0.68, 0x1E293B, segs=12, rot=(0.0, 0.0, math.pi / 2)),
            _part_cyl(0.26, 0.26, 0.18, 0.60, 0.26, -0.68, 0x1E293B, segs=12, rot=(0.0, 0.0, math.pi / 2)),
        ],
        "smart_phone": [
            _part_box(0.86, 1.58, 0.12, 0.0, 0.79, 0.0, 0x1E293B, metallic=0.45, roughness=0.28),
            _part_box(0.76, 1.38, 0.05, 0.0, 0.79, 0.06, 0x38BDF8, roughness=0.22, emissive=(0.10, 0.42, 0.65)),
            _part_box(0.28, 0.06, 0.06, 0.0, 1.44, 0.07, 0x0F172A),
            _part_box(0.22, 0.18, 0.06, 0.22, 1.12, 0.08, 0xFACC15, emissive=(0.65, 0.52, 0.05)),
            _part_box(0.56, 0.16, 0.05, 0.0, 0.62, 0.08, 0xFFFFFF),
        ],
        "coffee_cup": [
            _part_cyl(0.46, 0.31, 1.18, 0.0, 0.59, 0.0, 0xD6A574, segs=14, roughness=0.45),
            _part_cyl(0.42, 0.37, 0.42, 0.0, 0.56, 0.0, 0x16A34A, segs=14, roughness=0.72),
            _part_cyl(0.50, 0.49, 0.14, 0.0, 1.22, 0.0, 0xF8FAFC, segs=14, roughness=0.35),
            _part_cyl(0.045, 0.045, 0.68, 0.10, 1.48, 0.0, 0xEF4444, segs=8, rot=(0.0, 0.0, -0.18)),
        ],
        "tree_stylized": [
            _part_cyl(0.14, 0.22, 0.92, 0.0, 0.46, 0.0, 0x7A4A2B, segs=10, roughness=0.92),
            _part_cyl(0.0, 0.86, 0.88, 0.0, 1.24, 0.0, 0x2F9E44, segs=9, roughness=0.88),
            _part_cyl(0.0, 0.68, 0.78, 0.0, 1.72, 0.0, 0x37B24D, segs=9, roughness=0.86),
            _part_cyl(0.0, 0.48, 0.66, 0.0, 2.16, 0.0, 0x51CF66, segs=9, roughness=0.84),
        ],
        "rocket": [
            _part_cyl(0.36, 0.42, 1.38, 0.0, 0.95, 0.0, 0xF8FAFC, segs=14, metallic=0.25, roughness=0.38),
            _part_cyl(0.0, 0.37, 0.76, 0.0, 2.02, 0.0, 0xEF4444, segs=14, roughness=0.35),
            _part_cyl(0.16, 0.16, 0.10, 0.0, 1.18, 0.36, 0x38BDF8, segs=12, rot=(math.pi / 2, 0.0, 0.0), emissive=(0.12, 0.48, 0.72)),
            _part_box(0.10, 0.56, 0.38, -0.44, 0.42, 0.0, 0xEF4444, rot=(0.0, 0.0, 0.28)),
            _part_box(0.10, 0.56, 0.38, 0.44, 0.42, 0.0, 0xEF4444, rot=(0.0, 0.0, -0.28)),
            _part_box(0.38, 0.56, 0.10, 0.0, 0.42, -0.44, 0xEF4444, rot=(-0.28, 0.0, 0.0)),
            _part_cyl(0.28, 0.0, 0.48, 0.0, 0.16, 0.0, 0xF97316, segs=12, emissive=(0.85, 0.36, 0.06)),
        ],
    }


def ensure_starter_glb_pack() -> list[Path]:
    """Pastikan 6 model .glb starter valid tersedia di `data/assets_3d/`."""
    ASSETS_3D_DIR.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    for name, parts in _starter_definitions().items():
        path = ASSETS_3D_DIR / f"{name}.glb"
        if path.exists():
            try:
                if path.read_bytes()[:4] == b"glTF":
                    written.append(path)
                    continue
            except Exception:
                pass
        glb = build_glb_bytes(parts)
        path.write_bytes(glb)
        written.append(path)
    return written


def list_available_glb_names() -> list[str]:
    """Kembalikan daftar nama aset .glb siap pakai (tanpa ekstensi)."""
    ensure_starter_glb_pack()
    names: list[str] = []
    for p in sorted(ASSETS_3D_DIR.glob("*.glb")):
        try:
            if p.stat().st_size >= 12 and p.read_bytes()[:4] == b"glTF":
                names.append(p.stem.lower())
        except Exception:
            continue
    return names


def load_glb_assets_b64(max_files: int = 8, max_bytes: int = 600_000) -> dict[str, str]:
    """Baca file .glb valid (starter + kustom user) menjadi dict `{nama: base64}`."""
    ensure_starter_glb_pack()
    out: dict[str, str] = {}
    for p in sorted(ASSETS_3D_DIR.glob("*.glb")):
        if len(out) >= max_files:
            break
        try:
            raw = p.read_bytes()
            if len(raw) < 12 or len(raw) > max_bytes or raw[:4] != b"glTF":
                continue
            out[p.stem.lower()] = base64.b64encode(raw).decode("ascii")
        except Exception:
            continue
    return out
