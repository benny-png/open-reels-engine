FROM node:22-bookworm-slim

RUN apt-get update && apt-get install -y --no-install-recommends \
    python3 python3-pip python3-venv ffmpeg chromium unzip fonts-liberation ca-certificates curl \
    && rm -rf /var/lib/apt/lists/*

RUN python3 -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir edge-tts requests yt-dlp
RUN npm install -g hyperframes@0.8.127
RUN hyperframes browser ensure

ENV PATH="/opt/venv/bin:${PATH}"
ENV PUPPETEER_EXECUTABLE_PATH="/usr/bin/chromium"
ENV CHROME_PATH="/usr/bin/chromium"
WORKDIR /work
