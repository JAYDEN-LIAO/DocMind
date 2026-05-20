"""
DocMind 数据模型
"""
from .chunk import Chunk, TextChunk, TableChunk, ChartChunk, ChunkType, TextChunkMetadata, TableChunkMetadata, ChartChunkMetadata, generate_chunk_id
from .document import Document, DocumentMetadata, MultiModalDocument
from .version import VersionInfo, DiffResult, ChangeResult, ChunkVersion
from .query import QueryRequest, QueryResponse, Answer, ConfidenceScore, Citation, SubQuestion, ReasoningStep, ReasoningChain
from .error import ErrorResponse, ErrorDetail, ErrorCodes

__all__ = [
    # chunk
    "Chunk", "TextChunk", "TableChunk", "ChartChunk", "ChunkType",
    "TextChunkMetadata", "TableChunkMetadata", "ChartChunkMetadata",
    "generate_chunk_id",
    # document
    "Document", "DocumentMetadata", "MultiModalDocument",
    # version
    "VersionInfo", "DiffResult", "ChangeResult", "ChunkVersion",
    # query
    "QueryRequest", "QueryResponse", "Answer", "ConfidenceScore", "Citation",
    "SubQuestion", "ReasoningStep", "ReasoningChain",
    # error
    "ErrorResponse", "ErrorDetail", "ErrorCodes"
]