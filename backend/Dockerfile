# Prep Pilot backend — FastAPI + LangGraph (demo mode works with zero keys)
FROM python:3.12-slim

WORKDIR /app

# Chroma stores its ONNX model under $HOME/.cache/chroma
ENV HOME=/app

RUN apt-get update && apt-get install -y --no-install-recommends \
    build-essential curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
COPY --from=ghcr.io/astral-sh/uv:latest /uv /usr/local/bin/uv

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev

# Bake the local embedding model into the image so uploads never download at
# runtime. The compose cache volume is populated from this directory.
RUN uv run python -c "from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2; ONNXMiniLM_L6_V2()(['warmup'])"

COPY app ./app
COPY run.sh ./

ENV DATA_DIR=/app/data
ENV EMBEDDING_PREWARM=auto
ENV PYTHONUNBUFFERED=1
EXPOSE 8000

# Demo mode by default (no keys required)
CMD ["uv", "run", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
