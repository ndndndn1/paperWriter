"""Zotero 동기화 모듈

Paper Writer의 참고문헌과 Zotero 라이브러리를 동기화합니다.
"""

from typing import Optional
from dataclasses import dataclass

from paper_writer.models import Paper, Bibliography
from paper_writer.zotero.client import ZoteroClient


@dataclass
class SyncResult:
    """동기화 결과"""
    added: list[Paper]
    updated: list[Paper]
    skipped: list[Paper]
    errors: list[tuple[Paper, str]]


class ZoteroSync:
    """Zotero 동기화 관리자"""

    def __init__(self, client: ZoteroClient):
        """
        Args:
            client: Zotero 클라이언트
        """
        self.client = client

    def sync_bibliography(
        self,
        bibliography: Bibliography,
        collection_name: Optional[str] = None,
        skip_duplicates: bool = True
    ) -> SyncResult:
        """
        참고문헌을 Zotero로 동기화

        Args:
            bibliography: 동기화할 참고문헌
            collection_name: 컬렉션 이름 (없으면 생성)
            skip_duplicates: 중복 건너뛰기

        Returns:
            동기화 결과
        """
        result = SyncResult(added=[], updated=[], skipped=[], errors=[])

        # 컬렉션 처리
        collection_key = None
        if collection_name:
            collections = self.client.get_collections()
            for col in collections:
                if col["name"] == collection_name:
                    collection_key = col["key"]
                    break

            if not collection_key:
                collection_key = self.client.create_collection(collection_name)
                if not collection_key:
                    print(f"[Sync] 컬렉션 '{collection_name}' 생성 실패")

        # 논문별 동기화
        for citation in bibliography.citations:
            paper = citation.paper

            try:
                # 중복 확인
                if skip_duplicates:
                    duplicates = self.client.check_duplicates(paper)
                    if duplicates:
                        # 이미 존재하면 Zotero 키 업데이트
                        paper.zotero_key = duplicates[0].zotero_key
                        result.skipped.append(paper)
                        continue

                # Zotero에 추가
                if paper.zotero_key:
                    # 이미 키가 있으면 업데이트
                    success = self.client.update_paper(paper.zotero_key, paper)
                    if success:
                        result.updated.append(paper)
                    else:
                        result.errors.append((paper, "업데이트 실패"))
                else:
                    # 새로 추가
                    key = self.client.add_paper(paper, collection_key)
                    if key:
                        paper.zotero_key = key
                        result.added.append(paper)
                    else:
                        result.errors.append((paper, "추가 실패"))

            except Exception as e:
                result.errors.append((paper, str(e)))

        return result

    def import_from_zotero(
        self,
        collection_key: Optional[str] = None,
        query: Optional[str] = None,
        limit: int = 100
    ) -> list[Paper]:
        """
        Zotero에서 논문 가져오기

        Args:
            collection_key: 컬렉션 키 (None이면 전체)
            query: 검색 쿼리
            limit: 최대 결과 수

        Returns:
            가져온 논문 목록
        """
        if collection_key:
            return self.client.get_collection_items(collection_key, limit)
        elif query:
            return self.client.search(query, limit)
        else:
            return self.client.get_all_items(limit)

    def find_missing_in_zotero(self, bibliography: Bibliography) -> list[Paper]:
        """
        Zotero에 없는 논문 찾기

        Args:
            bibliography: 확인할 참고문헌

        Returns:
            Zotero에 없는 논문 목록
        """
        missing = []

        for citation in bibliography.citations:
            paper = citation.paper

            # Zotero 키가 있으면 확인
            if paper.zotero_key:
                existing = self.client.get_by_key(paper.zotero_key)
                if not existing:
                    missing.append(paper)
            else:
                # DOI 또는 제목으로 검색
                duplicates = self.client.check_duplicates(paper)
                if not duplicates:
                    missing.append(paper)

        return missing

    def export_collection_bibtex(
        self,
        collection_key: Optional[str] = None,
        output_path: Optional[str] = None
    ) -> str:
        """
        컬렉션을 BibTeX로 내보내기

        Args:
            collection_key: 컬렉션 키
            output_path: 출력 파일 경로 (선택)

        Returns:
            BibTeX 문자열
        """
        bibtex = self.client.export_bibtex(collection_key)

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(bibtex)

        return bibtex
