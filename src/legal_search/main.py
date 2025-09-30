import os
import time
from typing import List

import numpy as np
from fastapi import FastAPI, Query
from fastapi.responses import ORJSONResponse
from pydantic import BaseModel
from pymilvus import connections, Collection, utility
from sentence_transformers import SentenceTransformer
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from cachetools import TTLCache

try:
    import torch
except Exception:  # pragma: no cover
    torch = None

from .keyword_search import LegalSearchJSON


app = FastAPI(title="法律知识检索API", version="1.0", default_response_class=ORJSONResponse)

# Milvus & collection
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")
COLLECTION_NAME = os.getenv("MILVUS_COLLECTION", "legal_rules")

# CPU 线程设置（可通过环境变量覆盖）
_default_threads = max(1, (os.cpu_count() or 2) // 2)
n_threads_str = os.getenv("TORCH_NUM_THREADS") or os.getenv("ENCODER_THREADS")
try:
    n_threads = int(n_threads_str) if n_threads_str else _default_threads
except Exception:
    n_threads = _default_threads
os.environ.setdefault("OMP_NUM_THREADS", str(n_threads))
os.environ.setdefault("MKL_NUM_THREADS", str(n_threads))
if torch is not None:
    try:
        torch.set_num_threads(n_threads)
    except Exception:
        pass

# 设备选择
device = "cuda" if (torch is not None and hasattr(torch, "cuda") and torch.cuda.is_available()) else "cpu"


def connect_milvus_with_retry(max_attempts: int = 60, wait_seconds: float = 2.0) -> Collection:
    last_err: Exception | None = None
    for _ in range(max_attempts):
        try:
            connections.connect("default", host=MILVUS_HOST, port=MILVUS_PORT)
            col = Collection(COLLECTION_NAME)
            col.load()
            return col
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(wait_seconds)
    raise RuntimeError(f"Milvus 未就绪或集合不可用: {COLLECTION_NAME}") from last_err


collection = connect_milvus_with_retry()

# Embedding model
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2", device=device)
try:
    model.max_seq_length = int(os.getenv("MAX_SEQ_LENGTH", "128"))
except Exception:
    pass

# CPU 场景使用线程池隔离编码
encode_executor = ThreadPoolExecutor(max_workers=n_threads)
encode_fn = partial(
    model.encode,
    normalize_embeddings=True,
    convert_to_numpy=True,
)

# 缓存：短期热查询的嵌入与结果
embed_cache = TTLCache(maxsize=int(os.getenv("EMBED_CACHE_SIZE", "10000")), ttl=int(os.getenv("EMBED_CACHE_TTL", "300")))
result_cache = TTLCache(maxsize=int(os.getenv("RESULT_CACHE_SIZE", "10000")), ttl=int(os.getenv("RESULT_CACHE_TTL", "300")))


def _clamp(v: int, lo: int, hi: int) -> int:
    return lo if v < lo else hi if v > hi else v


def get_query_embedding(q: str) -> np.ndarray:
    e = embed_cache.get(q)
    if e is not None:
        return e
    if device == "cuda":
        arr = model.encode([q], normalize_embeddings=True, convert_to_numpy=True)[0]
    else:
        arr = encode_executor.submit(encode_fn, [q]).result()[0]
    embed_cache[q] = arr
    return arr


# 可选：关键词检索备份
json_search = LegalSearchJSON("data/legal_data.json")
json_search.load_data()


# 请求/响应模型
class SearchRequest(BaseModel):
    query: str
    top_k: int = 5
    use_keyword_fallback: bool = True


class SearchResult(BaseModel):
    path: str
    text: str
    score: float
    source: str  # "vector" | "keyword"


class HealthStatus(BaseModel):
    milvus_connected: bool
    collection_loaded: bool
    collection_name: str
    model: str


@app.get("/health", response_model=HealthStatus)
def health_check():
    connected = False
    loaded = False
    try:
        if not connections.has_connection("default"):
            connections.connect("default", host=MILVUS_HOST, port=MILVUS_PORT)
        connected = bool(utility.has_collection(COLLECTION_NAME))
        if connected:
            col = Collection(COLLECTION_NAME)
            _ = col.is_empty
            loaded = True
    except Exception:
        connected = False
        loaded = False
    return HealthStatus(
        milvus_connected=connected,
        collection_loaded=loaded,
        collection_name=COLLECTION_NAME,
        model="paraphrase-multilingual-MiniLM-L12-v2",
    )


@app.post("/search", response_model=List[SearchResult])
def search_legal(req: SearchRequest):
    if not req.query or not req.query.strip():
        return []

    # 结果缓存（按 query/top_k/回退）
    cache_key = (req.query, req.top_k, req.use_keyword_fallback)
    cached = result_cache.get(cache_key)
    if cached is not None:
        return cached

    # 查询嵌入
    qv = get_query_embedding(req.query)

    try:
        # 动态 ef：随 top_k 调整
        ef = _clamp(req.top_k * 10, 64, 512)
        results = collection.search(
            data=[qv],
            anns_field="embedding",
            param={"metric_type": "IP", "params": {"ef": ef}},
            limit=max(1, min(req.top_k * 5, 200)),
            output_fields=["path", "text"],
        )
        output: List[SearchResult] = []
        seen: set[tuple[str, str]] = set()
        for hit in results[0]:
            entity = hit.entity
            path_val = entity.get("path", "")
            text_val = entity.get("text", "")
            key = (path_val, text_val)
            if key in seen:
                continue
            seen.add(key)
            output.append(
                SearchResult(
                    path=path_val,
                    text=text_val,
                    score=float(hit.distance),
                    source="vector",
                )
            )
            if len(output) >= req.top_k:
                break
        # 关键词回退（可选）
        if req.use_keyword_fallback and len(output) < req.top_k:
            kw = json_search.search(req.query)
            for item in kw:
                path_val = item.get("path", "")
                text_val = item.get("name", "")
                key = (path_val, text_val)
                if key in seen:
                    continue
                seen.add(key)
                output.append(
                    SearchResult(
                        path=path_val,
                        text=text_val,
                        score=0.0,
                        source="keyword",
                    )
                )
                if len(output) >= req.top_k:
                    break
        final = output[: req.top_k]
        result_cache[cache_key] = final
        return final
    except Exception:
        if req.use_keyword_fallback:
            kw = json_search.search(req.query)
            final = [
                SearchResult(
                    path=item.get("path", ""),
                    text=item.get("name", ""),
                    score=0.0,
                    source="keyword",
                )
                for item in kw[: req.top_k]
            ]
            result_cache[cache_key] = final
            return final
        return []


@app.get("/keyword_search", response_model=List[SearchResult])
def keyword_search(q: str = Query("", description="关键字"), top_k: int = 10):
    if not q.strip():
        return []
    results = json_search.search(q)
    return [
        SearchResult(
            path=item.get("path", ""),
            text=item.get("name", ""),
            score=0.0,
            source="keyword",
        )
        for item in results[: max(1, min(top_k, 50))]
    ]

