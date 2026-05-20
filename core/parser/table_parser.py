"""
DocMind 表格解析器
"""
from typing import Optional
from pathlib import Path

from models.chunk import TableChunk, TableChunkMetadata, ChunkType, generate_chunk_id
from models.document import MultiModalDocument
from config import TABLE_SPANNING_CONFIG


def generate_table_id(doc_id: str, table_index: int) -> str:
    """生成表格ID

    格式：{doc_id}_table_{table_index}
    table_index：文档内表格序号，从0开始
    """
    return f"{doc_id}_table_{table_index}"


class TableParser:
    """表格解析器

    负责从PDF/Word文档中提取表格结构。
    """

    def __init__(self):
        self.config = TABLE_SPANNING_CONFIG

    def parse(self, doc: MultiModalDocument) -> list[TableChunk]:
        """解析表格内容

        Args:
            doc: 多模态文档

        Returns:
            TableChunk列表
        """
        ext = Path(doc.name).suffix.lower()

        if ext == '.pdf':
            return self._parse_from_pdf(doc)
        elif ext in ['.docx', '.doc']:
            return self._parse_from_docx(doc)
        else:
            return []

    def _parse_from_pdf(self, doc: MultiModalDocument) -> list[TableChunk]:
        """从PDF提取表格

        使用pdfplumber保持表格结构
        """
        try:
            import pdfplumber
            from io import BytesIO

            chunks = []
            table_index = 0

            with pdfplumber.open(BytesIO(doc.raw_content)) as pdf:
                for page_num, page in enumerate(pdf.pages, 1):
                    tables = page.extract_tables()

                    for table_data in tables:
                        if not table_data:
                            continue

                        # 解析表格
                        header_row = table_data[0] if table_data else []
                        data_rows = table_data[1:] if len(table_data) > 1 else []

                        # 处理合并单元格（用空字符串填充）
                        header_row = self._normalize_row(header_row)
                        data_rows = [self._normalize_row(row) for row in data_rows]

                        # 构建TableChunk
                        table_id = generate_table_id(doc.doc_id, table_index)
                        metadata = TableChunkMetadata(
                            page_number=page_num,
                            section_path="",
                            table_id=table_id,
                            row_count=len(data_rows) + 1,
                            column_count=len(header_row),
                            has_merged_cells=self._has_merged_cells(table_data)
                        )

                        # 计算content
                        header_content = " | ".join(header_row)
                        rows_content = [" | ".join(row) for row in data_rows]
                        sep = "\n"
                        content = f"{header_content}{sep}{sep.join(rows_content)}"

                        chunk = TableChunk(
                            chunk_id=generate_chunk_id(doc.doc_id, ChunkType.TABLE, table_index),
                            doc_id=doc.doc_id,
                            content=content,
                            metadata=metadata,
                            header_row=header_row,
                            data_rows=data_rows,
                            content_hash=TableChunk.compute_content_hash(content),
                            token_count=0
                        )
                        chunks.append(chunk)
                        table_index += 1

            return chunks

        except ImportError:
            return []

    def _parse_from_docx(self, doc: MultiModalDocument) -> list[TableChunk]:
        """从Word文档提取表格

        使用python-docx
        """
        try:
            from docx import Document
            from io import BytesIO

            chunks = []
            table_index = 0

            doc_obj = Document(BytesIO(doc.raw_content))

            for table in doc_obj.tables:
                rows = []
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    rows.append(cells)

                if not rows:
                    continue

                header_row = rows[0]
                data_rows = rows[1:]

                # 构建TableChunk
                table_id = generate_table_id(doc.doc_id, table_index)
                metadata = TableChunkMetadata(
                    page_number=1,
                    section_path="",
                    table_id=table_id,
                    row_count=len(data_rows) + 1,
                    column_count=len(header_row),
                    has_merged_cells=False
                )

                header_content = " | ".join(header_row)
                rows_content = [" | ".join(row) for row in data_rows]
                sep = "\n"
                content = f"{header_content}{sep}{sep.join(rows_content)}"

                chunk = TableChunk(
                    chunk_id=generate_chunk_id(doc.doc_id, ChunkType.TABLE, table_index),
                    doc_id=doc.doc_id,
                    content=content,
                    metadata=metadata,
                    header_row=header_row,
                    data_rows=data_rows,
                    content_hash=TableChunk.compute_content_hash(content),
                    token_count=0
                )
                chunks.append(chunk)
                table_index += 1

            return chunks

        except ImportError:
            return []

    def _normalize_row(self, row: list) -> list[str]:
        """标准化行数据，处理合并单元格"""
        return [cell if cell else "" for cell in row]

    def _has_merged_cells(self, table_data: list) -> bool:
        """检测是否有合并单元格"""
        if not table_data:
            return False

        row_lens = set(len(row) for row in table_data)
        return len(row_lens) > 1

    def extract_tables_from_docx(doc_path: str, doc_id: str) -> list[TableChunk]:
        """从Word文档提取表格（独立函数）"""
        parser = TableParser()
        try:
            from docx import Document

            tables = []
            doc = Document(doc_path)

            for idx, table in enumerate(doc.tables):
                rows = []
                for row in table.rows:
                    cells = [cell.text.strip() for cell in row.cells]
                    rows.append(cells)

                if rows:
                    header_row = rows[0]
                    data_rows = rows[1:]

                    table_chunk = TableChunk(
                        chunk_id=generate_chunk_id(doc_id, ChunkType.TABLE, idx),
                        doc_id=doc_id,
                        content="",
                        metadata=TableChunkMetadata(
                            page_number=1,
                            section_path="",
                            table_id=generate_table_id(doc_id, idx),
                            row_count=len(data_rows) + 1,
                            column_count=len(header_row)
                        ),
                        header_row=header_row,
                        data_rows=data_rows
                    )
                    tables.append(table_chunk)

            return tables
        except ImportError:
            return []