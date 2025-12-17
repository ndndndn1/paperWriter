"""CrossRef API 클라이언트

CrossRef는 DOI 기반 학술 메타데이터를 제공합니다.
- API 문서: https://api.crossref.org/swagger-ui/index.html
- Polite Pool: User-Agent에 이메일 포함 시 우선 처리
"""

import time
from typing import Optional

import httpx

from paper_writer.models import Author, Paper
from paper_writer.search.base import BaseSearchClient


class CrossRefClient(BaseSearchClient):
    """CrossRef API 클라이언트"""

    BASE_URL = "https://api.crossref.org"

    def __init__(self, email: Optional[str] = None):
        """
        Args:
            email: Polite Pool 사용을 위한 이메일 (선택사항, 권장)
        """
        self.email = email
        self.client = httpx.Client(timeout=30.0)
        self._last_request_time = 0
        self._min_interval = 0.5

    def _rate_limit(self):
        """Rate limiting 처리"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def _get_headers(self) -> dict:
        """API 헤더 생성"""
        headers = {"Accept": "application/json"}
        if self.email:
            headers["User-Agent"] = f"PaperWriter/0.1 (mailto:{self.email})"
        return headers

    def _parse_paper(self, data: dict) -> Optional[Paper]:
        """API 응답을 Paper 객체로 변환"""
        if not data or not data.get("title"):
            return None

        # 제목 추출 (리스트로 올 수 있음)
        title = data.get("title", [""])[0] if isinstance(data.get("title"), list) else data.get("title", "")

        # 저자 파싱
        authors = []
        for author_data in data.get("author", []):
            authors.append(Author(
                family_name=author_data.get("family", ""),
                given_name=author_data.get("given", ""),
                orcid=author_data.get("ORCID"),
                affiliation=author_data.get("affiliation", [{}])[0].get("name") if author_data.get("affiliation") else None
            ))

        # 출판 년도 추출
        year = 0
        published = data.get("published") or data.get("published-print") or data.get("published-online")
        if published and published.get("date-parts"):
            date_parts = published["date-parts"][0]
            if date_parts:
                year = date_parts[0]

        # 페이지 정보
        pages = data.get("page", "")

        # 저널 정보
        container = data.get("container-title", [])
        journal = container[0] if container else ""

        return Paper(
            title=title,
            authors=authors,
            year=year,
            doi=data.get("DOI"),
            abstract=data.get("abstract"),
            journal=journal,
            volume=data.get("volume"),
            issue=data.get("issue"),
            pages=pages,
            publisher=data.get("publisher"),
            url=data.get("URL"),
            citation_count=data.get("is-referenced-by-count", 0),
            reference_count=data.get("references-count", 0),
        )

    def search(self, query: str, limit: int = 10, year_range: Optional[tuple[int, int]] = None,
               sort: str = "relevance") -> list[Paper]:
        """
        키워드로 논문 검색

        Args:
            query: 검색어
            limit: 최대 결과 수
            year_range: (시작년도, 종료년도) 튜플
            sort: 정렬 방식 (relevance, published, cited)

        Returns:
            검색된 논문 목록
        """
        self._rate_limit()

        params = {
            "query": query,
            "rows": min(limit, 100),
        }

        # 정렬 설정
        if sort == "cited":
            params["sort"] = "is-referenced-by-count"
            params["order"] = "desc"
        elif sort == "published":
            params["sort"] = "published"
            params["order"] = "desc"

        # 년도 필터
        if year_range:
            params["filter"] = f"from-pub-date:{year_range[0]},until-pub-date:{year_range[1]}"

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works",
                params=params,
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("message", {}).get("items", []):
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            return papers

        except httpx.HTTPError as e:
            print(f"[CrossRef] 검색 오류: {e}")
            return []

    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """DOI로 논문 조회"""
        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works/{doi}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()
            return self._parse_paper(data.get("message", {}))

        except httpx.HTTPError as e:
            print(f"[CrossRef] DOI 조회 오류: {e}")
            return None

    def get_references(self, paper: Paper) -> list[Paper]:
        """논문의 참고문헌 목록 조회 (DOI 필요)"""
        if not paper.doi:
            return []

        self._rate_limit()

        # CrossRef는 참고문헌의 DOI만 제공하므로, 각각 조회 필요
        try:
            response = self.client.get(
                f"{self.BASE_URL}/works/{paper.doi}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json().get("message", {})

            refs = data.get("reference", [])
            papers = []

            for ref in refs[:20]:  # 처음 20개만 조회 (rate limit 고려)
                ref_doi = ref.get("DOI")
                if ref_doi:
                    ref_paper = self.get_by_doi(ref_doi)
                    if ref_paper:
                        papers.append(ref_paper)

            return papers

        except httpx.HTTPError as e:
            print(f"[CrossRef] 참고문헌 조회 오류: {e}")
            return []

    def get_citations(self, paper: Paper) -> list[Paper]:
        """논문을 인용한 논문 목록 조회"""
        # CrossRef는 직접적인 인용 조회를 제공하지 않음
        # Semantic Scholar나 OpenCitations 사용 권장
        return []

    def get_journal_articles(self, issn: str, limit: int = 10) -> list[Paper]:
        """특정 저널의 최신 논문 조회"""
        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/journals/{issn}/works",
                params={"rows": limit, "sort": "published", "order": "desc"},
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("message", {}).get("items", []):
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            return papers

        except httpx.HTTPError as e:
            print(f"[CrossRef] 저널 논문 조회 오류: {e}")
            return []

    def __del__(self):
        """클라이언트 종료"""
        self.client.close()
