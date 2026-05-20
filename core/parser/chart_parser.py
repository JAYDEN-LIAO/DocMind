"""
DocMind 图表解析器
"""
from typing import Optional
from pathlib import Path
import hashlib

from models.chunk import ChartChunk, ChartChunkMetadata, ChunkType, generate_chunk_id
from models.document import MultiModalDocument
from config import CHART_ANALYSIS_PROMPT, CHART_ANALYSIS_CONFIG


def generate_chart_id(doc_id: str, chart_index: int) -> str:
    """生成图表ID

    格式：{doc_id}_chart_{chart_index}
    chart_index：文档内图表序号，从0开始
    """
    return f"{doc_id}_chart_{chart_index}"


def infer_chart_type(image_data: dict) -> str:
    """识别图表类型

    方法：
    1. 先用简单规则判断（图像宽高比、尺寸）
    2. 结合Qwen-VL的识别结果

    返回：line/bar/pie/scatter/other
    """
    width = image_data.get("width", 0)
    height = image_data.get("height", 0)
    ratio = width / height if height > 0 else 1

    if 0.8 <= ratio <= 1.2:
        return "pie"
    elif ratio > 1.5:
        return "bar"
    else:
        return "line"


class ChartParser:
    """图表解析器

    负责从PDF中提取图表图像，并调用Qwen-VL进行语义描述。
    """

    def __init__(self):
        self.prompt = CHART_ANALYSIS_PROMPT
        self.config = CHART_ANALYSIS_CONFIG

    def parse(self, doc: MultiModalDocument) -> list[ChartChunk]:
        """解析图表内容

        Args:
            doc: 多模态文档

        Returns:
            ChartChunk列表
        """
        ext = Path(doc.name).suffix.lower()

        if ext == '.pdf':
            return self._parse_from_pdf(doc)
        else:
            # Word文档暂不支持图表提取
            return []

    def _parse_from_pdf(self, doc: MultiModalDocument) -> list[ChartChunk]:
        """从PDF提取图表

        使用PyMuPDF (fitz)：
        1. 遍历每页
        2. 获取页面上所有图像
        3. 提取图像块（block）信息
        4. 判断是否为图表（非照片/截图）
        """
        try:
            import fitz  # PyMuPDF
            from io import BytesIO

            chunks = []
            chart_index = 0

            pdf_doc = fitz.open(BytesIO(doc.raw_content))

            for page_num, page in enumerate(pdf_doc, 1):
                image_list = page.get_images(full=True)

                for img_index, img in enumerate(image_list):
                    xref = img[0]
                    base_image = pdf_doc.extract_image(xref)

                    # 判断是否为图表
                    if not self._is_chart_image(base_image):
                        continue

                    # 保存图像
                    image_bytes = base_image["image"]
                    ext = base_image["ext"]
                    width = base_image["width"]
                    height = base_image["height"]

                    # 生成chart_id和路径
                    chart_id = generate_chart_id(doc.doc_id, chart_index)
                    image_path = self._save_chart_image(doc.doc_id, chart_id, image_bytes, ext)

                    # 推断图表类型
                    chart_type = infer_chart_type(base_image)

                    # 构建ChartChunk
                    metadata = ChartChunkMetadata(
                        page_number=page_num,
                        section_path="",
                        chart_id=chart_id,
                        raw_image_path=image_path,
                        chart_type=chart_type,
                        llm_description=""  # 后续由LLM填充
                    )

                    # content使用图像路径作为描述
                    content = f"[Chart {chart_index + 1}] {chart_type} chart on page {page_num}"

                    chunk = ChartChunk(
                        chunk_id=generate_chunk_id(doc.doc_id, ChunkType.CHART, chart_index),
                        doc_id=doc.doc_id,
                        content=content,
                        metadata=metadata,
                        content_hash=ChartChunk.compute_content_hash(content),
                        token_count=0
                    )
                    chunks.append(chunk)
                    chart_index += 1

            pdf_doc.close()
            return chunks

        except ImportError:
            return []

    def _is_chart_image(self, image_data: dict) -> bool:
        """判断是否为图表图像（非照片）

        启发式规则：
        - 宽高比：常见图表比例(4:3, 16:9, 1:1)更可能是图表
        - 图像尺寸：太小(<100px)或太大(>4000px)不太可能是图表
        - 文件类型：PNG/SVG更可能是图表，JPEG更可能是照片
        """
        width = image_data.get("width", 0)
        height = image_data.get("height", 0)
        ext = image_data.get("ext", "").lower()

        # 尺寸检查
        if width < 100 or height < 100:
            return False
        if width > 4000 or height > 4000:
            return False

        # 宽高比检查
        if height > 0:
            ratio = width / height
            common_ratios = [4/3, 16/9, 1/1, 3/4, 9/16]
            for r in common_ratios:
                if abs(ratio - r) < 0.1:
                    return True

        return False

    def _save_chart_image(self, doc_id: str, chart_id: str, image_bytes: bytes, ext: str) -> str:
        """保存图表图像到本地

        返回图像路径
        """
        from config import CHART_STORAGE_TEMPLATE
        import os

        path = CHART_STORAGE_TEMPLATE.format(doc_id=doc_id, chunk_id=chart_id, ext=ext)

        # 确保目录存在
        os.makedirs(os.path.dirname(path), exist_ok=True)

        with open(path, 'wb') as f:
            f.write(image_bytes)

        return path

    def analyze_chart_with_llm(self, chart_chunk: ChartChunk, image_path: str) -> str:
        """使用LLM分析图表

        调用Qwen-VL获取图表的语义描述

        Args:
            chart_chunk: 图表chunk
            image_path: 图像路径

        Returns:
            图表的LLM描述
        """
        try:
            from openai import OpenAI
            import base64

            # 读取图像
            with open(image_path, 'rb') as f:
                image_data = base64.b64encode(f.read()).decode('utf-8')

            # 调用Qwen-VL
            client = OpenAI(
                api_key=os.getenv("QWEN_API_KEY"),
                base_url=os.getenv("QWEN_API_BASEURL", "https://dashscope.aliyuncs.com/api/v1")
            )

            response = client.chat.completions.create(
                model="qwen-vl-max",
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": "text", "text": self.prompt},
                            {
                                "type": "image_url",
                                "image_url": {"url": f"data:image/png;base64,{image_data}"}
                            }
                        ]
                    }
                ],
                temperature=self.config["temperature"],
                max_tokens=self.config["max_tokens"]
            )

            return response.choices[0].message.content

        except Exception as e:
            return f"Chart analysis failed: {str(e)}"


def extract_images_from_pdf(pdf_path: str, doc_id: str) -> list[dict]:
    """从PDF提取图像（独立函数）"""
    parser = ChartParser()
    return parser._extract_from_pdf(doc_id, pdf_path)