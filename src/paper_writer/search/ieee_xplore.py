"""IEEE Xplore 검색 클라이언트 (KAIST 도서관 프록시)

KAIST 도서관 EZProxy를 통해 IEEE Xplore에 접근합니다.

검색 전략:
1. IEEE API 키가 있으면 공식 API 사용 (프록시 경유)
2. API 키가 없거나 실패 시 IEEE Xplore 내부 REST API 사용
"""

import json
import logging
import time
from typing import Optional

import httpx

from paper_writer.models import Author, Paper
from paper_writer.search.base import BaseSearchClient
from paper_writer.search.kaist_session import (
    KAISTSessionManager,
    KAISTSessionExpiredError,
)

logger = logging.getLogger("paper-writer-mcp")

# IEEE Xplore 프록시 URL (KAIST EZProxy 서브도메인 패턴)
IEEE_PROXY_BASE = "https://ieeexplore-ieee-org.libra.kaist.ac.kr"

# IEEE Xplore 내부 REST API (프론트엔드가 사용하는 비공식 엔드포인트)
IEEE_REST_SEARCH = f"{IEEE_PROXY_BASE}/rest/search"
IEEE_REST_DOC = f"{IEEE_PROXY_BASE}/rest/document"

# IEEE Xplore 공식 API (프록시 경유)
IEEE_API_SEARCH = f"{IEEE_PROXY_BASE}/api/v1/search/articles"


class IEEEXploreClient(BaseSearchClient):
    """IEEE Xplore 검색 클라이언트 (KAIST 프록시 경유)"""

    def __init__(
        self,
        session_manager: KAISTSessionManager,
        api_key: Optional[str] = None,
    ):
        """
        Args:
            session_manager: KAIST 세션 관리자
            api_key: IEEE Xplore API 키 (선택, 없으면 내부 REST API 사용)
        """
        self.session_manager = session_manager
        self.api_key = api_key
        self._last_request_time = 0
        self._min_interval = 1.0  # 프록시이므로 보수적

    def _rate_limit(self):
        """Rate limiting 처리"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def _make_request(
        self,
        method: str,
        url: str,
        params: Optional[dict] = None,
        json_body: Optional[dict] = None,
        retry: bool = True,
    ) -> Optional[dict]:
        """세션 관리가 포함된 HTTP 요청

        401/403 응답 시 세션을 갱신하고 1회 재시도합니다.

        Args:
            method: HTTP 메서드 ("GET" 또는 "POST")
            url: 요청 URL
            params: 쿼리 파라미터
            json_body: JSON 요청 본문
            retry: 실패 시 재시도 여부

        Returns:
            JSON 응답 딕셔너리, 또는 None
        """
        self._rate_limit()

        try:
            client = self.session_manager.ensure_session()

            if method.upper() == "GET":
                response = client.get(url, params=params, timeout=30.0)
            else:
                response = client.post(
                    url,
                    params=params,
                    json=json_body,
                    headers={"Content-Type": "application/json"},
                    timeout=30.0,
                )

            # 인증 실패 → 세션 갱신 후 재시도
            if response.status_code in (401, 403):
                if retry:
                    logger.info("IEEE 요청 인증 실패, 세션 갱신 후 재시도")
                    self.session_manager.invalidate()
                    return self._make_request(method, url, params, json_body, retry=False)
                return None

            # 로그인 페이지로 리다이렉트된 경우
            final_url = str(response.url)
            if "login" in final_url.lower() and retry:
                logger.info("IEEE 요청이 로그인 페이지로 리다이렉트, 세션 갱신 후 재시도")
                self.session_manager.invalidate()
                return self._make_request(method, url, params, json_body, retry=False)

            response.raise_for_status()

            # JSON 파싱
            content_type = response.headers.get("content-type", "")
            if "json" in content_type or "javascript" in content_type:
                return response.json()

            # JSON이 아닌 응답이지만 파싱 시도
            try:
                return response.json()
            except (json.JSONDecodeError, ValueError):
                logger.warning(f"IEEE 응답이 JSON이 아님: {content_type}")
                return None

        except httpx.HTTPStatusError as e:
            logger.warning(f"[IEEE Xplore] HTTP 오류: {e.response.status_code}")
            return None
        except httpx.TimeoutException:
            logger.warning("[IEEE Xplore] 요청 타임아웃")
            return None
        except KAISTSessionExpiredError:
            if retry:
                self.session_manager.invalidate()
                return self._make_request(method, url, params, json_body, retry=False)
            return None
        except Exception as e:
            logger.warning(f"[IEEE Xplore] 요청 오류: {type(e).__name__}")
            return None

    # ──────────────────────────────────────────────
    # 논문 파싱
    # ──────────────────────────────────────────────

    def _parse_paper_api(self, data: dict) -> Optional[Paper]:
        """IEEE 공식 API 응답을 Paper 객체로 변환"""
        if not data or not data.get("title"):
            return None

        # 저자 파싱
        authors = []
        for author_data in data.get("authors", {}).get("authors", []):
            full_name = author_data.get("full_name", "")
            affiliation = author_data.get("affiliation", "")
            authors.append(self._parse_author_name(full_name, affiliation))

        # 페이지 정보
        start_page = data.get("start_page", "")
        end_page = data.get("end_page", "")
        pages = f"{start_page}-{end_page}" if start_page and end_page else start_page or None

        return Paper(
            title=data.get("title", ""),
            authors=authors,
            year=int(data.get("publication_year", 0) or 0),
            doi=data.get("doi"),
            abstract=data.get("abstract"),
            journal=data.get("publication_title"),
            volume=data.get("volume"),
            issue=data.get("is_number"),
            pages=pages,
            publisher=data.get("publisher"),
            url=data.get("html_url") or data.get("abstract_url"),
            citation_count=int(data.get("citing_paper_count", 0) or 0),
            ieee_article_number=data.get("article_number"),
        )

    def _parse_paper_rest(self, data: dict) -> Optional[Paper]:
        """IEEE 내부 REST API 응답을 Paper 객체로 변환"""
        if not data or not data.get("title"):
            return None

        # 저자 파싱 (내부 API는 authors 배열)
        authors = []
        authors_list = data.get("authors", [])
        if isinstance(authors_list, list):
            for author_data in authors_list:
                if isinstance(author_data, dict):
                    full_name = (
                        author_data.get("preferredName", "")
                        or author_data.get("normalizedName", "")
                        or author_data.get("full_name", "")
                    )
                    affiliation = author_data.get("affiliation", "")
                    if full_name:
                        authors.append(self._parse_author_name(full_name, affiliation))
                elif isinstance(author_data, str):
                    authors.append(self._parse_author_name(author_data))

        # 페이지 정보
        start_page = data.get("startPage", "") or data.get("start_page", "")
        end_page = data.get("endPage", "") or data.get("end_page", "")
        pages = f"{start_page}-{end_page}" if start_page and end_page else start_page or None

        # 인용 수
        citation_count = 0
        cite_count_raw = data.get("citationCount") or data.get("citing_paper_count") or 0
        try:
            citation_count = int(cite_count_raw)
        except (ValueError, TypeError):
            pass

        return Paper(
            title=self._clean_html(data.get("title", "")),
            authors=authors,
            year=int(data.get("publicationYear", 0) or data.get("publication_year", 0) or 0),
            doi=data.get("doi"),
            abstract=self._clean_html(data.get("abstract", "") or ""),
            journal=data.get("publicationTitle") or data.get("publication_title"),
            volume=data.get("volume"),
            issue=data.get("issue") or data.get("is_number"),
            pages=pages,
            publisher=data.get("publisher"),
            url=data.get("htmlLink") or data.get("html_url") or data.get("pdfUrl"),
            citation_count=citation_count,
            ieee_article_number=data.get("articleNumber") or data.get("article_number"),
        )

    def _parse_author_name(self, full_name: str, affiliation: str = "") -> Author:
        """전체 이름을 Author 객체로 변환"""
        full_name = full_name.strip()
        parts = full_name.rsplit(" ", 1)
        if len(parts) == 2:
            given, family = parts
        else:
            given, family = "", full_name
        return Author(
            family_name=family,
            given_name=given,
            affiliation=affiliation or None,
        )

    @staticmethod
    def _clean_html(text: str) -> str:
        """HTML 태그 제거"""
        if not text:
            return text
        import re
        return re.sub(r"<[^>]+>", "", text).strip()

    # ──────────────────────────────────────────────
    # BaseSearchClient 구현
    # ──────────────────────────────────────────────

    def search(
        self,
        query: str,
        limit: int = 10,
        year_range: Optional[tuple[int, int]] = None,
    ) -> list[Paper]:
        """IEEE Xplore에서 논문을 검색합니다.

        1차: API 키가 있으면 공식 API 사용
        2차: 실패 시 내부 REST API로 폴백

        Args:
            query: 검색어
            limit: 최대 결과 수
            year_range: (시작년도, 종료년도) 튜플

        Returns:
            검색된 논문 목록
        """
        # 1차: 공식 API (API 키가 있는 경우)
        if self.api_key:
            papers = self._search_official_api(query, limit, year_range)
            if papers:
                return papers
            logger.info("IEEE 공식 API 검색 실패, 내부 REST API로 폴백")

        # 2차: 내부 REST API
        return self._search_rest_api(query, limit, year_range)

    def _search_official_api(
        self,
        query: str,
        limit: int,
        year_range: Optional[tuple[int, int]] = None,
    ) -> list[Paper]:
        """IEEE 공식 API로 검색"""
        params = {
            "apikey": self.api_key,
            "querytext": query,
            "max_records": min(limit, 200),
            "sort_field": "article_citation_count",
            "sort_order": "desc",
        }
        if year_range:
            params["start_year"] = year_range[0]
            params["end_year"] = year_range[1]

        data = self._make_request("GET", IEEE_API_SEARCH, params=params)
        if not data:
            return []

        papers = []
        for article in data.get("articles", []):
            paper = self._parse_paper_api(article)
            if paper:
                papers.append(paper)

        return papers[:limit]

    def _search_rest_api(
        self,
        query: str,
        limit: int,
        year_range: Optional[tuple[int, int]] = None,
    ) -> list[Paper]:
        """IEEE 내부 REST API로 검색"""
        body = {
            "newsearch": True,
            "queryText": query,
            "highlight": False,
            "returnFacets": ["ALL"],
            "returnType": "SEARCH",
            "pageNumber": 1,
            "rowsPerPage": min(limit, 100),
            "sortType": "most-popular",
        }

        if year_range:
            body["ranges"] = [f"{year_range[0]}_{year_range[1]}_Year"]

        data = self._make_request("POST", IEEE_REST_SEARCH, json_body=body)
        if not data:
            return []

        papers = []
        for record in data.get("records", []):
            paper = self._parse_paper_rest(record)
            if paper:
                papers.append(paper)

        return papers[:limit]

    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """DOI로 논문을 조회합니다."""
        # 공식 API
        if self.api_key:
            params = {
                "apikey": self.api_key,
                "doi": doi,
                "max_records": 1,
            }
            data = self._make_request("GET", IEEE_API_SEARCH, params=params)
            if data:
                articles = data.get("articles", [])
                if articles:
                    return self._parse_paper_api(articles[0])

        # 내부 REST API
        body = {
            "newsearch": True,
            "queryText": f'DOI:"{doi}"',
            "highlight": False,
            "returnType": "SEARCH",
            "pageNumber": 1,
            "rowsPerPage": 1,
        }
        data = self._make_request("POST", IEEE_REST_SEARCH, json_body=body)
        if data:
            records = data.get("records", [])
            if records:
                return self._parse_paper_rest(records[0])

        return None

    def get_references(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문의 참고문헌을 조회합니다."""
        article_number = paper.ieee_article_number
        if not article_number:
            return []

        url = f"{IEEE_REST_DOC}/{article_number}/references"
        data = self._make_request("GET", url)
        if not data:
            return []

        papers = []
        for ref in data.get("references", data.get("paperReferences", [])):
            if isinstance(ref, dict):
                # 참고문헌 정보로 Paper 생성 (제한된 메타데이터)
                title = ref.get("title") or ref.get("text", "")
                if not title:
                    continue
                authors_text = ref.get("authors", "")
                authors = []
                if isinstance(authors_text, str) and authors_text:
                    for name in authors_text.split(","):
                        name = name.strip()
                        if name:
                            authors.append(self._parse_author_name(name))
                elif isinstance(authors_text, list):
                    for a in authors_text:
                        if isinstance(a, dict):
                            authors.append(self._parse_author_name(a.get("full_name", "")))
                        elif isinstance(a, str):
                            authors.append(self._parse_author_name(a))

                papers.append(Paper(
                    title=self._clean_html(title),
                    authors=authors,
                    year=int(ref.get("year", 0) or 0),
                    doi=ref.get("doi"),
                    ieee_article_number=ref.get("articleNumber"),
                ))

        return papers[:limit]

    def get_citations(self, paper: Paper, limit: int = 50) -> list[Paper]:
        """논문을 인용한 논문을 조회합니다."""
        article_number = paper.ieee_article_number
        if not article_number:
            return []

        url = f"{IEEE_REST_DOC}/{article_number}/citations"
        data = self._make_request("GET", url)
        if not data:
            return []

        papers = []
        for citation in data.get("paperCitations", data.get("citations", [])):
            if isinstance(citation, dict):
                paper_obj = self._parse_paper_rest(citation)
                if paper_obj:
                    papers.append(paper_obj)

        return papers[:limit]
