# syntax=docker/dockerfile:1
FROM python:3.11-slim AS base

ENV PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/root/.cache/huggingface \
    MILVUS_HOST=milvus \
    MILVUS_PORT=19530 \
    MILVUS_COLLECTION=legal_rules

# 基础依赖（尽量精简，便于 CPU 环境运行 Torch）
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    git \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# 先复制 requirements 以最大化缓存利用
COPY requirements.txt ./
RUN pip install --upgrade pip && pip install -r requirements.txt

# 再复制项目代码
COPY . .

# 可选：构建时预下载嵌入模型，减少首次启动等待时间
# 通过构建参数控制，默认开启。如不想预下载：--build-arg PRELOAD_MODEL=false
ARG PRELOAD_MODEL=true
RUN if [ "$PRELOAD_MODEL" = "true" ]; then \
      python -c "from sentence_transformers import SentenceTransformer; print('Preloading model...'); SentenceTransformer('paraphrase-multilingual-MiniLM-L12-v2'); print('Model ready')"; \
    fi

# 不设置 CMD，这样可在 docker-compose 中为不同服务覆写命令
