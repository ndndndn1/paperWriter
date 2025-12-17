"""Semantic Scholar API 클라이언트

Semantic Scholar는 무료 학술 검색 API를 제공합니다.
- API 문서: https://api.semanticscholar.org/
- Rate limit: 100 requests/5분 (API 키 없이)
"""

import time
from typing import Optional

import httpx

from paper_writer.models import Author, Paper
from paper_writer.search.base import BaseSearchClient


class SemanticScholarClient(BaseSearchClient):
    """Semantic Scholar API 클라이언트"""

    BASE_URL = "https://api.semanticscholar.org/graph/v1"
    FIELDS = "paperId,title,authors,year,abstract,venue,publicationVenue,externalIds,citationCount,referenceCount,url"

    def __init__(self, api_key: Optional[str] = None):
        """
        Args:
            api_key: Semantic Scholar API 키 (선택사항, rate limit 증가)
        """
        self.api_key = api_key
        self.client = httpx.Client(timeout=30.0)
        self._last_request_time = 0
        self._min_interval = 0.5  # 초 단위

    def _rate_limit(self):
        """Rate limiting 처리"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def _get_headers(self) -> dict:
        """API 헤더 생성"""
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["x-api-key"] = self.api_key
        return headers

    def _parse_paper(self, data: dict) -> Optional[Paper]:
        """API 응답을 Paper 객체로 변환"""
        if not data or not data.get("title"):
            return None

        # 저자 파싱
        authors = []
        for author_data in data.get("authors", []):
            name = author_data.get("name", "")
            parts = name.rsplit(" ", 1)
            if len(parts) == 2:
                given, family = parts
            else:
                given, family = "", name
            authors.append(Author(
                family_name=family,
                given_name=given,
                orcid=author_data.get("orcid")
            ))

        # 외부 ID 파싱
        external_ids = data.get("externalIds", {}) or {}

        # 저널 정보
        venue = data.get("venue") or ""
        pub_venue = data.get("publicationVenue") or {}

        return Paper(
            title=data.get("title", ""),
            authors=authors,
            year=data.get("year") or 0,
            doi=external_ids.get("DOI"),
            abstract=data.get("abstract"),
            journal=pub_venue.get("name") or venue,
            url=data.get("url"),
            semantic_scholar_id=data.get("paperId"),
            pubmed_id=external_ids.get("PubMed"),
            arxiv_id=external_ids.get("ArXiv"),
            citation_count=data.get("citationCount", 0),
            reference_count=data.get("referenceCount", 0),
        )

    def search(self, query: str, limit: int = 10, year_range: Optional[tuple[int, int]] = None) -> list[Paper]:
        """
        키워드로 논문 검색

        Args:
            query: 검색어
            limit: 최대 결과 수
            year_range: (시작년도, 종료년도) 튜플

        Returns:
            검색된 논문 목록
        """
        self._rate_limit()

        params = {
            "query": query,
            "limit": min(limit, 100),
            "fields": self.FIELDS,
        }

        if year_range:
            params["year"] = f"{year_range[0]}-{year_range[1]}"

        try:
            response = self.client.get(
                f"{self.BASE_URL}/paper/search",
                params=params,
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("data", []):
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            return papers

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] 검색 오류: {e}")
            return []

    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """DOI로 논문 조회"""
        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/paper/DOI:{doi}",
                params={"fields": self.FIELDS},
                headers=self._get_headers()
            )
            response.raise_for_status()
            return self._parse_paper(response.json())

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] DOI 조회 오류: {e}")
            return None

    def get_by_id(self, paper_id: str) -> Optional[Paper]:
        """Semantic Scholar Paper ID로 조회"""
        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/paper/{paper_id}",
                params={"fields": self.FIELDS},
                headers=self._get_headers()
            )
            response.raise_for_status()
            return self._parse_paper(response.json())

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] ID 조회 오류: {e}")
            return None

    def get_references(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문의 참고문헌 목록 조회"""
        if not paper.semantic_scholar_id:
            return []

        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/paper/{paper.semantic_scholar_id}/references",
                params={"fields": f"citedPaper.{self.FIELDS}", "limit": limit},
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("data", []):
                cited = item.get("citedPaper", {})
                p = self._parse_paper(cited)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] 참고문헌 조회 오류: {e}")
            return []

    def get_citations(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문을 인용한 논문 목록 조회"""
        if not paper.semantic_scholar_id:
            return []

        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/paper/{paper.semantic_scholar_id}/citations",
                params={"fields": f"citingPaper.{self.FIELDS}", "limit": limit},
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("data", []):
                citing = item.get("citingPaper", {})
                p = self._parse_paper(citing)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] 인용 논문 조회 오류: {e}")
            return []

    def get_recommendations(self, paper: Paper, limit: int = 10) -> list[Paper]:
        """관련 논문 추천"""
        if not paper.semantic_scholar_id:
            return []

        self._rate_limit()

        try:
            response = self.client.post(
                f"https://api.semanticscholar.org/recommendations/v1/papers/",
                json={"positivePaperIds": [paper.semantic_scholar_id]},
                params={"fields": self.FIELDS, "limit": limit},
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("recommendedPapers", []):
                p = self._parse_paper(item)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[Semantic Scholar] 추천 논문 조회 오류: {e}")
            return []

    def __del__(self):
        """클라이언트 종료"""
        self.client.close()
