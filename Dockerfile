FROM node:20-bookworm-slim AS node_runtime

FROM python:3.12-slim-bookworm

# Salin runtime Node.js 20 + npm/npx tanpa menimpa binary Python di /usr/local/bin
COPY --from=node_runtime /usr/local/bin/node /usr/local/bin/node
COPY --from=node_runtime /usr/local/lib/node_modules /usr/local/lib/node_modules
RUN ln -s /usr/local/lib/node_modules/npm/bin/npm-cli.js /usr/local/bin/npm \
    && ln -s /usr/local/lib/node_modules/npm/bin/npx-cli.js /usr/local/bin/npx

# Dependensi sistem: FFmpeg, font, dan shared libraries untuk Remotion Chrome Headless Shell
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    ffmpeg \
    fonts-dejavu-core \
    fonts-liberation \
    fonts-noto-color-emoji \
    libasound2 \
    libatk-bridge2.0-0 \
    libatk1.0-0 \
    libcairo2 \
    libcups2 \
    libdbus-1-3 \
    libdrm2 \
    libgbm1 \
    libnspr4 \
    libnss3 \
    libpango-1.0-0 \
    libstdc++6 \
    libx11-6 \
    libx11-xcb1 \
    libxcb1 \
    libxcomposite1 \
    libxdamage1 \
    libxext6 \
    libxfixes3 \
    libxkbcommon0 \
    libxrandr2 \
    libxshmfence1 \
    && rm -rf /var/lib/apt/lists/*

# Buat user UID 1000 (standar Hugging Face Spaces & kompatibel dengan Railway)
RUN useradd -m -u 1000 user

WORKDIR /app

# 1. Dependensi Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 2. Dependensi Node.js / Remotion + pre-download Chrome Headless Shell
COPY remotion_engine/package.json remotion_engine/package-lock.json ./remotion_engine/
RUN cd remotion_engine \
    && npm ci --legacy-peer-deps --no-audit --no-fund \
    && npx remotion browser ensure

# 3. Salin seluruh kode aplikasi (difilter oleh .dockerignore)
COPY . .

# 4. Siapkan folder runtime & izin baca-tulis untuk UID 1000 maupun root
RUN mkdir -p data/output data/drafts data/approved data/temp_remotion \
    && chown -R 1000:1000 /app /home/user \
    && chmod -R a+rwX /app /home/user

USER 1000
ENV HOME=/home/user \
    PYTHONUNBUFFERED=1 \
    PORT=7860 \
    REMOTION_CONCURRENCY=2 \
    REMOTION_GL=swangle

# 5. Pre-build bundle cache Remotion sebagai UID 1000 agar render pertama cepat
RUN cd remotion_engine && node render_explainer.mjs --bundle-only

EXPOSE 7860

# Jalankan worker Bot Telegram 24/7 (+ healthcheck ringan di PORT 7860)
CMD ["python", "-u", "-m", "app.telegram_bot"]
