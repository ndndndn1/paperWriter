"""OpenAlex API 클라이언트

OpenAlex는 오픈 액세스 학술 메타데이터를 제공합니다.
- API 문서: https://docs.openalex.org/
- 무료, rate limit 관대함
"""

import time
from typing import Optional

import httpx

from paper_writer.models import Author, Paper
from paper_writer.search.base import BaseSearchClient


class OpenAlexClient(BaseSearchClient):
    """OpenAlex API 클라이언트"""

    BASE_URL = "https://api.openalex.org"

    def __init__(self, email: Optional[str] = None):
        """
        Args:
            email: Polite Pool 사용을 위한 이메일 (선택사항, 권장)
        """
        self.email = email
        self.client = httpx.Client(timeout=30.0)
        self._last_request_time = 0
        self._min_interval = 0.1  # OpenAlex는 rate limit이 관대함

    def _rate_limit(self):
        """Rate limiting 처리"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def _get_params(self) -> dict:
        """기본 파라미터"""
        params = {}
        if self.email:
            params["mailto"] = self.email
        return params

    def _parse_paper(self, data: dict) -> Optional[Paper]:
        """API 응답을 Paper 객체로 변환"""
        if not data or not data.get("title"):
            return None

        # 저자 파싱
        authors = []
        for authorship in data.get("authorships", []):
            author_data = authorship.get("author", {})
            name = author_data.get("display_name", "")
            parts = name.rsplit(" ", 1)
            if len(parts) == 2:
                given, family = parts
            else:
                given, family = "", name

            # 소속 정보
            institutions = authorship.get("institutions", [])
            affiliation = institutions[0].get("display_name") if institutions else None

            authors.append(Author(
                family_name=family,
                given_name=given,
                orcid=author_data.get("orcid"),
                affiliation=affiliation
            ))

        # DOI 추출
        doi = data.get("doi", "")
        if doi and doi.startswith("https://doi.org/"):
            doi = doi.replace("https://doi.org/", "")

        # 저널/출처 정보
        primary_location = data.get("primary_location") or {}
        source = primary_location.get("source") or {}
        journal = source.get("display_name", "")

        # OpenAlex ID 추출
        openalex_id = data.get("id", "")
        if openalex_id.startswith("https://openalex.org/"):
            openalex_id = openalex_id.replace("https://openalex.org/", "")

        return Paper(
            title=data.get("title", ""),
            authors=authors,
            year=data.get("publication_year") or 0,
            doi=doi if doi else None,
            abstract=self._reconstruct_abstract(data.get("abstract_inverted_index")),
            journal=journal,
            volume=data.get("biblio", {}).get("volume"),
            issue=data.get("biblio", {}).get("issue"),
            pages=f"{data.get('biblio', {}).get('first_page', '')}-{data.get('biblio', {}).get('last_page', '')}".strip("-"),
            url=data.get("doi") or primary_location.get("landing_page_url"),
            citation_count=data.get("cited_by_count", 0),
            reference_count=len(data.get("referenced_works", [])),
        )

    def _reconstruct_abstract(self, inverted_index: Optional[dict]) -> Optional[str]:
        """역색인에서 초록 복원"""
        if not inverted_index:
            return None

        # 역색인: {"word": [positions]}
        words = {}
        for word, positions in inverted_index.items():
            for pos in positions:
                words[pos] = word

        if not words:
            return None

        # 위치 순으로 정렬하여 문장 복원
        max_pos = max(words.keys())
        abstract_words = [words.get(i, "") for i in range(max_pos + 1)]
        return " ".join(abstract_words)

    def search(self, query: str, limit: int = 10, year_range: Optional[tuple[int, int]] = None,
               sort: str = "relevance") -> list[Paper]:
        """
        키워드로 논문 검색

        Args:
            query: 검색어
            limit: 최대 결과 수
            year_range: (시작년도, 종료년도) 튜플
            sort: 정렬 방식 (relevance, cited_by_count, publication_date)

        Returns:
            검색된 논문 목록
        """
        self._rate_limit()

        params = self._get_params()
        params["search"] = query
        params["per_page"] = min(limit, 200)

        # 필터 구성
        filters = []
        if year_range:
            filters.append(f"publication_year:{year_range[0]}-{year_range[1]}")

        if filters:
            params["filter"] = ",".join(filters)

        # 정렬
        if sort == "cited_by_count":
            params["sort"] = "cited_by_count:desc"
        elif sort == "publication_date":
            params["sort"] = "publication_date:desc"

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works",
                params=params
            )
            response.raise_for_status()
            data = response.json()

            papers = []
            for item in data.get("results", []):
                paper = self._parse_paper(item)
                if paper:
                    papers.append(paper)
            return papers

        except httpx.HTTPError as e:
            print(f"[OpenAlex] 검색 오류: {e}")
            return []

    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """DOI로 논문 조회"""
        self._rate_limit()

        params = self._get_params()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works/https://doi.org/{doi}",
                params=params
            )
            response.raise_for_status()
            return self._parse_paper(response.json())

        except httpx.HTTPError as e:
            print(f"[OpenAlex] DOI 조회 오류: {e}")
            return None

    def get_by_openalex_id(self, openalex_id: str) -> Optional[Paper]:
        """OpenAlex ID로 논문 조회"""
        self._rate_limit()

        params = self._get_params()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works/{openalex_id}",
                params=params
            )
            response.raise_for_status()
            return self._parse_paper(response.json())

        except httpx.HTTPError as e:
            print(f"[OpenAlex] ID 조회 오류: {e}")
            return None

    def get_references(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문의 참고문헌 목록 조회"""
        if not paper.doi:
            return []

        self._rate_limit()

        params = self._get_params()
        params["per_page"] = limit

        try:
            # 먼저 논문의 OpenAlex ID를 가져옴
            work_response = self.client.get(
                f"{self.BASE_URL}/works/https://doi.org/{paper.doi}",
                params=params
            )
            work_response.raise_for_status()
            work_data = work_response.json()

            referenced_works = work_data.get("referenced_works", [])
            if not referenced_works:
                return []

            # 참조 논문들 조회
            openalex_ids = [w.replace("https://openalex.org/", "") for w in referenced_works[:limit]]
            filter_str = "|".join(openalex_ids)

            self._rate_limit()
            refs_response = self.client.get(
                f"{self.BASE_URL}/works",
                params={**params, "filter": f"openalex_id:{filter_str}", "per_page": limit}
            )
            refs_response.raise_for_status()

            papers = []
            for item in refs_response.json().get("results", []):
                p = self._parse_paper(item)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[OpenAlex] 참고문헌 조회 오류: {e}")
            return []

    def get_citations(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문을 인용한 논문 목록 조회"""
        if not paper.doi:
            return []

        self._rate_limit()

        params = self._get_params()
        params["filter"] = f"cites:https://doi.org/{paper.doi}"
        params["per_page"] = limit
        params["sort"] = "cited_by_count:desc"

        try:
            response = self.client.get(
                f"{self.BASE_URL}/works",
                params=params
            )
            response.raise_for_status()

            papers = []
            for item in response.json().get("results", []):
                p = self._parse_paper(item)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[OpenAlex] 인용 논문 조회 오류: {e}")
            return []

    def get_related_works(self, paper: Paper, limit: int = 10) -> list[Paper]:
        """관련 논문 조회"""
        if not paper.doi:
            return []

        self._rate_limit()

        params = self._get_params()

        try:
            work_response = self.client.get(
                f"{self.BASE_URL}/works/https://doi.org/{paper.doi}",
                params=params
            )
            work_response.raise_for_status()
            work_data = work_response.json()

            related_works = work_data.get("related_works", [])
            if not related_works:
                return []

            # 관련 논문들 조회
            openalex_ids = [w.replace("https://openalex.org/", "") for w in related_works[:limit]]
            filter_str = "|".join(openalex_ids)

            self._rate_limit()
            related_response = self.client.get(
                f"{self.BASE_URL}/works",
                params={**params, "filter": f"openalex_id:{filter_str}", "per_page": limit}
            )
            related_response.raise_for_status()

            papers = []
            for item in related_response.json().get("results", []):
                p = self._parse_paper(item)
                if p:
                    papers.append(p)
            return papers

        except httpx.HTTPError as e:
            print(f"[OpenAlex] 관련 논문 조회 오류: {e}")
            return []

    def __del__(self):
        """클라이언트 종료"""
        self.client.close()
