"""
Paper Writer - 학술 논문 작성 및 인용 관리 도구

주요 기능:
- 주제 기반 논문 검색 (Semantic Scholar, CrossRef, OpenAlex)
- 인용 스타일 포맷팅 (APA, MLA, Chicago, IEEE 등)
- Zotero 서지 관리 연동
- 논문 관계 시각화 (주장/반박/보완)
"""

__version__ = "0.1.0"
__author__ = "Paper Writer Team"

from paper_writer.search.paper_search import PaperSearcher
from paper_writer.citation.formatter import CitationFormatter
from paper_writer.citation.styles import CitationStyle
from paper_writer.zotero.client import ZoteroClient
from paper_writer.visualization.relationship import RelationshipVisualizer

__all__ = [
    "PaperSearcher",
    "CitationFormatter",
    "CitationStyle",
    "ZoteroClient",
    "RelationshipVisualizer",
]
