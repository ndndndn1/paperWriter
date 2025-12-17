"""Zotero 컬렉션 관리

프로젝트별 컬렉션 구조를 관리합니다.
"""

from typing import Optional
from dataclasses import dataclass

from paper_writer.zotero.client import ZoteroClient


@dataclass
class CollectionInfo:
    """컬렉션 정보"""
    key: str
    name: str
    parent_key: Optional[str]
    item_count: int = 0


class CollectionManager:
    """컬렉션 관리자"""

    def __init__(self, client: ZoteroClient):
        """
        Args:
            client: Zotero 클라이언트
        """
        self.client = client
        self._collections_cache: dict[str, CollectionInfo] = {}

    def refresh(self):
        """컬렉션 캐시 새로고침"""
        self._collections_cache.clear()
        collections = self.client.get_collections()

        for col in collections:
            self._collections_cache[col["key"]] = CollectionInfo(
                key=col["key"],
                name=col["name"],
                parent_key=col["parent"] if col["parent"] else None
            )

    def get_all(self) -> list[CollectionInfo]:
        """모든 컬렉션 조회"""
        if not self._collections_cache:
            self.refresh()
        return list(self._collections_cache.values())

    def get_by_name(self, name: str) -> Optional[CollectionInfo]:
        """이름으로 컬렉션 조회"""
        if not self._collections_cache:
            self.refresh()

        for col in self._collections_cache.values():
            if col.name == name:
                return col
        return None

    def get_by_key(self, key: str) -> Optional[CollectionInfo]:
        """키로 컬렉션 조회"""
        if not self._collections_cache:
            self.refresh()
        return self._collections_cache.get(key)

    def create(self, name: str, parent_name: Optional[str] = None) -> Optional[CollectionInfo]:
        """
        컬렉션 생성

        Args:
            name: 컬렉션 이름
            parent_name: 부모 컬렉션 이름 (선택)

        Returns:
            생성된 컬렉션 또는 None
        """
        parent_key = None
        if parent_name:
            parent = self.get_by_name(parent_name)
            if parent:
                parent_key = parent.key

        key = self.client.create_collection(name, parent_key)
        if key:
            col = CollectionInfo(key=key, name=name, parent_key=parent_key)
            self._collections_cache[key] = col
            return col

        return None

    def get_or_create(self, name: str, parent_name: Optional[str] = None) -> Optional[CollectionInfo]:
        """
        컬렉션 조회 또는 생성

        Args:
            name: 컬렉션 이름
            parent_name: 부모 컬렉션 이름 (선택)

        Returns:
            컬렉션 또는 None
        """
        existing = self.get_by_name(name)
        if existing:
            return existing

        return self.create(name, parent_name)

    def create_project_structure(self, project_name: str) -> dict[str, CollectionInfo]:
        """
        프로젝트용 컬렉션 구조 생성

        구조:
        - {project_name}/
          - References/
          - Supporting/
          - Contradicting/
          - Related/

        Args:
            project_name: 프로젝트 이름

        Returns:
            생성된 컬렉션 딕셔너리
        """
        collections = {}

        # 메인 프로젝트 컬렉션
        main = self.get_or_create(project_name)
        if main:
            collections["main"] = main

            # 하위 컬렉션들
            subcollections = ["References", "Supporting", "Contradicting", "Related"]
            for sub_name in subcollections:
                sub = self.get_or_create(sub_name, project_name)
                if sub:
                    collections[sub_name.lower()] = sub

        return collections

    def get_hierarchy(self) -> dict[str, list[CollectionInfo]]:
        """
        컬렉션 계층 구조 조회

        Returns:
            {parent_key: [children]} 형태의 딕셔너리
        """
        if not self._collections_cache:
            self.refresh()

        hierarchy: dict[str, list[CollectionInfo]] = {"root": []}

        for col in self._collections_cache.values():
            if col.parent_key:
                if col.parent_key not in hierarchy:
                    hierarchy[col.parent_key] = []
                hierarchy[col.parent_key].append(col)
            else:
                hierarchy["root"].append(col)

        return hierarchy

    def print_tree(self, indent: int = 0, parent_key: Optional[str] = None):
        """컬렉션 트리 출력"""
        hierarchy = self.get_hierarchy()

        if parent_key is None:
            collections = hierarchy.get("root", [])
        else:
            collections = hierarchy.get(parent_key, [])

        for col in sorted(collections, key=lambda c: c.name):
            print("  " * indent + f"📁 {col.name} ({col.key})")
            self.print_tree(indent + 1, col.key)
