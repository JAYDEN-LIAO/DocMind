"""
DocMind 文字解析器
"""
from typing import Optional
from pathlib import Path
import re

from models.chunk import TextChunk, TextChunkMetadata, ChunkType, generate_chunk_id
from models.document import MultiModalDocument, DocumentMetadata
from utils.text import count_tokens, split_by_tokens
from config import CHUNK_STRATEGY


class TextParser:
    """文字解析器

    负责从PDF/Word文档中提取文字内容，并按段落切分chunks。
    """

    def __init__(self):
        self.config = CHUNK_STRATEGY["text"]

    def parse(self, doc: MultiModalDocument) -> list[TextChunk]:
        """解析文字内容为chunks

        Args:
            doc: 多模态文档

        Returns:
            TextChunk列表
        """
        chunks = []
        text_parts = self._extract_text_parts(doc.raw_content, doc.name)

        index = 0
        for part in text_parts:
            page = part.get("page", 1)
            content = part.get("content", "")
            section_path = part.get("section_path", "")
            is_heading = part.get("is_heading", False)
            heading_level = part.get("heading_level")

            if not content.strip():
                continue

            # 按token分割
            if count_tokens(content) > self.config["max_tokens"]:
                sub_chunks = self._split_content(content, self.config["max_tokens"], self.config.get("overlap_tokens", 0))
                for i, sub_content in enumerate(sub_chunks):
                    chunk_id = generate_chunk_id(doc.doc_id, ChunkType.TEXT, index)
                    metadata = TextChunkMetadata(
                        page_number=page,
                        section_path=section_path if i == 0 else "",
                        is_heading=False,
                        heading_level=None
                    )
                    chunk = TextChunk(
                        chunk_id=chunk_id,
                        doc_id=doc.doc_id,
                        content=sub_content,
                        metadata=metadata,
                        content_hash=TextChunk.compute_content_hash(sub_content),
                        token_count=count_tokens(sub_content)
                    )
                    chunks.append(chunk)
                    index += 1
            else:
                chunk_id = generate_chunk_id(doc.doc_id, ChunkType.TEXT, index)
                metadata = TextChunkMetadata(
                    page_number=page,
                    section_path=section_path,
                    is_heading=is_heading,
                    heading_level=heading_level
                )
                chunk = TextChunk(
                    chunk_id=chunk_id,
                    doc_id=doc.doc_id,
                    content=content,
                    metadata=metadata,
                    content_hash=TextChunk.compute_content_hash(content),
                    token_count=count_tokens(content)
                )
                chunks.append(chunk)
                index += 1

        return chunks

    def _extract_text_parts(self, raw_content: bytes, filename: str) -> list[dict]:
        """提取文字内容

        根据文件类型调用不同的解析器
        """
        ext = Path(filename).suffix.lower()

        if ext == '.pdf':
            return self._extract_from_pdf(raw_content)
        elif ext in ['.docx', '.doc']:
            return self._extract_from_docx(raw_content)
        else:
            return []

    def _extract_from_pdf(self, raw_content: bytes) -> list[dict]:
        """从PDF提取文字

        使用PDFMiner提取文字，保持段落结构
        """
        try:
            from pdfminer.high_level import extract_text
            from io import BytesIO

            text = extract_text(BytesIO(raw_content))
            return self._parse_text_to_parts(text)
        except ImportError:
            # PDFMiner未安装，返回空
            return []

    def _extract_from_docx(self, raw_content: bytes) -> list[dict]:
        """从Word文档提取文字

        使用python-docx提取文字和格式信息
        """
        try:
            from docx import Document
            from io import BytesIO

            doc = Document(BytesIO(raw_content))
            parts = []
            page = 1

            for para in doc.paragraphs:
                text = para.text.strip()
                if not text:
                    continue

                # 判断是否为标题
                is_heading = False
                heading_level = None
                style_name = para.style.name if para.style else ""

                if "Heading" in style_name or "Title" in style_name or "Caption" in style_name:
                    is_heading = True
                    if "Heading 1" in style_name:
                        heading_level = 1
                    elif "Heading 2" in style_name:
                        heading_level = 2
                    elif "Heading 3" in style_name:
                        heading_level = 3
                    else:
                        heading_level = 4

                parts.append({
                    "page": page,
                    "content": text,
                    "section_path": "",
                    "is_heading": is_heading,
                    "heading_level": heading_level
                })

            return parts
        except ImportError:
            return []

    def _parse_text_to_parts(self, text: str) -> list[dict]:
        """将纯文本解析为带格式的部分

        简单实现：按段落分割，识别标题特征
        """
        parts = []
        lines = text.split('\n')
        page = 1
        current_section = ""

        for line in lines:
            line = line.strip()
            if not line:
                continue

            # 简单标题检测：短行+特定格式
            is_heading = False
            heading_level = None

            # 纯数字编号行（如 "1.2.3"）
            if re.match(r'^\d+(\.\d+)*\s', line):
                is_heading = True
                heading_level = line.count('.') + 1

            # 全部大写且较短
            elif line.isupper() and len(line) < 100:
                is_heading = True
                heading_level = 1

            if is_heading and heading_level:
                current_section = line[:20]

            parts.append({
                "page": page,
                "content": line,
                "section_path": current_section,
                "is_heading": is_heading,
                "heading_level": heading_level
            })

        return parts

    def _split_content(self, content: str, max_tokens: int, overlap_tokens: int) -> list[str]:
        """分割内容为多个chunk

        重叠50 tokens
        """
        return split_by_tokens(content, max_tokens, overlap_tokens)

    def generate_section_path(page_elements: list) -> str:
        """根据页面元素生成section_path

        格式：1.1.3（章.节.小节）

        算法：
        1. 遍历页面元素，识别标题（字号>正文且加粗）
        2. 根据缩进级别确定层级
        3. 构建路径
        """
        section_path = ""
        heading_stack = []

        for elem in page_elements:
            if hasattr(elem, 'is_heading') and elem.is_heading:
                level = elem.heading_level  # 1-6
                # 更新栈：保持同级别的标题，弹出更深级别的
                while len(heading_stack) >= level:
                    heading_stack.pop()
                heading_stack.append(elem.text[:20])  # 截断20字

                # 生成路径字符串
                path_parts = [str(i+1) for i in range(len(heading_stack))]
                section_path = ".".join(path_parts)

        return section_path