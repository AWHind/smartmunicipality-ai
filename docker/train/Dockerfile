# syntax=docker/dockerfile:1
#
# Environnement d'entraînement SmartMunicipality-AI : Python 3.13 + PyTorch 2.15.0 (Linux x86_64).
#
# Construction (depuis la RACINE du dépôt) :
#   docker build -f docker/train/Dockerfile -t smartmunicipality-train:cpu .
# Variante GPU (hôte NVIDIA + NVIDIA Container Toolkit) : --build-arg TORCH_VARIANT=cu132
#
# Cette image n'entraîne RIEN par défaut : la commande par défaut affiche les versions installées.
# Aucune donnée, aucun checkpoint, aucun modèle ONNX ni .env n'est copié (liste blanche :
# docker/train/Dockerfile.dockerignore). Données montées en lecture seule et sorties écrites dans
# des volumes séparés : voir docker-compose.train.yml.

ARG PYTHON_IMAGE=python:3.13-slim@sha256:168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7

# ----------------------------------------------------------------------------- dépendances
FROM ${PYTHON_IMAGE} AS deps
# cpu (défaut) ou cu132 : index officiel PyTorch et suffixe de version.
ARG TORCH_VARIANT=cpu
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:${PATH}"
COPY docker/train/requirements.linux.lock.txt /tmp/requirements.linux.lock.txt
# Verrou complet, donc --no-deps ; antlr4 n'est publié qu'en sources (Python pur).
# torch vient de l'index PyTorch : PyPI fournirait la variante CUDA sous Linux.
# « pip check » fait échouer la construction s'il manque une dépendance.
RUN pip install --no-deps --only-binary=:all: --no-binary=antlr4-python3-runtime \
        -r /tmp/requirements.linux.lock.txt \
    && pip install --only-binary=:all: \
        --index-url "https://download.pytorch.org/whl/${TORCH_VARIANT}" \
        "torch==2.15.0+${TORCH_VARIANT}" "torchvision==0.29.2+${TORCH_VARIANT}" \
    && pip check

# ----------------------------------------------------------------------------- exécution
FROM ${PYTHON_IMAGE} AS runtime
# git : train.py enregistre le commit courant dans MLflow (.git est monté, jamais copié).
RUN apt-get update \
    && apt-get install -y --no-install-recommends git \
    && rm -rf /var/lib/apt/lists/* \
    && git config --system --add safe.directory /app \
    && groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home --shell /usr/sbin/nologin app

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1 \
    HOME=/tmp \
    MPLCONFIGDIR=/tmp/matplotlib \
    HF_HOME=/cache/hf

COPY --from=deps /opt/venv /opt/venv
WORKDIR /app
COPY src/ src/
COPY configs/ configs/
COPY params.yaml dvc.yaml dvc.lock data.dvc ./
# Seuls emplacements inscriptibles ; un volume nommé monté ici hérite de ce propriétaire.
RUN mkdir -p runs mlflow mlruns models/pipeline reports/pipeline /cache/hf \
    && chown -R app:app runs mlflow mlruns models reports /cache

ARG GIT_COMMIT=unknown
LABEL org.opencontainers.image.revision="${GIT_COMMIT}"

USER app:app

# Contrôle de l'environnement uniquement, jamais d'entraînement.
CMD ["python", "-c", "import torch, torchvision, mlflow, segmentation_models_pytorch as smp; print('torch', torch.__version__, '| torchvision', torchvision.__version__, '| cuda', torch.cuda.is_available(), '| mlflow', mlflow.__version__, '| smp', smp.__version__)"]
