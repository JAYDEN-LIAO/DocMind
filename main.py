"""
DocMind 主应用入口
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from api import document, query, admin, health
from utils.logging import setup_logging
from config import LOG_CONFIG

# 配置日志
setup_logging(LOG_CONFIG["level"])

# 创建FastAPI应用
app = FastAPI(
    title="DocMind",
    description="Multi-Modal Document Intelligence System",
    version="2.0.0"
)

# CORS配置
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 注册路由
app.include_router(health.router, prefix="/api/v1", tags=["health"])
app.include_router(document.router, prefix="/api/v1", tags=["documents"])
app.include_router(query.router, prefix="/api/v1", tags=["query"])
app.include_router(admin.router, prefix="/api/v1", tags=["admin"])


@app.get("/")
def root():
    return {"message": "DocMind API v2.0", "docs": "/docs"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", reload=True, port=8000)