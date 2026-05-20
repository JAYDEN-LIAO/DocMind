# DocMind 部署文档
# DocMind Deployment Documentation

**版本**：v2.0
**关联文档**：[general_plan.md](general_plan.md)

---

## 一、环境要求

### 1.1 硬件要求

| 组件 | 最低要求 | 推荐配置 |
|------|----------|----------|
| CPU | 2核 | 4核+ |
| 内存 | 4GB | 8GB+ |
| 磁盘 | 20GB | 50GB+ |
| Docker | 20.10+ | 最新版本 |

### 1.2 软件要求

| 软件 | 版本 | 说明 |
|------|------|------|
| Docker | 20.10+ | 容器化 |
| Docker Compose | 2.0+ | 编排工具 |
| Python | 3.11+ | 本地开发 |
| Node.js | 18+ | 前端开发 |

### 1.3 API密钥要求

| 服务 | 密钥 | 获取方式 |
|------|------|----------|
| LLM（主推理） | API Key + BaseURL | OpenAI / 阿里云百炼 |
| Qwen-VL（图表理解） | API Key + BaseURL | 阿里云百炼 |
| MinIO（本地） | 自动生成 | Docker自动创建 |

---

## 二、快速部署

### 2.1 方式一：Docker Compose（推荐）

```bash
# 1. 克隆项目
git clone https://github.com/yourusername/docmind.git
cd docmind

# 2. 配置环境变量
cp env.example .env
vim .env  # 编辑填入API密钥

# 3. 启动所有服务
docker-compose up -d

# 4. 验证服务
curl http://localhost:6333/qdrant/collections  # Qdrant
curl http://localhost:8000/api/v1/health       # Backend API
curl http://localhost:3000                       # Frontend
```

### 2.2 方式二：分开启动

```bash
# 1. 启动基础设施
docker-compose up -d qdrant minio

# 2. 启动后端
cd docmind
docker build -f Dockerfile.backend -t docmind-backend .
docker run -d -p 8000:8000 --env-file .env docmind-backend

# 3. 启动前端
cd react
docker build -f Dockerfile.frontend -t docmind-frontend .
docker run -d -p 3000:80 docmind-frontend
```

---

## 三、环境变量配置

### 3.1 必需配置

```bash
# .env 文件

# ==================== 主推理LLM ====================
LLM_API_BASEURL=https://api.openai.com/v1
LLM_API_KEY=sk-your-openai-key-here
LLM_MODEL=gpt-4o

# ==================== 图表理解LLM ====================
QWEN_API_KEY=your-qwen-api-key
QWEN_API_BASEURL=https://dashscope.aliyuncs.com/compatible-mode/v1

# ==================== MinIO配置 ====================
MINIO_ACCESS_KEY=docmind
MINIO_SECRET_KEY=docmind123
MINIO_ENDPOINT=minio:9000
MINIO_BUCKET=docmind
MINIO_SECURE=false

# ==================== Qdrant配置 ====================
QDRANT_HOST=qdrant
QDRANT_PORT=6333
QDRANT_COLLECTION=docmind_chunks

# ==================== 应用配置 ====================
DOCMIND_DATA_DIR=/data
DEBUG=false
LOG_LEVEL=INFO
```

### 3.2 敏感信息管理

```bash
# 生产环境建议使用 Docker Secrets 或 Vault
# 示例：使用环境变量文件
echo "LLM_API_KEY=sk-xxx" > .env.secrets
docker-compose --env-file .env.secrets up -d
```

---

## 四、Docker配置详解

### 4.1 容器说明

| 容器名 | 镜像 | 端口 | 说明 |
|--------|------|------|------|
| docmind-backend | 本地构建 | 8000 | FastAPI后端 |
| docmind-frontend | 本地构建 | 3000 | React+Nginx前端 |
| docmind-qdrant | qdrant/qdrant:v1.7.0 | 6333, 6334 | 向量数据库 |
| docmind-minio | minio/minio:latest | 9000, 9001 | 对象存储 |

### 4.2 数据卷

| 卷名 | 宿主机路径 | 说明 |
|------|------------|------|
| qdrant_data | Docker管理 | Qdrant持久化数据 |
| minio_data | Docker管理 | MinIO持久化数据 |

### 4.3 网络

```
docmind-network
    ├── docmind-backend
    ├── docmind-frontend
    ├── docmind-qdrant
    └── docmind-minio
```

---

## 五、后端部署

### 5.1 Dockerfile.backend

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# 安装依赖
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 复制代码
COPY . .

# 创建数据目录
RUN mkdir -p /data/charts

# 暴露端口
EXPOSE 8000

# 启动命令
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### 5.2 本地开发

```bash
# 1. 创建虚拟环境
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate

# 2. 安装依赖
pip install -r requirements.txt

# 3. 启动基础设施
docker-compose up -d qdrant minio

# 4. 运行后端
uvicorn main:app --reload --port 8000

# 5. 运行测试
pytest tests/ -v
```

### 5.3 生产部署

```bash
# 1. 构建镜像
docker build -f Dockerfile.backend -t docmind-backend .

# 2. 推送镜像（可选）
docker push yourregistry/docmind-backend:latest

# 3. 部署
docker-compose -f docker-compose.prod.yml up -d
```

---

## 六、前端部署

### 6.1 Dockerfile.frontend

```dockerfile
# 构建阶段
FROM node:18-alpine as builder

WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

# 运行阶段
FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD ["nginx", "-g", "daemon off;"]
```

### 6.2 nginx.conf

```nginx
server {
    listen 80;
    server_name localhost;
    root /usr/share/nginx/html;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }

    location /api/ {
        proxy_pass http://backend:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
    }

    location /minio/ {
        proxy_pass http://minio:9000;
        proxy_set_header Host $host;
    }
}
```

### 6.3 本地开发

```bash
cd react

# 安装依赖
npm install

# 开发模式
npm run dev

# 生产构建
npm run build
```

---

## 七、数据库初始化

### 7.1 SQLite自动初始化

SQLite无需手动初始化，程序启动时自动创建：

```python
# main.py
@app.on_event("startup")
async def startup():
    init_database()  # 自动创建表
```

### 7.2 手动初始化（可选）

```bash
python -c "
from storage.sqlite_store import init_database
init_database()
print('Database initialized successfully')
"
```

---

## 八、Qdrant配置

### 8.1 Collection自动创建

程序启动时自动创建Collection：

```python
# storage/qdrant_store.py
def ensure_collection():
    if not client.collection_exists(COLLECTION_NAME):
        client.create_collection(...)
```

### 8.2 手动创建Collection

```bash
curl -X PUT http://localhost:6333/collections/docmind_chunks \
  -H "Content-Type: application/json" \
  -d '{
    "vectors": {
      "size": 1536,
      "distance": "Cosine"
    }
  }'
```

---

## 九、MinIO配置

### 9.1 控制台访问

- 访问地址：http://localhost:9001
- 用户名：docmind（或MINIO_ACCESS_KEY）
- 密码：docmind123（或MINIO_SECRET_KEY）

### 9.2 创建Bucket

程序启动时自动创建`docmind` bucket：

```python
# storage/minio_store.py
def _ensure_bucket(self):
    if not self.client.bucket_exists(self.bucket):
        self.client.make_bucket(self.bucket)
```

---

## 十、监控与日志

### 10.1 日志级别配置

```bash
# .env
LOG_LEVEL=INFO  # DEBUG/INFO/WARNING/ERROR
```

### 10.2 查看日志

```bash
# 后端日志
docker logs docmind-backend -f

# 前端日志
docker logs docmind-frontend -f

# Qdrant日志
docker logs docmind-qdrant -f
```

### 10.3 健康检查

```bash
# 完整健康检查
curl http://localhost:8000/api/v1/health

# 检查Qdrant
curl http://localhost:6333/qdrant/collections

# 检查MinIO
curl http://localhost:9000/minio/health/live
```

---

## 十一、故障排查

### 11.1 常见问题

| 问题 | 原因 | 解决方案 |
|------|------|----------|
| Qdrant连接失败 | 容器未启动 | `docker-compose up -d qdrant` |
| API Key无效 | 密钥错误 | 检查.env中的LLM_API_KEY |
| 前端无法访问 | 端口冲突 | 检查3000端口是否被占用 |
| 上传失败 | 文件类型不支持 | 确保是.pdf/.docx/.doc文件 |

### 11.2 日志定位

```bash
# 查看后端错误日志
docker logs docmind-backend --tail=100 | grep ERROR

# 查看Qdrant错误
docker logs docmind-qdrant --tail=50

# 查看MinIO错误
docker logs docmind-minio --tail=50
```

---

## 十二、安全配置

### 12.1 生产环境检查清单

- [ ] 修改所有默认密码
- [ ] 配置HTTPS（反向代理）
- [ ] 限制API访问IP
- [ ] 启用防火墙
- [ ] 定期备份数据

### 12.2 HTTPS配置（可选）

使用Nginx反向代理：

```nginx
server {
    listen 443 ssl;
    ssl_certificate /path/to/cert.pem;
    ssl_certificate_key /path/to/key.pem;
    
    location / {
        proxy_pass http://docmind-frontend:80;
    }
    
    location /api/ {
        proxy_pass http://docmind-backend:8000;
    }
}
```

---

## 十三、扩展部署

### 13.1 多实例部署

```yaml
# docker-compose.prod.yml
services:
  backend:
    deploy:
      replicas: 2
    ...
```

### 13.2 使用外部服务

```yaml
# 使用云数据库替代SQLite
services:
  backend:
    environment:
      DATABASE_URL: postgresql://user:pass@host:5432/docmind

# 使用云向量数据库
services:
  backend:
    environment:
      QDRANT_HOST: your-qdrant-cloud.com
      QDRANT_PORT: 6333
```

---

*文档版本：v2.0*
*创建时间：2026-04-20*
*上次更新：2026-04-21*
