"""
DocMind 文档解析器
"""
from typing import Optional
from pathlib import Path

from models.document import MultiModalDocument, DocumentMetadata
from core.parser.text_parser import TextParser
from core.parser.table_parser import TableParser
from core.parser.chart_parser import ChartParser


class DocumentParser:
    """文档解析器

    整合文字、表格、图表解析器，完成多模态文档的解析。
    """

    def __init__(self):
        self.text_parser = TextParser()
        self.table_parser = TableParser()
        self.chart_parser = ChartParser()

    def parse(self, doc_id: str, filename: str, raw_content: bytes) -> MultiModalDocument:
        """解析文档

        Args:
            doc_id: 文档ID
            filename: 文件名
            raw_content: 原始文件内容

        Returns:
            MultiModalDocument: 解析后的多模态文档
        """
        # 构建基本文档
        metadata = DocumentMetadata(
            title=Path(filename).stem,
            file_size=len(raw_content)
        )

        doc = MultiModalDocument(
            doc_id=doc_id,
            name=filename,
            raw_content=raw_content,
            metadata=metadata
        )

        # 解析各类型内容
        doc.text_chunks = self.text_parser.parse(doc)
        doc.table_chunks = self.table_parser.parse(doc)
        doc.chart_chunks = self.chart_parser.parse(doc)

        # 更新元数据
        doc.metadata.page_count = self._estimate_page_count(doc)

        return doc

    def _estimate_page_count(self, doc: MultiModalDocument) -> int:
        """估算页数

        基于已解析的chunks统计页码
        """
        max_page = 0

        for chunk in doc.text_chunks:
            if hasattr(chunk.metadata, 'page_number'):
                max_page = max(max_page, chunk.metadata.page_number)

        for chunk in doc.table_chunks:
            if hasattr(chunk.metadata, 'page_number'):
                max_page = max(max_page, chunk.metadata.page_number)

        for chunk in doc.chart_chunks:
            if hasattr(chunk.metadata, 'page_number'):
                max_page = max(max_page, chunk.metadata.page_number)

        return max_page if max_page > 0 else 1