import React from "react";
import { CharacterMood, ThemeSpec } from "../types";

const INK = "#2C2220";

export interface MascotArtProps {
  frame: number;
  fps: number;
  theme: ThemeSpec;
  mood?: CharacterMood;
  isSpeaking?: boolean;
  speechEnergy?: number;
  showGadget?: boolean;
  sizeVariant?: "hero" | "corner";
}

export const MomoMascotArt: React.FC<MascotArtProps> = ({
  frame,
  fps,
  theme,
  mood = "happy",
  isSpeaking = false,
  speechEnergy = 0,
  showGadget = false,
  sizeVariant = "hero",
}) => {
  const t = frame / fps;
  const isCorner = sizeVariant === "corner";

  // Natural rhythmic bounce, ear wiggle, tail wag, and bell sway
  const bounceAmp = mood === "happy" || mood === "eureka" ? 9 : 6;
  const bob = Math.sin(t * 3.1) * bounceAmp;
  const earWiggle = Math.sin(t * 4.2) * 4;
  const bellSwing = Math.sin(t * 3.6) * 8;
  const tailWag = Math.sin(t * 6.0) * 14;
  const armWave = Math.sin(t * 4.4) * 16;

  const headTilt =
    mood === "curious"
      ? -6 + Math.sin(t * 2.2) * 4
      : mood === "thinking"
      ? 6 + Math.sin(t * 1.5) * 2.5
      : mood === "shocked"
      ? Math.sin(t * 9.0) * 2.5
      : mood === "travel"
      ? -3 + Math.sin(t * 2.6) * 3
      : Math.sin(t * 2.4) * 3;

  // Natural non-mechanical double-blink cycle (~every 2.8s)
  const blinkPhase = (t * 0.36) % 1;
  const isBlinking =
    (blinkPhase > 0.90 && blinkPhase < 0.935) ||
    (blinkPhase > 0.955 && blinkPhase < 0.985);
  const eyeScaleY = isBlinking ? 0.12 : 1.0;

  // Audio-synced lip-sync mouth state
  const talkCycle = isSpeaking
    ? 0.5 + 0.5 * Math.sin(t * 26 + speechEnergy * 5.2)
    : 0;
  const mouthState = isSpeaking
    ? talkCycle > 0.62
      ? "open_wide"
      : talkCycle > 0.28
      ? "open_mid"
      : "smile_closed"
    : mood;

  const gadgetActive = showGadget || mood === "eureka";
  const auraColor =
    mood === "eureka"
      ? "#FFD43B"
      : mood === "shocked"
      ? "#FF6B6B"
      : mood === "happy"
      ? "#4ADE80"
      : "#38B6FF";

  const idPrefix = isCorner ? "momo_c" : "momo_h";

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <defs>
        <radialGradient id={`${idPrefix}_aura`} cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor={auraColor} stopOpacity="0.28" />
          <stop offset="100%" stopColor={auraColor} stopOpacity="0" />
        </radialGradient>
        <linearGradient id={`${idPrefix}_blue`} x1="0%" y1="0%" x2="100%" y2="100%">
          <stop offset="0%" stopColor="#60CCFF" />
          <stop offset="65%" stopColor="#2EA8F6" />
          <stop offset="100%" stopColor="#1B8CE0" />
        </linearGradient>
      </defs>

      {/* Soft aura ring (simplified on corner mode so Momo stays crisp) */}
      {!isCorner && (
        <circle cx="260" cy="272" r="204" fill={`url(#${idPrefix}_aura)`} />
      )}

      {/* Ground shadow */}
      <ellipse cx="260" cy="466" rx="112" ry="18" fill={INK} opacity="0.22" />

      <g transform={`translate(0, ${bob.toFixed(2)})`}>
        {/* Wagging curled tail with yellow star puff */}
        <g transform={`rotate(${tailWag.toFixed(1)} 338 395)`}>
          <path
            d="M 332 396 Q 388 386 394 346"
            fill="none"
            stroke="#1B8CE0"
            strokeWidth="12"
            strokeLinecap="round"
          />
          <circle cx="395" cy="342" r="16" fill="#FF5A5F" stroke={INK} strokeWidth="4.5" />
          <circle cx="390" cy="336" r="5" fill="#FFFFFF" opacity="0.7" />
        </g>

        {/* Left stubby paw */}
        <g
          transform={
            mood === "explaining"
              ? `rotate(${(24 + armWave * 0.4).toFixed(1)} 168 334)`
              : `rotate(${(-14 + armWave * 0.5).toFixed(1)} 168 334)`
          }
        >
          <path
            d="M 176 332 Q 112 318 112 280"
            fill="none"
            stroke={INK}
            strokeWidth="46"
            strokeLinecap="round"
          />
          <path
            d="M 176 332 Q 112 318 112 280"
            fill="none"
            stroke="#2EA8F6"
            strokeWidth="34"
            strokeLinecap="round"
          />
          <circle cx="110" cy="276" r="23" fill="#FFFDF7" stroke={INK} strokeWidth="5.5" />
        </g>

        {/* Right stubby paw (moves per mood) */}
        <g
          transform={
            mood === "eureka"
              ? `rotate(${(-16 + armWave * 0.5).toFixed(1)} 352 334)`
              : mood === "thinking"
              ? "rotate(0 352 334)"
              : `rotate(${(10 - armWave * 0.5).toFixed(1)} 352 334)`
          }
        >
          <path
            d={
              mood === "thinking"
                ? "M 344 334 Q 380 296 312 256"
                : mood === "eureka"
                ? "M 344 334 Q 402 278 398 228"
                : "M 344 334 Q 406 324 412 282"
            }
            fill="none"
            stroke={INK}
            strokeWidth="46"
            strokeLinecap="round"
          />
          <path
            d={
              mood === "thinking"
                ? "M 344 334 Q 380 296 312 256"
                : mood === "eureka"
                ? "M 344 334 Q 402 278 398 228"
                : "M 344 334 Q 406 324 412 282"
            }
            fill="none"
            stroke="#2EA8F6"
            strokeWidth="34"
            strokeLinecap="round"
          />
          <circle
            cx={mood === "thinking" ? 308 : mood === "eureka" ? 398 : 412}
            cy={mood === "thinking" ? 254 : mood === "eureka" ? 222 : 278}
            r="23"
            fill="#FFFDF7"
            stroke={INK}
            strokeWidth="5.5"
          />
        </g>

        {/* Chubby pear-round sky-blue body */}
        <path
          d="M 162 436 C 156 346, 192 296, 260 296 C 328 296, 364 346, 358 436 C 354 452, 166 452, 162 436 Z"
          fill={`url(#${idPrefix}_blue)`}
          stroke={INK}
          strokeWidth="6"
          strokeLinejoin="round"
        />

        {/* Big cream white chubby tummy */}
        <ellipse
          cx="260"
          cy="376"
          rx="74"
          ry="64"
          fill="#FFFDF7"
          stroke={INK}
          strokeWidth="5"
        />

        {/* Signature Half-Moon Magic Belly Pocket */}
        <path
          d="M 206 376 L 314 376 C 314 422, 206 422, 206 376 Z"
          fill="#FFFFFF"
          stroke={INK}
          strokeWidth="5"
          strokeLinejoin="round"
        />
        <path
          d="M 215 384 L 305 384"
          fill="none"
          stroke="#60CCFF"
          strokeWidth="4"
          strokeDasharray="6 6"
          strokeLinecap="round"
        />

        {/* Magic Gadget Sparkles popping from Belly Pocket */}
        {gadgetActive && (
          <g>
            {[-36, 0, 36].map((dx, i) => {
              const popY = 342 - ((t * 50 + i * 18) % 52);
              return (
                <polygon
                  key={i}
                  points={`${260 + dx},${popY - 12} ${264 + dx},${popY - 4} ${272 + dx},${popY} ${264 + dx},${popY + 4} ${260 + dx},${popY + 12} ${256 + dx},${popY + 4} ${248 + dx},${popY} ${256 + dx},${popY - 4}`}
                  fill="#FFD43B"
                  stroke={INK}
                  strokeWidth="2.5"
                />
              );
            })}
          </g>
        )}

        {/* Chubby little oval white feet */}
        <ellipse cx="212" cy="450" rx="34" ry="18" fill="#FFFDF7" stroke={INK} strokeWidth="5.5" />
        <ellipse cx="308" cy="450" rx="34" ry="18" fill="#FFFDF7" stroke={INK} strokeWidth="5.5" />

        {/* Signature Red Ribbon Collar & Golden Star-Bell */}
        <path
          d="M 186 302 Q 260 326 334 302"
          fill="none"
          stroke="#EF4444"
          strokeWidth="16"
          strokeLinecap="round"
        />
        <path
          d="M 186 302 Q 260 326 334 302"
          fill="none"
          stroke={INK}
          strokeWidth="4"
          strokeLinecap="round"
          opacity="0.25"
        />
        <g transform={`translate(260, 322) rotate(${bellSwing.toFixed(1)})`}>
          <circle cx="0" cy="0" r="19" fill="#FFD43B" stroke={INK} strokeWidth="4.5" />
          <line x1="-14" y1="-2" x2="14" y2="-2" stroke={INK} strokeWidth="3.5" />
          <circle cx="0" cy="6" r="4.5" fill={INK} />
          <circle cx="-6" cy="-7" r="4" fill="#FFF9DB" />
        </g>

        {/* Big adorable rounded head */}
        <g transform={`rotate(${headTilt.toFixed(2)} 260 206)`}>
          {/* Rounded Cat-Bear Ears */}
          <g transform={`rotate(${(-8 + earWiggle).toFixed(1)} 166 132)`}>
            <circle cx="166" cy="126" r="34" fill={`url(#${idPrefix}_blue)`} stroke={INK} strokeWidth="5.5" />
            <circle cx="168" cy="128" r="18" fill="#FFB3C1" />
          </g>
          <g transform={`rotate(${(8 - earWiggle).toFixed(1)} 354 132)`}>
            <circle cx="354" cy="126" r="34" fill={`url(#${idPrefix}_blue)`} stroke={INK} strokeWidth="5.5" />
            <circle cx="352" cy="128" r="18" fill="#FFB3C1" />
          </g>

          {/* Main Chubby Round Head */}
          <ellipse
            cx="260"
            cy="202"
            rx="126"
            ry="110"
            fill={`url(#${idPrefix}_blue)`}
            stroke={INK}
            strokeWidth="6"
          />
          {/* Top cel shine on blue head */}
          <ellipse cx="212" cy="126" rx="34" ry="12" fill="#FFFFFF" opacity="0.34" transform="rotate(-18 212 126)" />

          {/* Warm cream white face mask */}
          <path
            d="M 152 214 C 152 146, 210 130, 260 156 C 310 130, 368 146, 368 214 C 368 276, 322 302, 260 302 C 198 302, 152 276, 152 214 Z"
            fill="#FFFDF7"
            stroke={INK}
            strokeWidth="5"
          />

          {/* Explorer hat for travel mood */}
          {mood === "travel" && (
            <g transform="translate(260, 102)">
              <path
                d="M -64 10 C -58 -34, 58 -34, 64 10 Z"
                fill="#F59E0B"
                stroke={INK}
                strokeWidth="5"
              />
              <ellipse cx="0" cy="10" rx="74" ry="12" fill="#D97706" stroke={INK} strokeWidth="4.5" />
              <rect x="-26" y="-14" width="22" height="14" rx="5" fill="#60CCFF" stroke={INK} strokeWidth="3.5" />
              <rect x="4" y="-14" width="22" height="14" rx="5" fill="#60CCFF" stroke={INK} strokeWidth="3.5" />
            </g>
          )}

          {/* Rosy glowing anime cheeks */}
          <ellipse cx="182" cy="236" rx="21" ry="12" fill="#FF8FA3" opacity="0.58" />
          <ellipse cx="338" cy="236" rx="21" ry="12" fill="#FF8FA3" opacity="0.58" />

          {/* Big expressive glossy anime eyes */}
          {mood === "happy" && !isSpeaking && !isBlinking ? (
            <>
              <path d="M 200 198 Q 222 174 244 198" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
              <path d="M 276 198 Q 298 174 320 198" fill="none" stroke={INK} strokeWidth="7" strokeLinecap="round" />
            </>
          ) : (
            <>
              {/* Left eye */}
              <g transform={`translate(222, 192) scale(1, ${eyeScaleY.toFixed(2)})`}>
                <ellipse
                  cx="0"
                  cy="0"
                  rx="24"
                  ry={mood === "shocked" ? 30 : 28}
                  fill="#FFFFFF"
                  stroke={INK}
                  strokeWidth="5"
                />
                {mood === "eureka" ? (
                  <polygon
                    points="0,-13 4,-4 13,0 4,4 0,13 -4,4 -13,0 -4,-4"
                    fill={INK}
                  />
                ) : (
                  <circle
                    cx={mood === "thinking" ? -4 : mood === "explaining" ? 4 : 2}
                    cy={mood === "thinking" ? -5 : 2}
                    r={mood === "shocked" ? 9 : 13}
                    fill={INK}
                  />
                )}
                <circle cx="6" cy="-5" r="5" fill="#FFFFFF" />
                <circle cx="-4" cy="6" r="2.6" fill="#FFFFFF" />
              </g>
              {/* Right eye */}
              <g transform={`translate(298, 192) scale(1, ${eyeScaleY.toFixed(2)})`}>
                <ellipse
                  cx="0"
                  cy="0"
                  rx="24"
                  ry={mood === "shocked" ? 30 : 28}
                  fill="#FFFFFF"
                  stroke={INK}
                  strokeWidth="5"
                />
                {mood === "eureka" ? (
                  <polygon
                    points="0,-13 4,-4 13,0 4,4 0,13 -4,4 -13,0 -4,-4"
                    fill={INK}
                  />
                ) : (
                  <circle
                    cx={mood === "thinking" ? -4 : mood === "explaining" ? 4 : 2}
                    cy={mood === "thinking" ? -5 : 2}
                    r={mood === "shocked" ? 9 : 13}
                    fill={INK}
                  />
                )}
                <circle cx="6" cy="-5" r="5" fill="#FFFFFF" />
                <circle cx="-4" cy="6" r="2.6" fill="#FFFFFF" />
              </g>
            </>
          )}

          {/* Expressive Brows */}
          {mood === "curious" && (
            <>
              <path d="M 198 156 Q 220 148 238 156" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
              <path d="M 282 146 Q 302 134 322 148" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
            </>
          )}
          {mood === "shocked" && (
            <>
              <path d="M 196 146 Q 220 130 242 146" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
              <path d="M 278 146 Q 300 130 324 146" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
            </>
          )}

          {/* Cute glossy coral-red button nose */}
          <circle cx="260" cy="218" r="13" fill="#FF5A5F" stroke={INK} strokeWidth="4.5" />
          <circle cx="255" cy="213" r="4" fill="#FFFFFF" opacity="0.85" />

          {/* Whiskers (2 cute curved strokes each side) */}
          <path d="M 164 218 L 194 222 M 162 234 L 192 232" stroke={INK} strokeWidth="3.5" strokeLinecap="round" opacity="0.65" />
          <path d="M 356 218 L 326 222 M 358 234 L 328 232" stroke={INK} strokeWidth="3.5" strokeLinecap="round" opacity="0.65" />

          {/* Vertical philtrum line */}
          <line x1="260" y1="231" x2="260" y2="246" stroke={INK} strokeWidth="4" strokeLinecap="round" />

          {/* Lip-synced / Mood-expressive Mouth */}
          {mouthState === "open_wide" || mouthState === "eureka" || mouthState === "happy" ? (
            <g>
              <path
                d="M 232 248 Q 260 244 288 248 C 288 286, 232 286, 232 248 Z"
                fill="#B91C1C"
                stroke={INK}
                strokeWidth="4.5"
                strokeLinejoin="round"
              />
              <ellipse cx="260" cy="272" rx="16" ry="8" fill="#FF8FA3" />
            </g>
          ) : mouthState === "open_mid" || mouthState === "shocked" ? (
            <ellipse
              cx="260"
              cy="258"
              rx="14"
              ry="16"
              fill="#B91C1C"
              stroke={INK}
              strokeWidth="4.5"
            />
          ) : mouthState === "thinking" ? (
            <path d="M 244 254 Q 254 248 262 254 T 278 252" fill="none" stroke={INK} strokeWidth="4.5" strokeLinecap="round" />
          ) : (
            <path
              d="M 238 244 Q 249 258 260 246 Q 271 258 282 244"
              fill="none"
              stroke={INK}
              strokeWidth="4.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          )}
        </g>
      </g>

      {/* Anime Comic Floating Props (Hero mode or subtle corner cues) */}
      {!isCorner && mood === "curious" && (
        <g transform={`translate(405, ${(108 + Math.sin(t * 3.5) * 9).toFixed(1)})`}>
          <circle cx="0" cy="0" r="36" fill={theme.accentWarm} stroke={INK} strokeWidth="5" />
          <text x="0" y="14" textAnchor="middle" fontSize="44" fontWeight="900" fill={INK}>
            ?
          </text>
        </g>
      )}
      {!isCorner && mood === "eureka" && (
        <g transform={`translate(408, ${(104 + Math.sin(t * 4.0) * 8).toFixed(1)})`}>
          <circle cx="0" cy="0" r="46" fill="#FFD43B" opacity="0.35" />
          <path
            d="M -18 14 C -24 -6, -16 -28, 0 -28 C 16 -28, 24 -6, 18 14 Z"
            fill="#FFD43B"
            stroke={INK}
            strokeWidth="4.5"
          />
          <rect x="-10" y="14" width="20" height="12" rx="4" fill="#CBD5E1" stroke={INK} strokeWidth="4" />
          {[0, 45, 90, 135, 180, -45].map((ang, i) => (
            <line
              key={i}
              x1="0"
              y1="-36"
              x2="0"
              y2="-49"
              stroke="#FFD43B"
              strokeWidth="5"
              strokeLinecap="round"
              transform={`rotate(${ang})`}
            />
          ))}
        </g>
      )}
      {!isCorner && mood === "shocked" && (
        <g transform={`translate(404, ${(112 + Math.sin(t * 7.0) * 5).toFixed(1)})`}>
          {/* Anime comic blue sweat-drop */}
          <path d="M -42 22 C -52 38, -32 38, -42 22 Z" fill="#60CCFF" stroke={INK} strokeWidth="3.5" />
          <polygon
            points="0,-38 14,-6 36,-10 12,18 22,42 -4,20 -26,32 -12,4 -32,-16 -6,-14"
            fill="#FF5A5F"
            stroke={INK}
            strokeWidth="4.5"
          />
          <text x="0" y="12" textAnchor="middle" fontSize="30" fontWeight="900" fill="#FFFFFF">
            !
          </text>
        </g>
      )}
      {!isCorner && mood === "thinking" && (
        <g transform={`translate(396, ${(114 + Math.sin(t * 2.4) * 6).toFixed(1)})`}>
          <circle cx="-38" cy="48" r="8" fill="#FFFDF7" stroke={INK} strokeWidth="3.5" />
          <circle cx="-22" cy="30" r="12" fill="#FFFDF7" stroke={INK} strokeWidth="3.5" />
          <path
            d="M -18 12 C -38 12, -44 -14, -22 -22 C -14 -40, 18 -40, 26 -20 C 48 -18, 48 14, 22 14 Z"
            fill="#FFFDF7"
            stroke={INK}
            strokeWidth="4.5"
          />
          <circle cx="-10" cy="-4" r="4" fill="#2196F3" />
          <circle cx="4" cy="-4" r="4" fill="#2196F3" />
          <circle cx="18" cy="-4" r="4" fill="#2196F3" />
        </g>
      )}
    </svg>
  );
};

export const KidBuddyArt: React.FC<MascotArtProps> = ({
  frame,
  fps,
  mood = "curious",
  isSpeaking = false,
  speechEnergy = 0,
}) => {
  const t = frame / fps;
  const bob = Math.sin(t * 2.8) * 6;
  const blinkPhase = (t * 0.4) % 1;
  const eyeScaleY = blinkPhase > 0.93 ? 0.14 : 1.0;
  const talkOpen = isSpeaking && Math.sin(t * 24 + speechEnergy * 4) > 0;

  return (
    <svg viewBox="0 0 520 520" width="100%" height="100%">
      <ellipse cx="260" cy="466" rx="102" ry="16" fill={INK} opacity="0.22" />
      <g transform={`translate(0, ${bob.toFixed(1)})`}>
        {/* Warm yellow t-shirt torso */}
        <path
          d="M 176 446 C 176 355, 206 328, 260 328 C 314 328, 344 355, 344 446 Z"
          fill="#FFD43B"
          stroke={INK}
          strokeWidth="6"
        />
        <path d="M 225 332 Q 260 356 295 332" fill="none" stroke={INK} strokeWidth="5" />
        {/* Ears */}
        <circle cx="164" cy="236" r="20" fill="#FFE0C2" stroke={INK} strokeWidth="5" />
        <circle cx="356" cy="236" r="20" fill="#FFE0C2" stroke={INK} strokeWidth="5" />
        {/* Round head */}
        <rect x="166" y="142" width="188" height="174" rx="86" fill="#FFE0C2" stroke={INK} strokeWidth="6" />
        {/* Friendly brown messy hair */}
        <path
          d="M 162 212 C 158 140, 212 108, 266 112 C 322 116, 366 152, 358 212 C 338 176, 304 166, 282 184 C 258 158, 224 164, 196 188 Z"
          fill="#5C3D2E"
          stroke={INK}
          strokeWidth="5"
        />
        {/* Cheeks */}
        <ellipse cx="198" cy="264" rx="16" ry="9" fill="#FF8FA3" opacity="0.5" />
        <ellipse cx="322" cy="264" rx="16" ry="9" fill="#FF8FA3" opacity="0.5" />
        {/* Cute round glasses + eyes */}
        <g transform={`translate(218, 232) scale(1, ${eyeScaleY.toFixed(2)})`}>
          <circle cx="0" cy="0" r="24" fill="#FFFFFF" stroke={INK} strokeWidth="5" />
          <circle cx="2" cy="1" r="10" fill={INK} />
          <circle cx="6" cy="-4" r="3.5" fill="#FFFFFF" />
        </g>
        <g transform={`translate(302, 232) scale(1, ${eyeScaleY.toFixed(2)})`}>
          <circle cx="0" cy="0" r="24" fill="#FFFFFF" stroke={INK} strokeWidth="5" />
          <circle cx="2" cy="1" r="10" fill={INK} />
          <circle cx="6" cy="-4" r="3.5" fill="#FFFFFF" />
        </g>
        <line x1="242" y1="232" x2="278" y2="232" stroke={INK} strokeWidth="5" />
        {/* Mouth */}
        {talkOpen || mood === "happy" ? (
          <path d="M 238 274 Q 260 298 282 274 Z" fill="#EF4444" stroke={INK} strokeWidth="4.5" />
        ) : (
          <path d="M 244 278 Q 260 288 276 276" fill="none" stroke={INK} strokeWidth="5" strokeLinecap="round" />
        )}
      </g>
    </svg>
  );
};
