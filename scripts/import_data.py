import os
import json
import time
from typing import List, Dict

import numpy as np
from pymilvus import (
    connections,
    FieldSchema,
    CollectionSchema,
    DataType,
    Collection,
    utility,
)
from sentence_transformers import SentenceTransformer
from tqdm import tqdm

# 1. 连接 Milvus（支持环境变量）
MILVUS_HOST = os.getenv("MILVUS_HOST", "localhost")
MILVUS_PORT = os.getenv("MILVUS_PORT", "19530")

def connect_with_retry(max_attempts: int = 60, wait_seconds: float = 2.0) -> None:
    last_err: Exception | None = None
    for _ in range(max_attempts):
        try:
            connections.connect("default", host=MILVUS_HOST, port=MILVUS_PORT)
            return
        except Exception as e:  # noqa: BLE001
            last_err = e
            time.sleep(wait_seconds)
    raise RuntimeError(f"无法连接 Milvus {MILVUS_HOST}:{MILVUS_PORT}") from last_err

connect_with_retry()

# 2. 定义 Collection
collection_name = "legal_rules"
EMBED_DIM = 384  # paraphrase-multilingual-MiniLM-L12-v2 输出维度

fields = [
    FieldSchema(name="id", dtype=DataType.INT64, is_primary=True, auto_id=True),
    FieldSchema(name="path", dtype=DataType.VARCHAR, max_length=512),
    FieldSchema(name="text", dtype=DataType.VARCHAR, max_length=2048),
    FieldSchema(name="embedding", dtype=DataType.FLOAT_VECTOR, dim=EMBED_DIM),
]
schema = CollectionSchema(fields, description="法律知识库")

if not utility.has_collection(collection_name):
    collection = Collection(name=collection_name, schema=schema)
else:
    collection = Collection(name=collection_name)

# 2.1 创建向量索引（如不存在）
existing_indexes = collection.indexes
if not existing_indexes:
    index_params = {
        "index_type": "HNSW",
        "metric_type": "IP",  # 使用内积作为相似度（配合向量归一化相当于余弦）
        "params": {"M": 16, "efConstruction": 200},
    }
    collection.create_index(field_name="embedding", index_params=index_params)

# 3. 加载数据并扁平化
def flatten_nodes(nodes: List[Dict]) -> List[Dict[str, str]]:
    flat: List[Dict[str, str]] = []
    for node in nodes:
        path = node.get("path", "")
        text = (node.get("text") or node.get("name") or "").strip()
        if text:
            flat.append({"path": path, "text": text})
        children = node.get("children") or []
        if children:
            flat.extend(flatten_nodes(children))
    return flat

with open("data/legal_data.json", "r", encoding="utf-8") as f:
    data = json.load(f)

# 兼容 README 中导出的结构：顶层为 {'total_nodes': int, 'root_nodes': [...]}
root_nodes = data.get("root_nodes", data if isinstance(data, list) else [])
flat_data = flatten_nodes(root_nodes)

# 3.1 基于 (path, text) 去重，避免重复写入导致检索重复
seen_pairs: set[tuple[str, str]] = set()
deduped: List[Dict[str, str]] = []
for item in flat_data:
    key = (item.get("path", ""), item.get("text", ""))
    if key in seen_pairs:
        continue
    seen_pairs.add(key)
    deduped.append(item)
flat_data = deduped
print(f"去重后条目数: {len(flat_data)}")

# 4. 文本向量化（归一化便于使用 IP 作为余弦相似度）
model = SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")
texts = [item["text"] for item in flat_data]
paths = [item["path"] for item in flat_data]

def l2_normalize(vectors: np.ndarray) -> np.ndarray:
    norms = np.linalg.norm(vectors, axis=1, keepdims=True)
    norms[norms == 0] = 1.0
    return vectors / norms

embeddings = model.encode(texts, show_progress_bar=True, batch_size=256)
embeddings = l2_normalize(np.asarray(embeddings, dtype=np.float32))

# 5. 插入数据（分批）
BATCH = 2000
total = len(texts)
inserted = 0
for start in tqdm(range(0, total, BATCH), desc="插入向量"):
    end = min(start + BATCH, total)
    entities = [
        paths[start:end],
        texts[start:end],
        embeddings[start:end].tolist(),
    ]
    collection.insert(entities)
    inserted += end - start

collection.flush()
collection.load()
print(f"已插入 {inserted} / {total} 条数据到 Milvus（集合: {collection_name}）。")