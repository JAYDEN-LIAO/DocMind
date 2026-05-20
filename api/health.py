"""
DocMind 健康检查API
"""
from fastapi import APIRouter
from pydantic import BaseModel

router = APIRouter()


class HealthResponse(BaseModel):
    status: str
    version: str


@router.get("/health", response_model=HealthResponse)
def health_check():
    """健康检查API"""
    return HealthResponse(status="ok", version="2.0.0")