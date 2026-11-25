# syntax=docker/dockerfile:1
#
# Backend SmartMunicipality-AI : FastAPI + ONNX Runtime CPU (sans PyTorch).
#
# Construction (depuis la RACINE du dépôt : le contexte doit contenir backend/ et models/onnx/) :
#   docker build -f backend/Dockerfile -t smartmunicipality-backend:t4 .
# Exécution :
#   docker run --rm -p 8000:8000 smartmunicipality-backend:t4
#
# Chemins : backend/app/config.py fixe REPO_ROOT = parents[2] du fichier. Le code étant copié
# dans /app/backend/app/, REPO_ROOT = /app et le modèle par défaut est lu dans
# /app/models/onnx/R1_unet_resnet34_shapefix.onnx (SHA256 vérifié au chargement par T1).
# Seuls le modèle FP32 et ses métadonnées portables sont copiés (liste blanche :
# backend/Dockerfile.dockerignore). Aucun jeu de données, checkpoint, notebook ni MLflow.

ARG PYTHON_IMAGE=python:3.13-slim

# ----------------------------------------------------------------------------- dépendances
FROM ${PYTHON_IMAGE} AS deps
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
COPY backend/requirements.txt /tmp/requirements.txt
# Roues binaires uniquement : aucune compilation, versions épinglées (requirements.txt).
RUN pip install --only-binary=:all: -r /tmp/requirements.txt \
    && python -c "import importlib.util as u, sys; sys.exit(1 if u.find_spec('torch') else 0)"

# ----------------------------------------------------------------------------- exécution
FROM ${PYTHON_IMAGE} AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:${PATH}" \
    MODEL_VARIANT=fp32 \
    MAX_UPLOAD_MB=15

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

COPY --from=deps /opt/venv /opt/venv
# Dossier créé avant la copie : --chmod=0644 ne s'applique alors qu'aux fichiers du modèle.
# /data : seul emplacement inscriptible (base SQLite + images/masques) ; un volume nommé monté
# ici (docker-compose.yml) hérite de ce propriétaire. Sans persistance configurée, il reste vide.
RUN mkdir -p /app/models/onnx /data && chown app:app /data
WORKDIR /app
COPY --chown=root:root backend/app/ /app/backend/app/
COPY --chown=root:root --chmod=0644 models/onnx/R1_unet_resnet34_shapefix.onnx \
     models/onnx/R1_onnx_shapefix_metadata_portable.json \
     /app/models/onnx/

# Code et modèle en lecture seule pour l'utilisateur d'exécution (propriété root, 0644/0755).
USER app:app
EXPOSE 8000

# /health répond toujours 200 ; le conteneur n'est « healthy » que si le modèle est chargé.
HEALTHCHECK --interval=30s --timeout=5s --start-period=60s --retries=3 \
    CMD ["python", "-c", "import json,sys,urllib.request as u; sys.exit(0 if json.load(u.urlopen('http://127.0.0.1:8000/health', timeout=4)).get('model_loaded') else 1)"]

CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--no-server-header"]
