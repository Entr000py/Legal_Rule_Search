import os
import time
from typing import List

import numpy as np
from fastapi import FastAPI, Query
from pydantic import BaseModel
from pymilvus import connections, Collection, utility
from sentence_transformers import SentenceTransformer

from .keyword_search import LegalSearchJSON

app = FastAPI(title="法律知识检索API", version="1.0")

# 1. 初始化 Milvus 连接和模型（支持环境变量）
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")
COLLECTION_NAME = os.getenv("MILVUS_COLLECTION", "legal_rules")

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

model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")

# 可选：关键词检索备用
json_search = LegalSearchJSON("data/legal_data.json")
json_search.load_data()


def l2_normalize(v: np.ndarray) -> np.ndarray:
    n = np.linalg.norm(v)
    return v if n == 0 else v / n


# 2. 定义请求和响应模型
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


# 3. 健康检查
@app.get("/health", response_model=HealthStatus)
def health_check():
    connected = False
    loaded = False
    try:
        # 确保连接存在
        if not connections.has_connection("default"):
            connections.connect("default", host=MILVUS_HOST, port=MILVUS_PORT)
        # 判断集合是否存在来代表“连接已建立”
        connected = bool(utility.has_collection(COLLECTION_NAME))
        if connected:
            # 访问轻量属性验证可用性，无需强制 load()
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


# 4. 语义检索接口（Milvus）
@app.post("/search", response_model=List[SearchResult])
def search_legal(req: SearchRequest):
    if not req.query or not req.query.strip():
        return []

    qv = model.encode([req.query])[0].astype(np.float32)
    qv = l2_normalize(qv)

    try:
        results = collection.search(
            data=[qv],
            anns_field="embedding",
            param={"metric_type": "IP", "params": {"ef": 64}},
            # 扩大召回数量，便于后续去重后仍能满足 top_k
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
        # 关键词回退（可选）：若向量结果过少或分数过低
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
        return output[: req.top_k]
    except Exception:
        # 向量检索失败时，使用关键词回退
        if req.use_keyword_fallback:
            kw = json_search.search(req.query)
            return [
                SearchResult(
                    path=item.get("path", ""),
                    text=item.get("name", ""),
                    score=0.0,
                    source="keyword",
                )
                for item in kw[: req.top_k]
            ]
        return []


# 5. 纯关键词检索接口（复用 JSON 逻辑）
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