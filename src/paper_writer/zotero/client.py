"""Zotero API 클라이언트

Zotero Web API를 통해 라이브러리와 상호작용합니다.
pyzotero 라이브러리를 사용하며, Zotero 7과 호환됩니다.

API 키 발급: https://www.zotero.org/settings/keys
"""

from typing import Optional, Any
import json

try:
    from pyzotero import zotero
    PYZOTERO_AVAILABLE = True
except ImportError:
    PYZOTERO_AVAILABLE = False

from paper_writer.models import Paper, Author, Bibliography


class ZoteroClient:
    """Zotero Web API 클라이언트"""

    def __init__(
        self,
        library_id: str,
        library_type: str = "user",
        api_key: Optional[str] = None
    ):
        """
        Args:
            library_id: Zotero 라이브러리 ID
            library_type: "user" 또는 "group"
            api_key: Zotero API 키
        """
        if not PYZOTERO_AVAILABLE:
            raise ImportError("pyzotero 패키지가 필요합니다. pip install pyzotero")

        self.library_id = library_id
        self.library_type = library_type
        self.api_key = api_key

        self.zot = zotero.Zotero(library_id, library_type, api_key)

    def search(self, query: str, limit: int = 25) -> list[Paper]:
        """
        Zotero 라이브러리에서 검색

        Args:
            query: 검색어
            limit: 최대 결과 수

        Returns:
            검색된 논문 목록
        """
        items = self.zot.items(q=query, limit=limit, itemType="journalArticle || conferencePaper || preprint")

        papers = []
        for item in items:
            paper = self._item_to_paper(item)
            if paper:
                papers.append(paper)

        return papers

    def get_all_items(self, limit: int = 100) -> list[Paper]:
        """
        라이브러리의 모든 아이템 조회

        Args:
            limit: 최대 결과 수

        Returns:
            논문 목록
        """
        items = self.zot.items(limit=limit, itemType="journalArticle || conferencePaper || preprint")

        papers = []
        for item in items:
            paper = self._item_to_paper(item)
            if paper:
                papers.append(paper)

        return papers

    def get_by_key(self, key: str) -> Optional[Paper]:
        """
        Zotero 키로 아이템 조회

        Args:
            key: Zotero 아이템 키

        Returns:
            논문 또는 None
        """
        try:
            item = self.zot.item(key)
            return self._item_to_paper(item)
        except Exception:
            return None

    def add_paper(self, paper: Paper, collection_key: Optional[str] = None) -> Optional[str]:
        """
        논문을 Zotero에 추가

        Args:
            paper: 추가할 논문
            collection_key: 컬렉션 키 (선택)

        Returns:
            생성된 Zotero 아이템 키 또는 None
        """
        template = self.zot.item_template("journalArticle")

        # 기본 정보 설정
        template["title"] = paper.title
        template["date"] = str(paper.year) if paper.year else ""
        template["DOI"] = paper.doi or ""
        template["url"] = paper.url or ""
        template["abstractNote"] = paper.abstract or ""
        template["publicationTitle"] = paper.journal or ""
        template["volume"] = paper.volume or ""
        template["issue"] = paper.issue or ""
        template["pages"] = paper.pages or ""

        # 저자 설정
        creators = []
        for author in paper.authors:
            creators.append({
                "creatorType": "author",
                "firstName": author.given_name,
                "lastName": author.family_name
            })
        template["creators"] = creators

        # 컬렉션 설정
        if collection_key:
            template["collections"] = [collection_key]

        try:
            response = self.zot.create_items([template])
            if response and "successful" in response:
                success = response["successful"]
                if success:
                    return list(success.values())[0]["key"]
        except Exception as e:
            print(f"[Zotero] 아이템 추가 오류: {e}")

        return None

    def add_papers(self, papers: list[Paper], collection_key: Optional[str] = None) -> list[str]:
        """
        여러 논문을 Zotero에 추가

        Args:
            papers: 추가할 논문 목록
            collection_key: 컬렉션 키 (선택)

        Returns:
            생성된 Zotero 아이템 키 목록
        """
        templates = []

        for paper in papers:
            template = self.zot.item_template("journalArticle")
            template["title"] = paper.title
            template["date"] = str(paper.year) if paper.year else ""
            template["DOI"] = paper.doi or ""
            template["url"] = paper.url or ""
            template["abstractNote"] = paper.abstract or ""
            template["publicationTitle"] = paper.journal or ""
            template["volume"] = paper.volume or ""
            template["issue"] = paper.issue or ""
            template["pages"] = paper.pages or ""

            creators = []
            for author in paper.authors:
                creators.append({
                    "creatorType": "author",
                    "firstName": author.given_name,
                    "lastName": author.family_name
                })
            template["creators"] = creators

            if collection_key:
                template["collections"] = [collection_key]

            templates.append(template)

        keys = []
        try:
            # Zotero API는 한 번에 최대 50개
            for i in range(0, len(templates), 50):
                batch = templates[i:i + 50]
                response = self.zot.create_items(batch)
                if response and "successful" in response:
                    for item in response["successful"].values():
                        keys.append(item["key"])
        except Exception as e:
            print(f"[Zotero] 아이템 일괄 추가 오류: {e}")

        return keys

    def update_paper(self, zotero_key: str, paper: Paper) -> bool:
        """
        Zotero 아이템 업데이트

        Args:
            zotero_key: Zotero 아이템 키
            paper: 업데이트할 논문 정보

        Returns:
            성공 여부
        """
        try:
            item = self.zot.item(zotero_key)
            data = item["data"]

            data["title"] = paper.title
            data["date"] = str(paper.year) if paper.year else ""
            data["DOI"] = paper.doi or ""
            data["url"] = paper.url or ""
            data["abstractNote"] = paper.abstract or ""
            data["publicationTitle"] = paper.journal or ""
            data["volume"] = paper.volume or ""
            data["issue"] = paper.issue or ""
            data["pages"] = paper.pages or ""

            creators = []
            for author in paper.authors:
                creators.append({
                    "creatorType": "author",
                    "firstName": author.given_name,
                    "lastName": author.family_name
                })
            data["creators"] = creators

            self.zot.update_item(data)
            return True

        except Exception as e:
            print(f"[Zotero] 아이템 업데이트 오류: {e}")
            return False

    def delete_item(self, zotero_key: str) -> bool:
        """
        Zotero 아이템 삭제

        Args:
            zotero_key: Zotero 아이템 키

        Returns:
            성공 여부
        """
        try:
            item = self.zot.item(zotero_key)
            self.zot.delete_item(item)
            return True
        except Exception as e:
            print(f"[Zotero] 아이템 삭제 오류: {e}")
            return False

    def get_collections(self) -> list[dict]:
        """
        모든 컬렉션 조회

        Returns:
            컬렉션 목록 [{"key": ..., "name": ..., "parent": ...}]
        """
        collections = self.zot.collections()
        return [
            {
                "key": c["key"],
                "name": c["data"]["name"],
                "parent": c["data"].get("parentCollection", False)
            }
            for c in collections
        ]

    def create_collection(self, name: str, parent_key: Optional[str] = None) -> Optional[str]:
        """
        새 컬렉션 생성

        Args:
            name: 컬렉션 이름
            parent_key: 부모 컬렉션 키 (선택)

        Returns:
            생성된 컬렉션 키 또는 None
        """
        try:
            data = {"name": name}
            if parent_key:
                data["parentCollection"] = parent_key

            response = self.zot.create_collections([data])
            if response and "successful" in response:
                success = response["successful"]
                if success:
                    return list(success.values())[0]["key"]
        except Exception as e:
            print(f"[Zotero] 컬렉션 생성 오류: {e}")

        return None

    def get_collection_items(self, collection_key: str, limit: int = 100) -> list[Paper]:
        """
        컬렉션의 아이템 조회

        Args:
            collection_key: 컬렉션 키
            limit: 최대 결과 수

        Returns:
            논문 목록
        """
        items = self.zot.collection_items(collection_key, limit=limit)

        papers = []
        for item in items:
            paper = self._item_to_paper(item)
            if paper:
                papers.append(paper)

        return papers

    def _item_to_paper(self, item: dict) -> Optional[Paper]:
        """Zotero 아이템을 Paper 객체로 변환"""
        data = item.get("data", {})

        if data.get("itemType") not in ["journalArticle", "conferencePaper", "preprint", "book", "bookSection"]:
            return None

        # 저자 파싱
        authors = []
        for creator in data.get("creators", []):
            if creator.get("creatorType") == "author":
                authors.append(Author(
                    family_name=creator.get("lastName", ""),
                    given_name=creator.get("firstName", "")
                ))

        # 연도 추출
        date_str = data.get("date", "")
        year = 0
        if date_str:
            # 다양한 형식 처리 (2023, 2023-01-15, January 2023 등)
            import re
            year_match = re.search(r"\d{4}", date_str)
            if year_match:
                year = int(year_match.group())

        return Paper(
            title=data.get("title", ""),
            authors=authors,
            year=year,
            doi=data.get("DOI"),
            abstract=data.get("abstractNote"),
            journal=data.get("publicationTitle"),
            volume=data.get("volume"),
            issue=data.get("issue"),
            pages=data.get("pages"),
            publisher=data.get("publisher"),
            url=data.get("url"),
            zotero_key=item.get("key"),
        )

    def export_bibtex(self, collection_key: Optional[str] = None, limit: int = 100) -> str:
        """
        BibTeX 형식으로 내보내기

        Args:
            collection_key: 컬렉션 키 (None이면 전체 라이브러리)
            limit: 최대 결과 수

        Returns:
            BibTeX 문자열
        """
        if collection_key:
            items = self.zot.collection_items(collection_key, limit=limit, format="bibtex")
        else:
            items = self.zot.items(limit=limit, format="bibtex")

        return items

    def find_by_doi(self, doi: str) -> Optional[Paper]:
        """
        DOI로 라이브러리에서 논문 검색

        Args:
            doi: DOI

        Returns:
            찾은 논문 또는 None
        """
        items = self.zot.items(q=doi, qmode="everything", limit=5)

        for item in items:
            data = item.get("data", {})
            if data.get("DOI", "").lower() == doi.lower():
                return self._item_to_paper(item)

        return None

    def check_duplicates(self, paper: Paper) -> list[Paper]:
        """
        라이브러리에서 중복 확인

        Args:
            paper: 확인할 논문

        Returns:
            유사한 논문 목록
        """
        duplicates = []

        # DOI로 검색
        if paper.doi:
            existing = self.find_by_doi(paper.doi)
            if existing:
                duplicates.append(existing)
                return duplicates

        # 제목으로 검색
        title_words = paper.title.split()[:5]
        query = " ".join(title_words)
        results = self.search(query, limit=10)

        for result in results:
            if result.title.lower() == paper.title.lower():
                duplicates.append(result)

        return duplicates
