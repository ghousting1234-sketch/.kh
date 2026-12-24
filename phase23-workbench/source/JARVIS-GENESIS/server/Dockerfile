FROM ollama/ollama:latest

RUN apt-get update && apt-get install -y --no-install-recommends python3 python3-pip ca-certificates \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt ./requirements.txt
RUN pip3 install --break-system-packages --no-cache-dir -r requirements.txt
COPY app ./app
COPY start.sh ./start.sh
RUN chmod +x ./start.sh && mkdir -p /data
VOLUME ["/data", "/root/.ollama"]
EXPOSE 8000
ENV JARVIS_DATA_DIR=/data OLLAMA_URL=http://127.0.0.1:11434 OLLAMA_MODEL=qwen2.5:3b
CMD ["/app/start.sh"]
