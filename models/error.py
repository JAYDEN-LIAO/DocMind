"""
DocMind Error数据模型
"""
from typing import Optional, Any
from pydantic import BaseModel, Field


class ErrorDetail(BaseModel):
    """错误详情"""
    code: str = Field(..., description="错误码，如DOCUMENT_NOT_FOUND")
    message: str = Field(..., description="人类可读的错误消息")
    details: Optional[Any] = Field(default=None, description="额外错误详情")


class ErrorResponse(BaseModel):
    """统一错误响应格式"""
    error: ErrorDetail


class ErrorCodes:
    """预定义错误码"""
    DOCUMENT_NOT_FOUND = "DOCUMENT_NOT_FOUND"
    DOCUMENT_CONFLICT = "DOCUMENT_CONFLICT"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    PARSE_FAILED = "PARSE_FAILED"
    INDEX_FAILED = "INDEX_FAILED"
    QUERY_FAILED = "QUERY_FAILED"
    VERSION_NOT_FOUND = "VERSION_NOT_FOUND"
    INVALID_PARAMETER = "INVALID_PARAMETER"
    RATE_LIMIT_EXCEEDED = "RATE_LIMIT_EXCEEDED"
    SERVICE_UNAVAILABLE = "SERVICE_UNAVAILABLE"