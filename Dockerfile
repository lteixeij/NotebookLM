FROM python:3.12-slim

WORKDIR /app

# Dependências do sistema para o notebooklm-py (playwright headless)
RUN apt-get update && apt-get install -y --no-install-recommends \
        curl \
        ca-certificates \
    && rm -rf /var/lib/apt/lists/*

# Instala o pacote Python
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copia o script principal
COPY notebooklm_infografico.py .

# Diretório de saída dos áudios
RUN mkdir -p /app/audios

# Aponta o CLI para o diretório de auth montado via volume
ENV NOTEBOOKLM_HOME=/app/auth
ENV PYTHONUTF8=1
ENV PYTHONIOENCODING=utf-8

CMD ["python", "notebooklm_infografico.py"]
