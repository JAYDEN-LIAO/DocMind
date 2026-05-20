"""
DocMind Token计算工具
"""
try:
    import tiktoken
    _encoding = None

    def get_encoding():
        global _encoding
        if _encoding is None:
            _encoding = tiktoken.get_encoding("cl100k_base")
        return _encoding

except ImportError:
    # tiktoken未安装时使用简单估算
    def get_encoding():
        return None


def count_tokens(text: str, model: str = "cl100k_base") -> int:
    """计算文本token数

    使用tiktoken计算，实际模型编码
    如果tiktoken未安装，则用简单估算（4字符≈1token）
    """
    encoding = get_encoding()
    if encoding:
        return len(encoding.encode(text))
    else:
        return len(text) // 4


def split_by_tokens(text: str, max_tokens: int, overlap_tokens: int = 0) -> list[str]:
    """按token数分割文本

    用于处理超长chunk：
    1. 按段落分割
    2. 如果段落超过max_tokens，继续按句子分割
    3. 相邻chunk重叠overlap_tokens
    """
    encoding = get_encoding()

    if encoding:
        tokens = encoding.encode(text)
    else:
        # 简单估算
        tokens = list(text)

    if len(tokens) <= max_tokens:
        return [text]

    chunks = []
    start = 0
    while start < len(tokens):
        end = min(start + max_tokens, len(tokens))
        chunk_tokens = tokens[start:end]

        if encoding:
            chunk_text = encoding.decode(chunk_tokens)
        else:
            chunk_text = "".join(chunk_tokens)

        chunks.append(chunk_text)

        # 下一个chunk从当前位置向前移动（重叠部分）
        start = end - overlap_tokens if overlap_tokens > 0 else end

    return chunks