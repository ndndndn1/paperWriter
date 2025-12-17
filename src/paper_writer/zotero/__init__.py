"""Zotero 연동 모듈

Zotero 7 및 관련 플러그인과 연동합니다:
- Zotero Web API (pyzotero)
- Better BibTeX 호환 키 생성
- Zotero MCP 연동 지원
"""

from paper_writer.zotero.client import ZoteroClient
from paper_writer.zotero.sync import ZoteroSync
from paper_writer.zotero.collections import CollectionManager

__all__ = [
    "ZoteroClient",
    "ZoteroSync",
    "CollectionManager",
]
