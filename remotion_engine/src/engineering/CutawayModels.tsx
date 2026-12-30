import React from "react";
import { EngineeringArchetype } from "./types";

interface CutawayProps {
  t: number;
  revealStage: number;
  flowSpeed: number;
  accentHex: string;
  highlightHex: string;
}

const FluidPipeCutaway: React.FC<CutawayProps> = ({ t, revealStage, flowSpeed, accentHex, highlightHex }) => {
  const waterLevel = 0.25 + 0.55 * revealStage + Math.sin(t * 2.2) * 0.04;
  const impellerRot = t * flowSpeed * 3.8;
  const flowPhase = (t * flowSpeed * 0.55) % 1;

  const pipePoints: [number, number, number][] = [
    [-1.6, 0.85, 0],
    [-1.6, -0.45, 0],
    [-0.9, -0.75, 0],
    [-0.1, -0.45, 0],
    [0.55, 0.25, 0],
    [1.25, 0.25, 0],
    [1.65, -0.45, 0],
  ];

  const samplePath = (u: number): [number, number, number] => {
    const segCount = pipePoints.length - 1;
    const f = Math.max(0, Math.min(0.999, u)) * segCount;
    const idx = Math.floor(f);
    const local = f - idx;
    const a = pipePoints[idx];
    const b = pipePoints[idx + 1];
    return [
      a[0] + (b[0] - a[0]) * local,
      a[1] + (b[1] - a[1]) * local,
      a[2] + (b[2] - a[2]) * local,
    ];
  };

  return (
    <group position={[0, 0.15, 0]}>
      {/* Dinding belakang cutaway beton / keramik */}
      <mesh position={[0, 0, -0.72]}>
        <boxGeometry args={[4.4, 3.1, 0.28]} />
        <meshStandardMaterial color="#1e293b" roughness={0.65} metalness={0.18} />
      </mesh>
      {/* Pelat lantai dasar */}
      <mesh position={[0, -1.38, -0.15]}>
        <boxGeometry args={[4.6, 0.26, 1.65]} />
        <meshStandardMaterial color="#334155" roughness={0.7} metalness={0.25} />
      </mesh>

      {/* Bak / Tangki transparan di sisi kiri */}
      <mesh position={[-1.05, -0.15, -0.05]}>
        <boxGeometry args={[1.65, 1.95, 1.05]} />
        <meshStandardMaterial color="#cbd5e1" transparent opacity={0.18} roughness={0.1} metalness={0.1} />
      </mesh>
      {/* Permukaan air naik-turun */}
      <mesh position={[-1.05, -1.08 + waterLevel * 0.9, -0.05]}>
        <boxGeometry args={[1.55, Math.max(0.25, waterLevel * 1.45), 0.95]} />
        <meshStandardMaterial color={accentHex} transparent opacity={0.68} roughness={0.15} metalness={0.1} />
      </mesh>

      {/* Segmen pipa transparan */}
      {pipePoints.slice(0, -1).map((p0, i) => {
        const p1 = pipePoints[i + 1];
        const dx = p1[0] - p0[0];
        const dy = p1[1] - p0[1];
        const len = Math.hypot(dx, dy);
        const angle = Math.atan2(dy, dx) - Math.PI / 2;
        return (
          <mesh key={i} position={[(p0[0] + p1[0]) / 2, (p0[1] + p1[1]) / 2, 0.12]} rotation={[0, 0, angle]}>
            <cylinderGeometry args={[0.24, 0.24, len + 0.14, 16]} />
            <meshStandardMaterial color="#e2e8f0" transparent opacity={0.34} roughness={0.15} metalness={0.25} />
          </mesh>
        );
      })}

      {/* Bola partikel aliran air menyala (flow) */}
      {Array.from({ length: 12 }).map((_, i) => {
        const u = (flowPhase + i / 12) % 1;
        const pos = samplePath(u);
        return (
          <mesh key={i} position={[pos[0], pos[1], 0.16]}>
            <sphereGeometry args={[0.11, 12, 12]} />
            <meshStandardMaterial
              color={i % 3 === 0 ? highlightHex : accentHex}
              emissive={i % 3 === 0 ? highlightHex : accentHex}
              emissiveIntensity={0.65}
              roughness={0.2}
            />
          </mesh>
        );
      })}

      {/* Impeller pompa berputar */}
      <group position={[0.9, 0.25, 0.22]} rotation={[0, 0, impellerRot]}>
        <mesh>
          <cylinderGeometry args={[0.14, 0.14, 0.22, 12]} />
          <meshStandardMaterial color="#f8fafc" metalness={0.75} roughness={0.25} />
        </mesh>
        {[0, 1, 2, 3].map((k) => (
          <mesh key={k} rotation={[0, 0, (k * Math.PI) / 2]}>
            <boxGeometry args={[0.52, 0.08, 0.12]} />
            <meshStandardMaterial color={highlightHex} metalness={0.6} roughness={0.25} />
          </mesh>
        ))}
      </group>
    </group>
  );
};

const EnginePistonCutaway: React.FC<CutawayProps> = ({ t, flowSpeed, accentHex, highlightHex }) => {
  const crankAngle = t * flowSpeed * 4.2;
  const pistonY = Math.sin(crankAngle) * 0.52 + 0.48;
  const rodTilt = Math.cos(crankAngle) * 0.22;
  const firePulse = Math.max(0, Math.sin(crankAngle - Math.PI / 2));

  return (
    <group position={[0, 0.1, 0]}>
      {/* Blok silinder cutaway */}
      <mesh position={[0, 0.25, -0.58]}>
        <boxGeometry args={[2.5, 2.75, 0.42]} />
        <meshStandardMaterial color="#334155" metalness={0.78} roughness={0.32} />
      </mesh>
      <mesh position={[-1.12, 0.25, 0]}>
        <boxGeometry args={[0.26, 2.75, 1.3]} />
        <meshStandardMaterial color="#475569" metalness={0.82} roughness={0.28} />
      </mesh>
      <mesh position={[1.12, 0.25, 0]}>
        <boxGeometry args={[0.26, 2.75, 1.3]} />
        <meshStandardMaterial color="#475569" metalness={0.82} roughness={0.28} />
      </mesh>

      {/* Kepala silinder & ruang bakar */}
      <mesh position={[0, 1.56, 0]}>
        <boxGeometry args={[2.55, 0.34, 1.38]} />
        <meshStandardMaterial color="#64748b" metalness={0.85} roughness={0.25} />
      </mesh>
      <mesh position={[0, 1.15, 0.02]}>
        <cylinderGeometry args={[0.82, 0.82, 0.42, 24]} />
        <meshStandardMaterial
          color={accentHex}
          emissive={firePulse > 0.35 ? accentHex : "#7c2d12"}
          emissiveIntensity={firePulse * 1.45}
          transparent
          opacity={0.38 + firePulse * 0.45}
        />
      </mesh>

      {/* Piston bergerak naik-turun */}
      <mesh position={[0, pistonY, 0.04]}>
        <cylinderGeometry args={[0.84, 0.84, 0.62, 24]} />
        <meshStandardMaterial color="#e2e8f0" metalness={0.88} roughness={0.2} />
      </mesh>
      {/* Ring piston */}
      <mesh position={[0, pistonY + 0.16, 0.04]}>
        <torusGeometry args={[0.85, 0.035, 10, 28]} />
        <meshStandardMaterial color={highlightHex} metalness={0.85} roughness={0.22} />
      </mesh>

      {/* Stang piston (connecting rod) */}
      <mesh position={[Math.cos(crankAngle) * 0.18, pistonY - 0.66, 0.08]} rotation={[0, 0, rodTilt]}>
        <boxGeometry args={[0.22, 1.15, 0.16]} />
        <meshStandardMaterial color="#94a3b8" metalness={0.85} roughness={0.25} />
      </mesh>

      {/* Poros engkol (crankshaft) */}
      <group position={[0, -0.78, 0.08]} rotation={[0, 0, crankAngle]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.42, 0.42, 0.34, 20]} />
          <meshStandardMaterial color="#cbd5e1" metalness={0.9} roughness={0.2} />
        </mesh>
        <mesh position={[0, 0.28, 0]}>
          <boxGeometry args={[0.26, 0.56, 0.22]} />
          <meshStandardMaterial color={accentHex} metalness={0.7} roughness={0.25} />
        </mesh>
      </group>

      {/* Turbin turbocharger berputar di kanan */}
      <group position={[1.82, 0.95, 0.2]} rotation={[0, 0, crankAngle * 2.2]}>
        <mesh rotation={[Math.PI / 2, 0, 0]}>
          <cylinderGeometry args={[0.56, 0.56, 0.22, 20]} />
          <meshStandardMaterial color="#1e293b" metalness={0.8} roughness={0.3} />
        </mesh>
        {[0, 1, 2, 3, 4, 5].map((k) => (
          <mesh key={k} rotation={[0, 0, (k * Math.PI) / 3]} position={[0, 0, 0.12]}>
            <boxGeometry args={[0.88, 0.09, 0.08]} />
            <meshStandardMaterial color={accentHex} metalness={0.78} roughness={0.22} />
          </mesh>
        ))}
      </group>
    </group>
  );
};

const BatteryCircuitCutaway: React.FC<CutawayProps> = ({ t, revealStage, flowSpeed, accentHex, highlightHex }) => {
  const chargeHeight = 0.45 + 1.55 * revealStage;
  const electronPhase = (t * flowSpeed * 0.65) % 1;

  return (
    <group position={[0, 0.1, 0]}>
      {/* Casing smartphone / sel baterai cutaway */}
      <mesh position={[0, 0, -0.35]}>
        <boxGeometry args={[2.7, 3.8, 0.35]} />
        <meshStandardMaterial color="#1e293b" metalness={0.72} roughness={0.32} />
      </mesh>
      <mesh position={[0, 0, 0.02]}>
        <boxGeometry args={[2.45, 3.55, 0.52]} />
        <meshStandardMaterial color="#94a3b8" transparent opacity={0.18} roughness={0.12} metalness={0.2} />
      </mesh>

      {/* Pelat Anoda & Katoda */}
      <mesh position={[-0.78, 0, 0.05]}>
        <boxGeometry args={[0.26, 2.55, 0.42]} />
        <meshStandardMaterial color="#f97316" metalness={0.75} roughness={0.28} />
      </mesh>
      <mesh position={[0.78, 0, 0.05]}>
        <boxGeometry args={[0.26, 2.55, 0.42]} />
        <meshStandardMaterial color="#38bdf8" metalness={0.75} roughness={0.28} />
      </mesh>

      {/* Indikator isi energi */}
      <mesh position={[0, -1.0 + chargeHeight / 2, 0.03]}>
        <boxGeometry args={[1.18, chargeHeight, 0.34]} />
        <meshStandardMaterial
          color={accentHex}
          emissive={accentHex}
          emissiveIntensity={0.45}
          transparent
          opacity={0.7}
        />
      </mesh>

      {/* Chip CPU di bagian atas */}
      <mesh position={[0, 1.38, 0.25]}>
        <boxGeometry args={[1.15, 0.56, 0.22]} />
        <meshStandardMaterial color="#0f172a" metalness={0.85} roughness={0.22} />
      </mesh>
      <mesh position={[0, 1.38, 0.38]}>
        <boxGeometry args={[0.62, 0.30, 0.06]} />
        <meshStandardMaterial color={highlightHex} emissive={highlightHex} emissiveIntensity={0.4} metalness={0.8} roughness={0.2} />
      </mesh>

      {/* Ion / elektron bergerak melintasi elektrolit */}
      {Array.from({ length: 10 }).map((_, i) => {
        const u = (electronPhase + i / 10) % 1;
        const x = -0.62 + u * 1.24;
        const y = -0.95 + (i % 5) * 0.46 + Math.sin(t * 4 + i) * 0.06;
        return (
          <mesh key={i} position={[x, y, 0.28]}>
            <sphereGeometry args={[0.095, 12, 12]} />
            <meshStandardMaterial color={highlightHex} emissive={highlightHex} emissiveIntensity={0.85} />
          </mesh>
        );
      })}
    </group>
  );
};

const BioOrganCutaway: React.FC<CutawayProps> = ({ t, flowSpeed, accentHex, highlightHex }) => {
  const pulse = 1 + Math.sin(t * flowSpeed * 3.1) * 0.07;
  const orbitT = t * flowSpeed * 1.4;

  return (
    <group position={[0, 0.12, 0]}>
      {/* Membran luar cutaway */}
      <mesh scale={[pulse, pulse * 1.08, pulse * 0.85]}>
        <sphereGeometry args={[1.38, 28, 28, 0, Math.PI * 1.45]} />
        <meshStandardMaterial color={accentHex} transparent opacity={0.42} roughness={0.35} metalness={0.12} />
      </mesh>
      {/* Inti dalam menyala */}
      <mesh scale={[pulse * 0.96, pulse * 0.96, pulse * 0.96]}>
        <icosahedronGeometry args={[0.68, 2]} />
        <meshStandardMaterial color={highlightHex} emissive={accentHex} emissiveIntensity={0.45} roughness={0.28} metalness={0.25} />
      </mesh>
      {/* Cincin jalur sinyal saraf */}
      {[0.4, -0.5, 1.05].map((tilt, idx) => (
        <mesh key={idx} rotation={[tilt, idx * 0.9 + orbitT * 0.45, 0.3]}>
          <torusGeometry args={[1.62 + idx * 0.18, 0.045, 12, 48]} />
          <meshStandardMaterial color={idx === 1 ? highlightHex : accentHex} emissive={idx === 1 ? highlightHex : accentHex} emissiveIntensity={0.35} />
        </mesh>
      ))}
      {/* Pulsa impuls / sel darah bergerak */}
      {Array.from({ length: 8 }).map((_, i) => {
        const a = orbitT + (i * Math.PI) / 4;
        return (
          <mesh key={i} position={[Math.cos(a) * 1.65, Math.sin(a * 1.2) * 1.15, Math.sin(a) * 0.65]}>
            <sphereGeometry args={[0.13, 12, 12]} />
            <meshStandardMaterial color={i % 2 === 0 ? highlightHex : "#f472b6"} emissive={i % 2 === 0 ? highlightHex : "#f472b6"} emissiveIntensity={0.75} />
          </mesh>
        );
      })}
    </group>
  );
};

const EarthTectonicCutaway: React.FC<CutawayProps> = ({ t, flowSpeed, accentHex, highlightHex }) => {
  const spin = t * 0.32 * flowSpeed;
  const satAngle = t * 1.1 * flowSpeed;
  return (
    <group position={[0, 0.12, 0]}>
      {/* Lapisan inti dalam (magma) */}
      <mesh>
        <sphereGeometry args={[0.62, 24, 24]} />
        <meshStandardMaterial color="#facc15" emissive="#f97316" emissiveIntensity={0.9} roughness={0.3} />
      </mesh>
      {/* Lapisan mantel */}
      <mesh rotation={[0, spin * 0.3, 0]}>
        <sphereGeometry args={[1.08, 24, 24, 0, Math.PI * 1.35]} />
        <meshStandardMaterial color="#ea580c" roughness={0.65} metalness={0.12} />
      </mesh>
      {/* Kerak bumi & samudra */}
      <mesh rotation={[0.1, spin * 0.4, 0]}>
        <sphereGeometry args={[1.48, 30, 30, 0, Math.PI * 1.32]} />
        <meshStandardMaterial color={accentHex} roughness={0.48} metalness={0.15} />
      </mesh>
      {/* Cincin atmosfer tipis */}
      <mesh rotation={[0.4, -spin * 0.25, 0.2]}>
        <torusGeometry args={[1.88, 0.04, 12, 48]} />
        <meshStandardMaterial color="#38bdf8" emissive="#38bdf8" emissiveIntensity={0.45} />
      </mesh>
      {/* Beacon / satelit orbit */}
      <mesh position={[Math.cos(satAngle) * 1.9, Math.sin(satAngle * 0.7) * 0.65, Math.sin(satAngle) * 1.9]}>
        <boxGeometry args={[0.24, 0.24, 0.24]} />
        <meshStandardMaterial color={highlightHex} emissive={highlightHex} emissiveIntensity={0.7} />
      </mesh>
    </group>
  );
};

const DioramaArchitectureCutaway: React.FC<CutawayProps> = ({ t, revealStage }) => {
  const motoX = ((t * 0.95) % 5.4) - 2.7;
  const motoX2 = 2.7 - (((t * 0.72) + 2.1) % 5.4);
  const popScale = Math.min(1, 0.75 + revealStage * 0.25);

  return (
    <group position={[0, -0.25, -0.8]} scale={[0.72, 0.72, 0.72]} rotation={[0.28, -0.58 + Math.sin(t * 0.35) * 0.14, 0]}>
      {/* Tanah rumput hijau terang (daylight diorama base) */}
      <mesh position={[0, -0.25, 0]}>
        <boxGeometry args={[5.6, 0.36, 4.4]} />
        <meshStandardMaterial color="#4ade80" roughness={0.82} metalness={0.0} />
      </mesh>
      <mesh position={[0, -0.48, 0]}>
        <boxGeometry args={[5.75, 0.18, 4.55]} />
        <meshStandardMaterial color="#92400e" roughness={0.9} metalness={0.0} />
      </mesh>

      {/* Jalan aspal depan + garis putus-putus putih */}
      <mesh position={[0, -0.05, 1.55]}>
        <boxGeometry args={[5.6, 0.08, 1.15]} />
        <meshStandardMaterial color="#334155" roughness={0.85} metalness={0.05} />
      </mesh>
      {[-2.1, -1.25, -0.4, 0.45, 1.3, 2.15].map((x, i) => (
        <mesh key={i} position={[x, 0.0, 1.55]}>
          <boxGeometry args={[0.48, 0.02, 0.08]} />
          <meshStandardMaterial color="#f8fafc" roughness={0.6} />
        </mesh>
      ))}
      {/* Trotoar batas jalan */}
      <mesh position={[0, 0.01, 0.94]}>
        <boxGeometry args={[5.6, 0.10, 0.12]} />
        <meshStandardMaterial color="#e2e8f0" roughness={0.7} />
      </mesh>

      {/* Pelat lantai bangunan utama (cutaway rumah & petakan) */}
      <mesh position={[0, 0.01, -0.45]}>
        <boxGeometry args={[4.1, 0.10, 2.4]} />
        <meshStandardMaterial color="#f8fafc" roughness={0.6} />
      </mesh>

      {/* Dinding cutaway putih rumah utama (kiri) */}
      <group position={[-0.95, 0, -0.55]} scale={[1, popScale, 1]}>
        <mesh position={[0, 0.52, -0.95]}>
          <boxGeometry args={[1.95, 1.05, 0.12]} />
          <meshStandardMaterial color="#f8fafc" roughness={0.55} />
        </mesh>
        <mesh position={[-0.92, 0.52, 0]}>
          <boxGeometry args={[0.12, 1.05, 2.0]} />
          <meshStandardMaterial color="#f1f5f9" roughness={0.55} />
        </mesh>
        <mesh position={[0.92, 0.52, 0]}>
          <boxGeometry args={[0.12, 1.05, 2.0]} />
          <meshStandardMaterial color="#e2e8f0" roughness={0.55} />
        </mesh>
        {/* Atap miring terakota di bagian belakang (biarkan depan terbuka cutaway!) */}
        <mesh position={[0, 1.18, -0.48]} rotation={[0.42, 0, 0]}>
          <boxGeometry args={[2.16, 0.12, 1.25]} />
          <meshStandardMaterial color="#dc2626" roughness={0.62} metalness={0.08} />
        </mesh>
        {/* Interior: Sofa hangat + meja kayu + lampu */}
        <mesh position={[-0.28, 0.18, -0.48]}>
          <boxGeometry args={[0.78, 0.24, 0.38]} />
          <meshStandardMaterial color="#ea580c" roughness={0.7} />
        </mesh>
        <mesh position={[-0.28, 0.12, 0.02]}>
          <boxGeometry args={[0.46, 0.14, 0.28]} />
          <meshStandardMaterial color="#b45309" roughness={0.65} />
        </mesh>
        <mesh position={[0.45, 0.22, -0.42]}>
          <boxGeometry args={[0.58, 0.32, 0.72]} />
          <meshStandardMaterial color="#3b82f6" roughness={0.65} />
        </mesh>
        {/* Pintu kayu hangat */}
        <mesh position={[0.35, 0.38, -0.88]}>
          <boxGeometry args={[0.42, 0.72, 0.06]} />
          <meshStandardMaterial color="#92400e" roughness={0.6} />
        </mesh>
      </group>

      {/* Deretan 2 Petakan / Kamar Kos Cutaway (kanan) */}
      {[0.65, 1.55].map((px, idx) => (
        <group key={idx} position={[px, 0, -0.55]} scale={[1, popScale, 1]}>
          <mesh position={[0, 0.44, -0.78]}>
            <boxGeometry args={[0.84, 0.88, 0.1]} />
            <meshStandardMaterial color="#fef3c7" roughness={0.6} />
          </mesh>
          <mesh position={[0.40, 0.44, 0]}>
            <boxGeometry args={[0.1, 0.88, 1.66]} />
            <meshStandardMaterial color="#f8fafc" roughness={0.55} />
          </mesh>
          {/* Atap awning biru / merah (gaya warung/kosan Indonesia) */}
          <mesh position={[0, 0.90, 0.56]} rotation={[0.35, 0, 0]}>
            <boxGeometry args={[0.88, 0.08, 0.65]} />
            <meshStandardMaterial color={idx === 0 ? "#10b981" : "#f59e0b"} roughness={0.55} />
          </mesh>
          {/* Kasur + meja belajar */}
          <mesh position={[-0.08, 0.14, -0.35]}>
            <boxGeometry args={[0.42, 0.20, 0.62]} />
            <meshStandardMaterial color={idx === 0 ? "#2563eb" : "#ef4444"} roughness={0.7} />
          </mesh>
          {/* Pintu & jendela menyala hangat */}
          <mesh position={[0, 0.34, -0.71]}>
            <boxGeometry args={[0.32, 0.62, 0.05]} />
            <meshStandardMaterial color="#78350f" roughness={0.6} />
          </mesh>
          <mesh position={[0.25, 0.46, -0.71]}>
            <boxGeometry args={[0.18, 0.22, 0.05]} />
            <meshStandardMaterial color="#fde047" emissive="#facc15" emissiveIntensity={0.45} />
          </mesh>
        </group>
      ))}

      {/* Area parkir warna-warni (oranye & biru seperti referensi) */}
      {[0.38, 0.95, 1.52].map((bx, i) => (
        <mesh key={i} position={[bx, 0.01, 0.52]}>
          <boxGeometry args={[0.48, 0.03, 0.68]} />
          <meshStandardMaterial color={i === 1 ? "#3b82f6" : "#fb923c"} roughness={0.7} />
        </mesh>
      ))}

      {/* Kolam renang mini biru jernih di depan kiri */}
      <mesh position={[-1.42, 0.03, 0.48]}>
        <boxGeometry args={[1.05, 0.06, 0.62]} />
        <meshStandardMaterial color="#e2e8f0" roughness={0.45} />
      </mesh>
      <mesh position={[-1.42, 0.05, 0.48]}>
        <boxGeometry args={[0.88, 0.05, 0.46]} />
        <meshStandardMaterial color="#0ea5e9" emissive="#38bdf8" emissiveIntensity={0.22} roughness={0.18} />
      </mesh>

      {/* Pohon-pohon rimbun miniatur di sekitar lahan */}
      {[[-2.35, -1.35], [-2.25, 0.15], [2.32, -1.25], [2.36, 0.22], [-0.08, -1.68]].map(([tx, tz], i) => (
        <group key={i} position={[tx, 0, tz]}>
          <mesh position={[0, 0.26, 0]}>
            <cylinderGeometry args={[0.07, 0.10, 0.55, 8]} />
            <meshStandardMaterial color="#78350f" roughness={0.9} />
          </mesh>
          <mesh position={[0, 0.66, 0]}>
            <sphereGeometry args={[0.38, 12, 12]} />
            <meshStandardMaterial color={i % 2 === 0 ? "#16a34a" : "#22c55e"} roughness={0.8} />
          </mesh>
        </group>
      ))}

      {/* Motor-motor melintas di jalan depan */}
      <group position={[motoX, 0.18, 1.32]}>
        <mesh>
          <boxGeometry args={[0.52, 0.24, 0.18]} />
          <meshStandardMaterial color="#ef4444" roughness={0.4} metalness={0.3} />
        </mesh>
        <mesh position={[0, 0.28, 0]}>
          <sphereGeometry args={[0.14, 10, 10]} />
          <meshStandardMaterial color="#facc15" roughness={0.4} />
        </mesh>
      </group>
      <group position={[motoX2, 0.18, 1.80]}>
        <mesh>
          <boxGeometry args={[0.52, 0.24, 0.18]} />
          <meshStandardMaterial color="#2563eb" roughness={0.4} metalness={0.3} />
        </mesh>
        <mesh position={[0, 0.28, 0]}>
          <sphereGeometry args={[0.14, 10, 10]} />
          <meshStandardMaterial color="#f8fafc" roughness={0.4} />
        </mesh>
      </group>
    </group>
  );
};

const Street3DSimCutaway: React.FC<CutawayProps> = ({ t, flowSpeed }) => {
  const scrollZ = (t * 2.4 * flowSpeed) % 4.0;
  const riderX = Math.sin(t * 1.8) * 0.65;
  const scanX = Math.sin(t * 1.4) * 0.55;

  return (
    <group position={[0, -0.45, -1.6]} scale={[0.78, 0.78, 0.78]}>
      {/* Aspal jalan raya multi-lajur Jakarta */}
      <mesh position={[0, -0.05, -2.2]}>
        <boxGeometry args={[4.4, 0.12, 16]} />
        <meshStandardMaterial color="#334155" roughness={0.85} metalness={0.05} />
      </mesh>

      {/* Trotoar kerb hitam-putih khas Indonesia di kiri & kanan */}
      {Array.from({ length: 14 }).map((_, i) => {
        const cz = 3.2 - i * 0.95 + (scrollZ % 1.9);
        const col = i % 2 === 0 ? "#f8fafc" : "#111827";
        return (
          <React.Fragment key={i}>
            <mesh position={[-2.25, 0.08, cz]}>
              <boxGeometry args={[0.24, 0.18, 0.92]} />
              <meshStandardMaterial color={col} roughness={0.7} />
            </mesh>
            <mesh position={[2.25, 0.08, cz]}>
              <boxGeometry args={[0.24, 0.18, 0.92]} />
              <meshStandardMaterial color={col} roughness={0.7} />
            </mesh>
          </React.Fragment>
        );
      })}

      {/* Garis marka putus-putus & panah lajur */}
      {Array.from({ length: 8 }).map((_, i) => {
        const lz = 3.0 - i * 1.9 + (scrollZ % 1.9);
        return (
          <React.Fragment key={i}>
            <mesh position={[-0.75, 0.02, lz]}>
              <boxGeometry args={[0.10, 0.02, 0.78]} />
              <meshStandardMaterial color="#e2e8f0" roughness={0.5} />
            </mesh>
            <mesh position={[0.75, 0.02, lz]}>
              <boxGeometry args={[0.10, 0.02, 0.78]} />
              <meshStandardMaterial color="#e2e8f0" roughness={0.5} />
            </mesh>
          </React.Fragment>
        );
      })}

      {/* Deretan ruko / gedung kota kiri & kanan */}
      {Array.from({ length: 6 }).map((_, i) => {
        const bz = 1.6 - i * 2.2 + (scrollZ % 2.2);
        const hL = 2.4 + (i % 3) * 0.7;
        const hR = 2.2 + ((i + 1) % 3) * 0.85;
        return (
          <React.Fragment key={i}>
            <mesh position={[-3.35, hL / 2, bz]}>
              <boxGeometry args={[1.9, hL, 1.9]} />
              <meshStandardMaterial color={i % 2 === 0 ? "#334155" : "#475569"} roughness={0.75} />
            </mesh>
            <mesh position={[-2.38, 0.85, bz]}>
              <boxGeometry args={[0.12, 0.36, 1.55]} />
              <meshStandardMaterial color={i % 2 === 0 ? "#f59e0b" : "#ef4444"} emissive={i % 2 === 0 ? "#f59e0b" : "#ef4444"} emissiveIntensity={0.25} />
            </mesh>
            <mesh position={[3.35, hR / 2, bz]}>
              <boxGeometry args={[1.9, hR, 1.9]} />
              <meshStandardMaterial color={i % 2 === 0 ? "#475569" : "#1e293b"} roughness={0.75} />
            </mesh>
            <mesh position={[2.38, 0.85, bz]}>
              <boxGeometry args={[0.12, 0.36, 1.55]} />
              <meshStandardMaterial color={i % 2 === 0 ? "#38bdf8" : "#22c55e"} emissive={i % 2 === 0 ? "#38bdf8" : "#22c55e"} emissiveIntensity={0.25} />
            </mesh>
          </React.Fragment>
        );
      })}

      {/* Mobil-mobil berwarna di lajur kiri & kanan */}
      <group position={[-1.42, 0.42, -1.6 + Math.sin(t * 0.9) * 0.5]}>
        <mesh>
          <boxGeometry args={[1.15, 0.62, 2.05]} />
          <meshStandardMaterial color="#facc15" roughness={0.35} metalness={0.45} />
        </mesh>
        <mesh position={[0, 0.48, -0.08]}>
          <boxGeometry args={[0.98, 0.42, 1.15]} />
          <meshStandardMaterial color="#1e293b" roughness={0.2} metalness={0.7} />
        </mesh>
        <mesh position={[-0.36, 0.02, 1.04]}>
          <boxGeometry args={[0.26, 0.14, 0.05]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.2} />
        </mesh>
        <mesh position={[0.36, 0.02, 1.04]}>
          <boxGeometry args={[0.26, 0.14, 0.05]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.2} />
        </mesh>
      </group>

      <group position={[1.42, 0.52, -2.5 + Math.cos(t * 0.8) * 0.45]}>
        <mesh>
          <boxGeometry args={[1.22, 0.78, 2.25]} />
          <meshStandardMaterial color="#2563eb" roughness={0.32} metalness={0.5} />
        </mesh>
        <mesh position={[0, 0.54, -0.06]}>
          <boxGeometry args={[1.05, 0.44, 1.35]} />
          <meshStandardMaterial color="#0f172a" roughness={0.2} metalness={0.7} />
        </mesh>
        <mesh position={[-0.38, 0.06, 1.14]}>
          <boxGeometry args={[0.26, 0.14, 0.05]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.2} />
        </mesh>
        <mesh position={[0.38, 0.06, 1.14]}>
          <boxGeometry args={[0.26, 0.14, 0.05]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.2} />
        </mesh>
      </group>

      {/* Pengendara ojol hijau di depan */}
      <group position={[-0.08, 0.42, -3.9]}>
        <mesh>
          <boxGeometry args={[0.36, 0.42, 0.95]} />
          <meshStandardMaterial color="#16a34a" roughness={0.4} />
        </mesh>
        <mesh position={[0, 0.52, 0]}>
          <boxGeometry args={[0.42, 0.48, 0.36]} />
          <meshStandardMaterial color="#15803d" roughness={0.55} />
        </mesh>
        <mesh position={[0, 0.92, 0]}>
          <sphereGeometry args={[0.18, 12, 12]} />
          <meshStandardMaterial color="#22c55e" roughness={0.35} />
        </mesh>
      </group>

      {/* Motor utama di foreground yang nyelip + Golden Scan Beam (signature kilas60detik) */}
      <group position={[riderX, 0.38, 1.35]} rotation={[0, -riderX * 0.18, -riderX * 0.12]}>
        <mesh>
          <boxGeometry args={[0.44, 0.46, 1.18]} />
          <meshStandardMaterial color="#dc2626" roughness={0.32} metalness={0.55} />
        </mesh>
        <mesh position={[0, 0.12, 0.60]}>
          <boxGeometry args={[0.24, 0.16, 0.06]} />
          <meshStandardMaterial color="#ef4444" emissive="#ef4444" emissiveIntensity={1.5} />
        </mesh>
        <mesh position={[0, 0.56, 0.04]}>
          <boxGeometry args={[0.48, 0.56, 0.34]} />
          <meshStandardMaterial color="#0f172a" roughness={0.6} />
        </mesh>
        <mesh position={[0, 1.02, 0.02]}>
          <sphereGeometry args={[0.21, 14, 14]} />
          <meshStandardMaterial color="#334155" roughness={0.3} metalness={0.4} />
        </mesh>
      </group>

      {/* Garis pemindai emas 3D (efek x-ray / wireframe scan seperti referensi) */}
      <mesh position={[scanX, 0.85, 1.65]}>
        <boxGeometry args={[0.045, 2.35, 0.045]} />
        <meshStandardMaterial color="#facc15" emissive="#facc15" emissiveIntensity={1.6} />
      </mesh>
    </group>
  );
};

export const CutawayModelRouter: React.FC<CutawayProps & { archetype: EngineeringArchetype }> = (props) => {
  switch (props.archetype) {
    case "diorama_architecture_id":
      return <DioramaArchitectureCutaway {...props} />;
    case "street_3d_sim_id":
      return <Street3DSimCutaway {...props} />;
    case "fluid_pipe_system":
      return <FluidPipeCutaway {...props} />;
    case "engine_piston_turbo":
      return <EnginePistonCutaway {...props} />;
    case "battery_circuit_chip":
      return <BatteryCircuitCutaway {...props} />;
    case "bio_organ_cutaway":
      return <BioOrganCutaway {...props} />;
    case "earth_tectonic_cutaway":
    default:
      return <EarthTectonicCutaway {...props} />;
  }
};
