# --- étape 1 : compilation du frontend ---------------------------------------------
FROM node:22-bookworm-slim AS front
WORKDIR /src/frontend
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

# --- étape 2 : serveur Python + outils de rapport ---------------------------------
FROM python:3.12-slim-bookworm
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 \
    QN_DATA_DIR=/data QN_HOST=0.0.0.0 QN_FRONTEND_DIST=/app/frontend/dist
# pandoc + LaTeX minimal (export PDF de qualité) ; util-linux fournit `unshare`
RUN apt-get update && apt-get install -y --no-install-recommends \
      pandoc texlive-latex-base texlive-latex-recommended texlive-fonts-recommended \
      texlive-lang-french lmodern util-linux \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app/backend
COPY backend/requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY backend/ ./
COPY --from=front /src/frontend/dist /app/frontend/dist
# utilisateur non privilégié ; données dans un volume
RUN useradd --create-home --uid 1000 qn && mkdir -p /data && chown qn:qn /data
USER qn
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s CMD python -c "import urllib.request;urllib.request.urlopen('http://127.0.0.1:8000/api/health')"
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
