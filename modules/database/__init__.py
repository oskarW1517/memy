"""
SQLite metadata store + native vector search (sqlite-vec / sqlite-vss).

Block 1 — see README § Database & vectors.
"""

from modules.database.connection import Database, get_database
from modules.database.pipeline import PipelineStage
from modules.database.vector_extension import VectorBackendKind

__all__ = [
    "Database",
    "PipelineStage",
    "VectorBackendKind",
    "get_database",
]
