# Base image pinned by digest (python:3.12-slim); update the digest deliberately and rebuild.
FROM python:3.12-slim@sha256:5e2bdb1b0d542d5039cffb8181c65930093949194a65c365dfb1b0fe13a4fa5b

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

# Apply Debian security fixes released after the base image was built; the G1 scan blocks fixable HIGH/CRITICAL.
# The image is built once and promoted by digest, so every environment still runs the same bytes.
RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && rm -rf /var/lib/apt/lists/*

# requirements.txt pins every package with hashes, so a rebuild of the same commit gets the same packages.
COPY requirements.txt .
RUN pip install --require-hashes -r requirements.txt && pip check

COPY instructions.md main.py settings.py search_tool.py ./
RUN python -m compileall -q /app

RUN useradd --system --uid 10001 --no-create-home agent
USER 10001

EXPOSE 8088
CMD ["python", "main.py"]
