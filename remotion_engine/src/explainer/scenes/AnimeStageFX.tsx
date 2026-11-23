import React from "react";
import { AbsoluteFill, Img, interpolate, staticFile } from "remotion";
import { springPop } from "../motion";

const INK = "#2C2220";

export type PanMode =
  | "pan_right"
  | "pan_left"
  | "zoom_in"
  | "zoom_out"
  | "drift_up"
  | "gentle_breathe";

export const PaintedAnimeWorld: React.FC<{
  file: string;
  frame: number;
  fps: number;
  panMode?: PanMode;
  clouds?: boolean;
  sunbeams?: boolean;
  nightGlow?: boolean;
  warmTint?: string;
}> = ({
  file,
  frame,
  fps,
  panMode = "gentle_breathe",
  clouds = false,
  sunbeams = true,
  nightGlow = false,
  warmTint,
}) => {
  const t = frame / fps;
  let tx = 0;
  let ty = 0;
  let sc = 1.09;

  if (panMode === "pan_right") {
    tx = interpolate(t, [0, 7], [-26, 26], { extrapolateRight: "clamp" });
    ty = Math.sin(t * 0.9) * 6;
  } else if (panMode === "pan_left") {
    tx = interpolate(t, [0, 7], [26, -26], { extrapolateRight: "clamp" });
    ty = Math.cos(t * 0.9) * 6;
  } else if (panMode === "zoom_in") {
    sc = interpolate(t, [0, 7], [1.06, 1.15], { extrapolateRight: "clamp" });
  } else if (panMode === "zoom_out") {
    sc = interpolate(t, [0, 7], [1.16, 1.06], { extrapolateRight: "clamp" });
  } else if (panMode === "drift_up") {
    ty = interpolate(t, [0, 7], [24, -24], { extrapolateRight: "clamp" });
    tx = Math.sin(t * 0.7) * 8;
  } else {
    sc = 1.09 + 0.018 * Math.sin(t * 1.1);
    tx = Math.sin(t * 0.65) * 10;
    ty = Math.cos(t * 0.5) * 7;
  }

  return (
    <AbsoluteFill style={{ overflow: "hidden", zIndex: 0, backgroundColor: nightGlow ? "#141D3D" : "#7EC8F2" }}>
      <div
        style={{
          position: "absolute",
          inset: 0,
          transform: `translate3d(${tx.toFixed(1)}px, ${ty.toFixed(1)}px, 0) scale(${sc.toFixed(4)})`,
          transformOrigin: "50% 45%",
        }}
      >
        <Img
          src={staticFile(`anime_bg/${file}`)}
          style={{ width: "100%", height: "100%", objectFit: "cover" }}
        />
      </div>

      {/* Awan cel-anime melayang halus pada adegan luar ruangan */}
      {clouds && (
        <svg viewBox="0 0 1080 1920" width="100%" height="100%" style={{ position: "absolute", inset: 0, pointerEvents: "none" }}>
          {[0, 1].map((idx) => {
            const cx = ((t * (idx === 0 ? 22 : 14) + idx * 620) % 1360) - 140;
            const cy = idx === 0 ? 310 : 445;
            const scCloud = idx === 0 ? 1.05 : 0.78;
            return (
              <g key={idx} transform={`translate(${cx.toFixed(1)}, ${cy}) scale(${scCloud})`} opacity={0.42}>
                <path
                  d="M -95 20 C -118 20, -124 -12, -96 -18 C -92 -48, -50 -60, -22 -44 C -4 -72, 48 -68, 62 -36 C 98 -38, 120 -4, 96 20 Z"
                  fill="#FFFFFF"
                />
              </g>
            );
          })}
        </svg>
      )}

      {/* Berkas cahaya matahari / sinar bulan anime volumetrik */}
      {sunbeams && !nightGlow && (
        <div
          style={{
            position: "absolute",
            top: -120,
            left: -180,
            width: 1440,
            height: 1100,
            background:
              "conic-gradient(from 135deg at 78% 12%, rgba(255,251,214,0.0) 0deg, rgba(255,251,214,0.22) 14deg, rgba(255,251,214,0.0) 28deg, rgba(255,251,214,0.16) 44deg, rgba(255,251,214,0.0) 62deg)",
            opacity: 0.55 + 0.15 * Math.sin(t * 2.1),
            pointerEvents: "none",
          }}
        />
      )}

      {nightGlow && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            background:
              "radial-gradient(circle at 65% 24%, rgba(254, 240, 138, 0.22) 0%, rgba(15, 23, 55, 0.25) 60%, rgba(8, 13, 35, 0.42) 100%)",
            pointerEvents: "none",
          }}
        />
      )}

      {warmTint && (
        <div
          style={{
            position: "absolute",
            inset: 0,
            backgroundColor: warmTint,
            pointerEvents: "none",
          }}
        />
      )}

      {/* Vignette kontras hangat lembut untuk fokus tengah */}
      <div
        style={{
          position: "absolute",
          inset: 0,
          background:
            "linear-gradient(180deg, rgba(16,24,48,0.24) 0%, rgba(0,0,0,0) 22%, rgba(0,0,0,0) 68%, rgba(16,24,48,0.34) 100%)",
          pointerEvents: "none",
        }}
      />
    </AbsoluteFill>
  );
};

export type ManpuType = "sweat" | "shock" | "bulb" | "sparkle" | "hearts" | "dust" | "zzz";

export const AnimeManpu: React.FC<{
  type: ManpuType;
  x: number;
  y: number;
  frame: number;
  fps: number;
  scale?: number;
}> = ({ type, x, y, frame, fps, scale = 1 }) => {
  const t = frame / fps;

  if (type === "sweat") {
    return (
      <g transform={`translate(${x}, ${y}) scale(${scale})`}>
        {[0, 1, 2].map((i) => {
          const cyc = (t * 2.4 + i * 0.33) % 1;
          const dx = Math.cos(-0.6 + i * 0.55) * cyc * 68;
          const dy = -Math.sin(cyc * Math.PI) * 32 + cyc * 42;
          const alpha = cyc < 0.8 ? 0.95 : 1 - (cyc - 0.8) * 5;
          return (
            <path
              key={i}
              d={`M ${dx.toFixed(1)} ${dy.toFixed(1)} C ${dx - 11} ${dy + 22}, ${dx + 11} ${dy + 22}, ${dx} ${dy} Z`}
              fill="#38BDF8"
              stroke={INK}
              strokeWidth="3.5"
              opacity={Math.max(0, alpha)}
            />
          );
        })}
      </g>
    );
  }

  if (type === "shock") {
    const pulse = 0.88 + 0.22 * Math.sin(t * 22);
    return (
      <g transform={`translate(${x}, ${y}) scale(${(scale * pulse).toFixed(2)})`}>
        {[-32, 0, 32].map((ang, i) => (
          <path
            key={i}
            d="M 0 0 L -8 -34 L 8 -46 L -4 -82"
            fill="none"
            stroke={i === 1 ? "#EF4444" : "#FACC15"}
            strokeWidth="8"
            strokeLinecap="round"
            strokeLinejoin="round"
            transform={`rotate(${ang})`}
          />
        ))}
      </g>
    );
  }

  if (type === "bulb") {
    const glow = 0.85 + 0.15 * Math.sin(t * 8);
    return (
      <g transform={`translate(${x}, ${(y + Math.sin(t * 4) * 6).toFixed(1)}) scale(${scale})`}>
        <circle cx="0" cy="0" r={48 * glow} fill="#FEF08A" opacity="0.48" />
        {[0, 45, 90, 135, 180, -45, -90, -135].map((a, i) => (
          <line
            key={i}
            x1="0"
            y1="-38"
            x2="0"
            y2="-56"
            stroke="#FACC15"
            strokeWidth="5.5"
            strokeLinecap="round"
            transform={`rotate(${a})`}
          />
        ))}
        <circle cx="0" cy="-6" r="24" fill="#FDE047" stroke={INK} strokeWidth="4.5" />
        <rect x="-10" y="14" width="20" height="14" rx="4" fill="#CBD5E1" stroke={INK} strokeWidth="3.5" />
      </g>
    );
  }

  if (type === "hearts") {
    return (
      <g transform={`translate(${x}, ${y}) scale(${scale})`}>
        {[0, 1, 2].map((i) => {
          const cyc = (t * 0.95 + i * 0.34) % 1;
          const hy = -cyc * 95;
          const hx = Math.sin(cyc * 6 + i) * 20 + (i - 1) * 28;
          const alpha = cyc < 0.75 ? 0.95 : (1 - cyc) * 4;
          return (
            <path
              key={i}
              d="M 0 8 C -14 -8, -22 -22, -10 -28 C -2 -32, 0 -20, 0 -16 C 0 -20, 2 -32, 10 -28 C 22 -22, 14 -8, 0 8 Z"
              fill="#FB7185"
              stroke={INK}
              strokeWidth="3"
              transform={`translate(${hx.toFixed(1)}, ${hy.toFixed(1)}) scale(${0.7 + (i % 2) * 0.2})`}
              opacity={Math.max(0, alpha)}
            />
          );
        })}
      </g>
    );
  }

  if (type === "dust") {
    return (
      <g transform={`translate(${x}, ${y}) scale(${scale})`}>
        {[0, 1, 2].map((i) => {
          const cyc = (t * 2.2 + i * 0.3) % 1;
          const px = -cyc * 110;
          const py = -cyc * 28 - Math.sin(cyc * 5 + i) * 10;
          const r = 14 + cyc * 16;
          return (
            <circle
              key={i}
              cx={px}
              cy={py}
              r={r}
              fill="#FFFDF7"
              stroke={INK}
              strokeWidth="3"
              opacity={Math.max(0, (1 - cyc) * 0.72)}
            />
          );
        })}
      </g>
    );
  }

  // sparkle default
  return (
    <g transform={`translate(${x}, ${y}) scale(${scale})`}>
      {[
        [-28, -16, 1.0, 0],
        [26, -24, 0.78, 1.2],
        [10, 22, 0.65, 2.3],
      ].map(([sx, sy, scItem, ph], i) => {
        const tw = 0.6 + 0.45 * Math.abs(Math.sin(t * 5 + Number(ph)));
        return (
          <polygon
            key={i}
            points="0,-20 5,-5 20,0 5,5 0,20 -5,5 -20,0 -5,-5"
            fill="#FFE135"
            stroke={INK}
            strokeWidth="2.5"
            transform={`translate(${sx}, ${sy}) scale(${(Number(scItem) * tw).toFixed(2)})`}
          />
        );
      })}
    </g>
  );
};

export const ComicPopBadge: React.FC<{
  text: string;
  x: number;
  y: number;
  rotate?: number;
  bg?: string;
  textColor?: string;
  frame: number;
  fps: number;
  delay?: number;
  fontSize?: number;
}> = ({
  text,
  x,
  y,
  rotate = -7,
  bg = "#FFE135",
  textColor = "#2C2220",
  frame,
  fps,
  delay = 4,
  fontSize = 36,
}) => {
  const s = springPop(frame, fps, delay);
  const wobble = Math.sin((frame / fps) * 6 + delay) * 2.5;
  return (
    <g
      transform={`translate(${x}, ${y}) rotate(${(rotate + wobble).toFixed(1)}) scale(${Math.max(0.01, s).toFixed(3)})`}
      opacity={s}
    >
      <rect
        x={-(text.length * fontSize * 0.34 + 34)}
        y={-fontSize * 0.75}
        width={text.length * fontSize * 0.68 + 68}
        height={fontSize * 1.48}
        rx="20"
        fill={bg}
        stroke={INK}
        strokeWidth="6"
      />
      <text
        x="0"
        y={fontSize * 0.25}
        textAnchor="middle"
        fontSize={fontSize}
        fontWeight="900"
        fill={textColor}
      >
        {text}
      </text>
    </g>
  );
};

export const DiagonalMangaSplit: React.FC<{
  frame: number;
  fps: number;
  leftTint?: string;
  rightTint?: string;
}> = ({ frame, fps, leftTint = "rgba(254, 226, 226, 0.38)", rightTint = "rgba(219, 234, 254, 0.34)" }) => {
  const wipe = springPop(frame, fps, 1);
  const slashShift = interpolate(wipe, [0, 1], [-120, 0]);
  return (
    <svg
      viewBox="0 0 1080 1920"
      width="100%"
      height="100%"
      style={{ position: "absolute", inset: 0, pointerEvents: "none", zIndex: 1 }}
    >
      <polygon points="0,0 595,0 485,1920 0,1920" fill={leftTint} />
      <polygon points="595,0 1080,0 1080,1920 485,1920" fill={rightTint} />
      <g transform={`translate(0, ${slashShift.toFixed(1)})`}>
        <line x1="595" y1="-40" x2="485" y2="1960" stroke="#FFFFFF" strokeWidth="22" />
        <line x1="595" y1="-40" x2="485" y2="1960" stroke={INK} strokeWidth="9" />
      </g>
    </svg>
  );
};

export const TimeTunnelVortex: React.FC<{
  frame: number;
  fps: number;
  cx?: number;
  cy?: number;
}> = ({ frame, fps, cx = 540, cy = 830 }) => {
  const t = frame / fps;
  const open = springPop(frame, fps, 1);
  const colors = ["#38BDF8", "#A855F7", "#FACC15", "#EC4899", "#0EA5E9"];

  return (
    <g transform={`translate(${cx}, ${cy}) scale(${open.toFixed(3)})`}>
      {colors.map((c, idx) => {
        const phase = (t * 0.8 + idx * 0.2) % 1;
        const rx = 110 + (1 - phase) * 320;
        const ry = 85 + (1 - phase) * 230;
        const rot = t * (idx % 2 === 0 ? 35 : -28) + idx * 18;
        return (
          <ellipse
            key={idx}
            cx="0"
            cy="0"
            rx={rx}
            ry={ry}
            fill="none"
            stroke={c}
            strokeWidth={6 + (1 - phase) * 8}
            strokeDasharray="34 18"
            opacity={0.35 + phase * 0.55}
            transform={`rotate(${rot.toFixed(1)})`}
          />
        );
      })}
      {/* Lantai melayang portal waktu seperti di Doraemon */}
      <ellipse cx="0" cy="0" rx="220" ry="150" fill="rgba(14, 165, 233, 0.24)" stroke="#FFFFFF" strokeWidth="5" />
    </g>
  );
};
