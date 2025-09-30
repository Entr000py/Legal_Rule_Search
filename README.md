# ⚖️ Legal-Rule-Search

高性能、可部署的法律条文检索系统。基于 FastAPI + Milvus 的语义检索，内置关键词回退与多项性能优化，支持 Docker 一键启动。

---

## 主要功能

- 混合检索：Sentence-Transformers 语义检索 + JSON 关键词回退
- 向量库：Milvus 2.4（依赖 etcd/MinIO），HNSW 索引
- API：FastAPI（默认 ORJSON 序列化）
- 数据导入：脚本自动扁平化、向量化、批量入库（先插入后建索引）
- 容器化：Dockerfile + docker-compose.yml 一键部署

---

## 目录结构

- `src/legal_search/main.py`：FastAPI 入口，`/health`、`/search`、`/keyword_search`
- `src/legal_search/keyword_search.py`：基于 JSON 的本地关键词检索
- `scripts/import_data.py`：导入 `data/legal_data.json` 到 Milvus（批量向量化与入库）
- `data/legal_data.json`：示例法律数据（树形）
- `docker-compose.yml`：启动 etcd、MinIO、Milvus、导入与 API 服务
- `Dockerfile`：API/导入镜像构建（可预下载模型）
- `requirements.txt`：依赖（含 sentence-transformers、pymilvus、orjson、cachetools 等）

---

## 快速开始（Docker）

1) 启动服务与依赖（首次可能较慢）：

```bash
docker compose up --build -d
```

2) 导入数据（一次性，或数据变更时执行）：

```bash
docker compose run --rm import
```

3) 调用 API：

- 健康检查：`curl http://localhost:8000/health`
- 语义检索：

```bash
curl -sS -X POST "http://localhost:8000/search" \
  -H "Content-Type: application/json" \
  -d '{"query":"劳务合同纠纷","top_k":3}'
```

- 关键词检索：`curl "http://localhost:8000/keyword_search?q=合同&top_k=5"`

---

## 数据格式（data/legal_data.json）

导入脚本读取 `root_nodes` 树形结构并自动扁平化。最少包含：

```json
{
  "total_nodes": 3,
  "root_nodes": [
    {
      "name": "第一部分 刑事案由",
      "path": "刑事案由",
      "children": [
        { "name": "渎职", "path": "刑事案由/渎职", "children": [] }
      ]
    }
  ]
}
```

扁平化时会取每个节点的 `path` 与 `text`（若无则回退 `name`）进入向量库。

---

## 配置

核心环境变量（Docker Compose 已预置）：

| 变量 | 说明 | 默认 |
|---|---|---|
| `MILVUS_HOST` | Milvus 主机 | `milvus` |
| `MILVUS_PORT` | Milvus 端口 | `19530` |
| `MILVUS_COLLECTION` | 集合名 | `legal_rules` |

性能相关（可选）：

| 变量 | 说明 | 示例 |
|---|---|---|
| `MAX_SEQ_LENGTH` | 模型最大序列长度 | `128` |
| `ENCODER_THREADS`/`TORCH_NUM_THREADS` | CPU 编码线程 | `4` |
| `OMP_NUM_THREADS`/`MKL_NUM_THREADS` | BLAS 线程 | `4` |
| `EMBED_CACHE_SIZE`/`EMBED_CACHE_TTL` | 嵌入缓存（条/秒） | `10000`/`300` |
| `RESULT_CACHE_SIZE`/`RESULT_CACHE_TTL` | 结果缓存（条/秒） | `10000`/`300` |

---

## 手动部署（不使用 Docker）

1) 安装依赖：

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2) 配置环境变量（至少设置 Milvus）：

```bash
export MILVUS_HOST='<你的Milvus服务器IP>'
export MILVUS_PORT='19530'
# 可选：性能参数
export MAX_SEQ_LENGTH=128
export ENCODER_THREADS=4
```

3) 导入数据：

```bash
python scripts/import_data.py
```

4) 启动 API：

```bash
uvicorn src.legal_search.main:app --host 0.0.0.0 --port 8000
```

---

## ⚡ 已启用的性能优化

- 导入顺序：先批量插入 → `flush()` → `create_index()` → `load()`
- 编码路径：`encode(normalize_embeddings=True, convert_to_numpy=True)`；默认 `MAX_SEQ_LENGTH=128`
- 设备选择：优先 GPU（可用时），CPU 场景使用线程池隔离编码
- 缓存：TTL LRU（嵌入与结果）
- Milvus 参数：动态 `ef = clamp(top_k*10, 64, 512)`；只取 `path`、`text`
- API：ORJSON 序列化；Compose 中 Uvicorn `--workers=2`

---

## 许可

本项目使用 MIT 许可，详见 `LICENSE`。

