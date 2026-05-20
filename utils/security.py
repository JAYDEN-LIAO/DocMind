"""
DocMind 安全工具
"""
import re
from pathlib import Path
from typing import Optional
from fastapi import UploadFile
from config import ALLOWED_EXTENSIONS, MAX_FILE_SIZE


class SecurityError(Exception):
    """安全相关异常"""
    pass


class InvalidFileTypeError(SecurityError):
    """无效的文件类型"""
    pass


class FileTooLargeError(SecurityError):
    """文件过大"""
    pass


def sanitize_filename(filename: str) -> str:
    """防止路径穿越攻击，提取安全文件名"""
    name = Path(filename).name
    name = re.sub(r'[^\w\s.-]', '_', name)
    return name


def validate_file(file: UploadFile) -> UploadFile:
    """文件安全校验

    1. 文件扩展名校验
    2. 文件大小校验
    3. 文件名sanitization（防止路径穿越）

    Raises:
        InvalidFileTypeError: 不允许的文件类型
        FileTooLargeError: 文件超过大小限制
    """
    # 1. 文件扩展名校验
    ext = Path(file.filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise InvalidFileTypeError(f"Allowed: {ALLOWED_EXTENSIONS}, got: {ext}")

    # 2. 文件大小校验
    file.file.seek(0, 2)
    size = file.file.tell()
    file.file.seek(0)
    if size > MAX_FILE_SIZE:
        raise FileTooLargeError(f"Max size: {MAX_FILE_SIZE} bytes, got: {size}")

    # 3. 文件名sanitization（防止路径穿越）
    safe_name = sanitize_filename(file.filename)
    file.filename = safe_name

    return file