# ⚖️ Legal-Rule-Search: 智能法律条文检索系统

![Python Version](https://img.shields.io/badge/python-3.11-blue.svg)
![Framework](https://img.shields.io/badge/framework-FastAPI-green.svg)
![Docker Ready](https://img.shields.io/badge/docker-ready-blue.svg?logo=docker)
![License](https://img.shields.io/badge/license-MIT-lightgrey.svg)

**Legal-Rule-Search** 是一个专为开发者、法律从业者和研究人员设计的高性能法律条文检索系统。它融合了现代 AI 驱动的语义搜索与传统的关键词匹配技术，能够从结构化的法律知识库中提供快速、精准且高相关的检索结果。

整个系统通过一套简洁的 RESTful API 对外提供服务，并已完全 Docker 化，支持在任何环境中一键部署。

---

### ✨ 项目亮点

-   **混合搜索引擎**: 结合了用于理解上下文的 **语义搜索** (基于 Milvus 和 Sentence-Transformers) 和用于精确匹配的 **关键词搜索**。
-   **高性能向量数据库**: 基于 **Milvus** 构建，确保在海量数据集下也能实现毫秒级的检索速度。
-   **RESTful API**: 基于 **FastAPI** 构建的简洁而强大的 API，使其能轻松集成到任何应用中。
-   **Docker 化一键部署**: 提供 `docker-compose.yml` 文件，支持一键启动包括 API、数据库及所有依赖在内的完整技术栈。
-   **自动化数据导入**: 提供开箱即用的脚本，自动处理、向量化并导入您的法律数据 (`legal_data.json`)。
-   **智能回退机制**: 当语义搜索结果不足时，系统会自动回退到关键词搜索，确保返回结果的健壮性。

---
### 🏗️ 系统架构概述

**核心流程**

1.  **用户/客户端**
    * 通过 **HTTP 请求** 与系统进行交互。

2.  **FastAPI API 服务器** (应用层)
    * 接收来自客户端的 HTTP 请求。
    * 作为整个系统的核心，负责处理业务逻辑和调度。

**数据检索与存储**

FastAPI 服务器会根据请求类型，执行两种不同的检索策略：

* **路径一：语义检索**
    * 服务器调用 **Milvus** (向量数据库) 进行语义相似度搜索。
    * Milvus 用于存储和检索高维向量数据。

* **路径二：关键词回退**
    * 当语义检索不适用或失败时，服务器会回退到 **JSON 本地数据** 进行关键词匹配或直接查询。

**底层支持服务**

无论是哪种检索路径，系统都依赖以下两个底层服务：

* **MinIO** (对象存储)
    * 用于存储非结构化数据，例如文件、图片等对象。

* **etcd** (元数据)
    * 用于存储系统的关键元数据、配置信息和服务发现等。

---


-   **FastAPI API 服务器**: 所有检索请求的统一入口。它负责处理请求，使用句向量模型对查询进行编码，并与 Milvus 通信。
-   **Milvus**: 核心的向量数据库，用于存储法律条文的向量嵌入并执行高速相似度检索。
-   **MinIO & ETCD**: Milvus 运行所需的后端依赖，分别用于对象存储和元数据管理。

### 🛠️ 技术栈

-   **后端**: Python 3.11, FastAPI, Uvicorn
-   **向量检索**: Milvus 2.4
-   **NLP 模型**: `paraphrase-multilingual-MiniLM-L12-v2` (来自 Sentence-Transformers)
-   **容器化**: Docker, Docker Compose
-   **数据处理**: Pydantic, NumPy

### 🚀 快速开始

请遵循以下步骤，在您的本地机器或服务器上启动并运行本项目。

#### 环境要求

-   [Docker](https://docs.docker.com/engine/install/)
-   [Docker Compose](https://docs.docker.com/compose/install/) (通常随 Docker Desktop 一同安装)
-   在项目根目录下放置一份 `legal_data.json` 文件。具体格式请参见“数据格式”部分。

#### 1. 克隆项目仓库

```bash
git clone https://github.com/your-username/legal-rule-search.git
cd legal-rule-search
```

#### 2. 启动所有服务

使用 Docker Compose 是运行本项目的最可靠方式。下面这条命令将构建 API 镜像，下载所有依赖（包括 Milvus），并按正确顺序启动所有服务。

```bash
# 此命令将构建镜像并在后台启动所有服务。
# 首次启动可能需要几分钟时间来下载所需镜像。
docker compose up --build -d
```

#### 3. 导入数据

待所有服务启动后，执行数据导入脚本。该脚本会读取 `legal_data.json`，为每个条目生成向量嵌入，并将其存入 Milvus。

```bash
# 此命令会在一个临时容器中运行导入脚本。
docker compose run --rm import
```

您会看到一个进度条，显示数据处理和导入的进程。完成后，API 便准备好接收请求了。

### 🔌 API 调用

API 服务监听于 `http://localhost:8000`。

#### 健康检查

验证 API 及其到 Milvus 的连接是否正常。

```bash
curl http://localhost:8000/health
```

#### 语义检索(推荐)

这是执行语义检索的核心接口。

**请求 (`POST /search`)**:

```bash
curl -sS -X POST "http://localhost:8000/search" -H "Content-Type: application/json" -d "{\"query\":\"劳务合同纠纷\",\"top_k\":3}"
```

**响应**:

```json
[
  {
  "path":"合同、准合同纠纷/合同纠纷/劳务合同纠纷",
  "text":"劳务合同纠纷",
  "score":1.0,
  "source":"vector"
  },
  {
  "path":"劳动争议、人事争议/劳动争议/劳动合同纠纷",
  "text":"劳动合同纠纷",
  "score":0.9918482303619385,
  "source":"vector"
  },
  {
  "path":"劳动争议、人事争议/劳动争议/劳动合同纠纷/劳务派遣合同纠纷",
  "text":"劳务派遣合同纠纷",
  "score":0.9818830490112305,
  "source":"vector"
  }
]
```

#### 关键词检索

一个用于简单关键词匹配的备用接口。

**请求 (`GET /keyword_search`)**:

```bash
curl "http://localhost:8000/keyword_search?q=合同&top_k=5"
```

**响应**:

```json
[
  {
    "path": "合同、准合同纠纷/合同纠纷/",
    "text": "合同纠纷",
    "score": 0.0,
    "source": "keyword"
  }
]
```

### 📄 数据格式 (`legal_data.json`)

导入脚本期望在项目根目录中找到 `legal_data.json` 文件(可以通过`legal_search_enhanced.py`转化`rule.text`得到)。该文件应包含一个树状结构的法律条文。脚本会自动将其扁平化处理。

树中的每个节点都应包含一个 `name` 或 `text` 字段（将被向量化）和一个 `path` 字段。

**示例结构**:

```json
{
  "total_nodes": 123,
  "root_nodes": [
    {
      "name": "第一部分 刑事案由",
      "path": "刑事案由",
      "children": [
        {
          "name": "渎职罪",
          "path": "刑事案由/渎职罪",
          "children": [
            {
              "name": "滥用职权案",
              "path": "刑事案由/渎职罪/滥用职权案",
              "children": []
            }
          ]
        }
      ]
    }
  ]
}
```

### ⚙️ 配置

系统可通过环境变量进行配置，这些变量已在 `docker-compose.yml` 中为容器化部署设置好。

| 变量              | 描述                     | 默认值          |
| ----------------- | ------------------------ | --------------- |
| `MILVUS_HOST`     | Milvus 服务器的主机名。    | `milvus`        |
| `MILVUS_PORT`     | Milvus 服务器的端口。      | `19530`         |
| `MILVUS_COLLECTION`| Milvus 中的集合（Collection）名称。 | `legal_rules` |

<details>
<summary><strong>手动部署 (不使用 Docker)</strong></summary>

虽然推荐使用 Docker，但如果您已有可用的 Milvus 实例，也可以手动运行本项目。

1.  **安装 Milvus**: 请遵循 [Milvus 官方安装指南](https://milvus.io/docs/install_standalone-docker.md)。
2.  **设置 Python 环境**:
    ```bash
    python3 -m venv venv
    source venv/bin/activate
    pip install -r requirements.txt
    ```
3.  **配置环境变量**:
    ```bash
    export MILVUS_HOST='<你的Milvus服务器IP>'
    export MILVUS_PORT='19530'
    ```
4.  **导入数据**:
    ```bash
    python milvus_data_import.py
    ```
5.  **运行 API 服务器**:
    ```bash
    uvicorn legal_serach_milvus:app --host 0.0.0.0 --port 8000
    ```

</details>

### 🤝 贡献

欢迎任何形式的贡献！如果您有改进建议或发现 Bug，请随时提交 Issue 或 Pull Request。

### 📜 开源许可

本项目基于 MIT 许可证开源。详情请参见 [LICENSE](LICENSE) 文件。
