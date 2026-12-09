# JobPilot en ligne (Render, Railway, Fly.io, un VPS…). Le mot de passe est OBLIGATOIRE en ligne.
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends \
      texlive-latex-recommended texlive-latex-extra texlive-fonts-recommended texlive-lang-french lmodern \
    && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# Données (base, PDF) dans /data : monte un disque persistant à cet endroit.
ENV JOBPILOT_HOST=0.0.0.0 JOBPILOT_PORT=8000 JOBPILOT_DB=/data/jobpilot.sqlite JOBPILOT_SORTIES=/data/sorties PYTHONUNBUFFERED=1
RUN mkdir -p /data
EXPOSE 8000
# app.py refuse de démarrer si JOBPILOT_PASSWORD n'est pas défini avec JOBPILOT_HOST=0.0.0.0
CMD ["python", "app.py"]
