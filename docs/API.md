# DocMind API 接口文档
# DocMind API Documentation

**版本**：v2.0
**关联文档**：[general_plan.md](general_plan.md)

---

## 一、API概述

### 1.1 基础信息

| 项目 | 值 |
|------|-----|
| 基础URL | `/api/v1` |
| 认证方式 | API Key（在Header中传递） |
| 响应格式 | JSON |
| 错误格式 | 统一ErrorResponse |

### 1.2 通用Header

```
Authorization: Bearer {API_KEY}
Content-Type: application/json
```

### 1.3 通用错误响应

```json
{
    "error": {
        "code": "ERROR_CODE",
        "message": "错误消息",
        "details": {}
    }
}
```

### 1.4 预定义错误码

| 错误码 | HTTP状态码 | 说明 |
|--------|------------|------|
| DOCUMENT_NOT_FOUND | 404 | 文档不存在 |
| DOCUMENT_CONFLICT | 409 | 并发冲突 |
| INVALID_FILE_TYPE | 400 | 不支持的文件类型 |
| FILE_TOO_LARGE | 413 | 文件超过限制 |
| PARSE_FAILED | 500 | 文档解析失败 |
| INDEX_FAILED | 500 | 索引失败 |
| QUERY_FAILED | 500 | 查询失败 |
| VERSION_NOT_FOUND | 404 | 版本不存在 |
| INVALID_PARAMETER | 400 | 参数无效 |
| RATE_LIMIT_EXCEEDED | 429 | 速率超限 |
| SERVICE_UNAVAILABLE | 503 | 服务不可用 |

---

## 二、文档API

### 2.1 上传文档

```
POST /api/v1/documents/upload
Content-Type: multipart/form-data
```

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| file | File | 是 | PDF/Word文件 |

**成功响应** (200)：

```json
{
    "document_id": "doc_001",
    "name": "annual_report_2024.pdf",
    "chunks": [
        {
            "chunk_id": "doc_001_text_0",
            "chunk_type": "text",
            "content": "...",
            "metadata": {
                "page_number": 1,
                "section_path": "1"
            }
        },
        {
            "chunk_id": "doc_001_table_0",
            "chunk_type": "table",
            "content": "表头 | 数据行1\n...",
            "metadata": {
                "page_number": 5,
                "table_id": "doc_001_table_0",
                "row_count": 10,
                "column_count": 4
            },
            "header_row": ["列1", "列2", "列3", "列4"],
            "data_rows": [["a", "b", "c", "d"]]
        },
        {
            "chunk_id": "doc_001_chart_0",
            "chunk_type": "chart",
            "content": "图表显示2024年Q1-Q4销售额增长趋势...",
            "metadata": {
                "page_number": 10,
                "chart_id": "doc_001_chart_0",
                "chart_type": "line",
                "llm_description": "折线图展示2024年..."
            }
        }
    ],
    "metadata": {
        "page_count": 50,
        "file_size": 2097152
    }
}
```

**错误响应** (400/413/500)：

```json
{
    "error": {
        "code": "INVALID_FILE_TYPE",
        "message": "Only PDF and Word documents are supported",
        "details": {
            "allowed_types": [".pdf", ".docx", ".doc"]
        }
    }
}
```

---

### 2.2 文档列表

```
GET /api/v1/documents
```

**请求参数**：

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| page | int | 1 | 页码（从1开始） |
| page_size | int | 20 | 每页数量（1-100） |

**成功响应** (200)：

```json
{
    "items": [
        {
            "doc_id": "doc_001",
            "name": "annual_report_2024.pdf",
            "created_at": "2024-04-20T10:00:00Z",
            "updated_at": "2024-04-20T10:00:00Z",
            "metadata": {
                "page_count": 50,
                "file_size": 2097152
            },
            "chunk_counts": {
                "text": 120,
                "table": 15,
                "chart": 8
            }
        }
    ],
    "total": 25,
    "page": 1,
    "page_size": 20,
    "total_pages": 2
}
```

---

### 2.3 获取文档详情

```
GET /api/v1/documents/{doc_id}
```

**成功响应** (200)：

```json
{
    "doc_id": "doc_001",
    "name": "annual_report_2024.pdf",
    "created_at": "2024-04-20T10:00:00Z",
    "updated_at": "2024-04-20T10:00:00Z",
    "fingerprint": "a1b2c3d4e5f6...",
    "current_version": 3,
    "metadata": {
        "page_count": 50,
        "file_size": 2097152
    },
    "chunk_counts": {
        "text": 120,
        "table": 15,
        "chart": 8,
        "total": 143
    }
}
```

**错误响应** (404)：

```json
{
    "error": {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "Document with id 'doc_001' not found"
    }
}
```

---

### 2.4 删除文档

```
DELETE /api/v1/documents/{doc_id}
```

**行为说明**：
- 软删除：`is_deleted=true`，`deleted_at=now()`
- 版本历史保留
- Qdrant中的chunks保留（供历史查询引用）

**成功响应** (200)：

```json
{
    "message": "Document deleted successfully",
    "doc_id": "doc_001"
}
```

---

### 2.5 获取文档图表

```
GET /api/v1/documents/{doc_id}/charts
```

**成功响应** (200)：

```json
{
    "doc_id": "doc_001",
    "charts": [
        {
            "chunk_id": "doc_001_chart_0",
            "page": 10,
            "chart_type": "line",
            "raw_image_path": "charts/doc_001/chart_0.png",
            "llm_description": "折线图展示2024年Q1-Q4销售额增长趋势..."
        }
    ]
}
```

---

### 2.6 增量更新文档

```
POST /api/v1/documents/{doc_id}/update
Content-Type: multipart/form-data
```

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| file | File | 是 | 新版本PDF/Word文件 |

**成功响应** (200)：

```json
{
    "message": "增量更新完成",
    "doc_id": "doc_001",
    "version_number": 4,
    "changed_chunks": ["doc_001_text_5", "doc_001_table_2"],
    "fingerprint": "e5f6g7h8..."
}
```

**错误响应** (409)：

```json
{
    "error": {
        "code": "DOCUMENT_CONFLICT",
        "message": "Document is being updated by another process. Please retry.",
        "details": {
            "retry_after_seconds": 5
        }
    }
}
```

---

## 三、查询API

### 3.1 问答

```
POST /api/v1/query
Content-Type: application/json
```

**请求参数**：

```json
{
    "question": "2024年供应链有哪些变化？与图表反映的趋势有什么关系？",
    "doc_ids": ["doc_001", "doc_002"],
    "max_hops": 2,
    "as_of": null
}
```

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| question | string | 必填 | 问题文本（1-2000字） |
| doc_ids | array[string] | 必填 | 要查询的文档ID列表 |
| max_hops | int | 2 | 最大跳数（1-3） |
| as_of | datetime | null | 时间旅行查询时间点 |

**成功响应** (200)：

```json
{
    "answer": "2024年供应链主要变化包括...这些变化与图表反映的趋势一致，显示...",
    "confidence": {
        "score": 0.85,
        "retrieval_score": 0.82,
        "self_consistency_score": 0.88,
        "reasons": ["检索相关性高", "答案自洽性强", "多跳推理（2跳）"]
    },
    "citations": [
        {
            "chunk_id": "doc_001_text_15",
            "page": 12,
            "excerpt": "2024年供应链优化了上游渠道...",
            "score": 0.89
        },
        {
            "chunk_id": "doc_001_table_3",
            "page": 15,
            "excerpt": "Q1 | Q2 | Q3 | Q4\n...",
            "score": 0.85
        }
    ],
    "reasoning_chain": {
        "question": "2024年供应链有哪些变化？与图表反映的趋势有什么关系？",
        "steps": [
            {
                "sub_question": {
                    "id": 0,
                    "text": "2024年供应链有哪些主要变化？",
                    "expected_chunk_type": "text",
                    "depends_on": []
                },
                "retrieved_chunks": [
                    {
                        "chunk_id": "doc_001_text_15",
                        "page": 12,
                        "excerpt": "2024年供应链优化了上游渠道...",
                        "score": 0.89
                    }
                ],
                "partial_answer": "2024年供应链主要变化包括：1）上游渠道优化... 2）物流网络重构...",
                "confidence": 0.85,
                "executed": true
            },
            {
                "sub_question": {
                    "id": 1,
                    "text": "图表反映了什么趋势？",
                    "expected_chunk_type": "chart",
                    "depends_on": [0]
                },
                "retrieved_chunks": [
                    {
                        "chunk_id": "doc_001_chart_0",
                        "page": 10,
                        "excerpt": "图表显示销售额逐季增长...",
                        "score": 0.82
                    }
                ],
                "partial_answer": "图表显示2024年Q1-Q4销售额呈上升趋势...",
                "confidence": 0.88,
                "executed": true
            }
        ],
        "final_answer": "2024年供应链主要变化包括...这些变化与图表反映的销售额上升趋势一致，说明...",
        "terminated_reason": "confidence_threshold"
    }
}
```

---

### 3.2 查询历史

```
GET /api/v1/query/history
```

**请求参数**：

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| page | int | 1 | 页码 |
| page_size | int | 20 | 每页数量 |

**成功响应** (200)：

```json
{
    "items": [
        {
            "history_id": "hist_001",
            "question": "2024年供应链有哪些变化？",
            "answer_preview": "2024年供应链主要变化包括...",
            "confidence_score": 0.85,
            "created_at": "2024-04-20T10:30:00Z",
            "doc_ids": ["doc_001"]
        }
    ],
    "total": 50,
    "page": 1,
    "page_size": 20,
    "total_pages": 3
}
```

---

### 3.3 删除查询历史

```
DELETE /api/v1/query/history/{history_id}
```

**成功响应** (200)：

```json
{
    "message": "History deleted successfully",
    "history_id": "hist_001"
}
```

---

## 四、管理API

### 4.1 版本历史

```
GET /api/v1/admin/versions/{doc_id}
```

**请求参数**：

| 参数 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| page | int | 1 | 页码 |
| page_size | int | 20 | 每页数量 |

**成功响应** (200)：

```json
{
    "doc_id": "doc_001",
    "versions": [
        {
            "version_id": "doc_001_v3",
            "version_number": 3,
            "fingerprint": "a1b2c3...",
            "created_at": "2024-04-20T12:00:00Z",
            "total_chunk_count": 143,
            "changed_chunk_count": 5
        },
        {
            "version_id": "doc_001_v2",
            "version_number": 2,
            "fingerprint": "d4e5f6...",
            "created_at": "2024-04-20T10:00:00Z",
            "total_chunk_count": 140,
            "changed_chunk_count": 12
        }
    ],
    "total": 3,
    "page": 1,
    "page_size": 20,
    "total_pages": 1
}
```

---

### 4.2 版本对比

```
GET /api/v1/admin/versions/{doc_id}/compare
```

**请求参数**：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| from_version | int | 是 | 源版本号 |
| to_version | int | 是 | 目标版本号 |

**成功响应** (200)：

```json
{
    "from_version": {
        "version_id": "doc_001_v2",
        "version_number": 2,
        "created_at": "2024-04-20T10:00:00Z"
    },
    "to_version": {
        "version_id": "doc_001_v3",
        "version_number": 3,
        "created_at": "2024-04-20T12:00:00Z"
    },
    "changes": {
        "added": [
            {
                "chunk_id": "doc_001_text_50",
                "chunk_type": "text",
                "content": "新增内容...",
                "page": 25
            }
        ],
        "deleted": [
            {
                "chunk_id": "doc_001_text_30",
                "chunk_type": "text",
                "content": "被删除的内容..."
            }
        ],
        "modified": [
            {
                "old": {
                    "chunk_id": "doc_001_text_10",
                    "content": "旧内容..."
                },
                "new": {
                    "chunk_id": "doc_001_text_10",
                    "content": "新内容..."
                }
            }
        ]
    }
}
```

---

### 4.3 获取指定版本的Chunks

```
GET /api/v1/admin/versions/{doc_id}/{version_number}/chunks
```

**成功响应** (200)：

```json
{
    "doc_id": "doc_001",
    "version_number": 2,
    "chunks": [
        {
            "chunk_id": "doc_001_text_0",
            "chunk_type": "text",
            "content": "...",
            "version_content": "v2的内容..."
        }
    ]
}
```

---

## 五、健康检查API

### 5.1 健康检查

```
GET /api/v1/health
```

**成功响应** (200)：

```json
{
    "status": "healthy",
    "qdrant": "connected",
    "database": "connected",
    "minio": "connected",
    "qwen_vl": "available",
    "llm": "available",
    "timestamp": "2024-04-20T10:00:00Z"
}
```

**降级响应** (200)：

```json
{
    "status": "degraded",
    "qdrant": "connected",
    "database": "connected",
    "minio": "error: Connection timeout",
    "qwen_vl": "available",
    "llm": "available",
    "timestamp": "2024-04-20T10:00:00Z"
}
```

---

## 六、速率限制

### 6.1 限制规则

| 端点 | 限制 | 窗口 |
|------|------|------|
| /documents/upload | 10次 | 1分钟 |
| /query | 30次 | 1分钟 |
| /documents/{id}/update | 10次 | 1分钟 |
| /chart_analysis | 5次 | 1分钟（Qwen-VL成本高） |

### 6.2 超限响应

```json
{
    "error": {
        "code": "RATE_LIMIT_EXCEEDED",
        "message": "Rate limit exceeded for upload",
        "details": {
            "retry_after_seconds": 60,
            "remaining": 0
        }
    }
}
```

**HTTP状态码**：429

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
