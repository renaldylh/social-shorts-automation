# Remotion & Three.js Video Best Practices (Agent Guidelines)
Diadaptasi dari standar resmi `remotion-dev/skills` untuk pembuatan video otomatis.

## 1. Aturan Dasar Remotion
1. **Frame-driven, bukan Time-driven:**
   - Gunakan `useCurrentFrame()` dan `useVideoConfig()`.
   - Jangan gunakan `setTimeout`, `setInterval`, atau `Date.now()` untuk mengendalikan animasi.
   - Gunakan `interpolate(frame, [0, 30], [0, 1], { extrapolateRight: "clamp" })` atau `spring()`.

2. **Siklus Hidup Aset Asinkron (delayRender):**
   - Setiap aset eksternal (font, 3D model, gambar Canvas) wajib dibungkus dengan:
     ```tsx
     const [handle] = useState(() => delayRender("loading-asset"));
     useEffect(() => {
       loadAsset().then(() => continueRender(handle));
     }, [handle]);
     ```

3. **Rendering 3D Vertikal (Three.js):**
   - Resolusi baku: `width: 1080, height: 1920` (9:16).
   - Selalu gunakan `camera={{ fov: 40, near: 0.2, far: 1500 }}` untuk sudut pandang sinematik portrait.
   - Matikan antialias default Three.js jika menggunakan multisampling EffectComposer (`gl={{ antialias: false }}`).

4. **Komposisi Subtitle & Tipografi Kinetik:**
   - Hindari teks menutupi sepertiga atas (zona UI platform Shorts) atau sepertiga bawah (zona tombol like/comment TikTok).
   - Tempatkan subtitle di kisaran `y = 65% - 75%` layar.
