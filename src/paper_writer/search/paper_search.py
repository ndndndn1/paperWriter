"""통합 논문 검색기

여러 학술 데이터베이스를 통합하여 검색합니다.
"""

import logging
from typing import Optional

from paper_writer.models import Paper
from paper_writer.search.semantic_scholar import SemanticScholarClient
from paper_writer.search.crossref import CrossRefClient
from paper_writer.search.openalex import OpenAlexClient

logger = logging.getLogger("paper-writer-mcp")


class PaperSearcher:
    """통합 논문 검색기"""

    def __init__(
        self,
        semantic_scholar_api_key: Optional[str] = None,
        email: Optional[str] = None,
        kaist_username: Optional[str] = None,
        kaist_password: Optional[str] = None,
        ieee_api_key: Optional[str] = None,
        kaist_cookie_path: Optional[str] = None,
    ):
        """
        Args:
            semantic_scholar_api_key: Semantic Scholar API 키
            email: CrossRef/OpenAlex Polite Pool용 이메일
            kaist_username: KAIST 도서관 아이디
            kaist_password: KAIST 도서관 비밀번호
            ieee_api_key: IEEE Xplore API 키 (선택)
            kaist_cookie_path: KAIST 쿠키 저장 경로
        """
        self.ss_client = SemanticScholarClient(api_key=semantic_scholar_api_key)
        self.crossref_client = CrossRefClient(email=email)
        self.openalex_client = OpenAlexClient(email=email)

        # IEEE Xplore via KAIST 프록시 (선택적)
        self.ieee_client = None
        if kaist_username and kaist_password:
            try:
                from paper_writer.search.kaist_session import KAISTSessionManager
                from paper_writer.search.ieee_xplore import IEEEXploreClient

                session_mgr = KAISTSessionManager(
                    username=kaist_username,
                    password=kaist_password,
                    cookie_path=kaist_cookie_path,
                )
                self.ieee_client = IEEEXploreClient(
                    session_manager=session_mgr,
                    api_key=ieee_api_key,
                )
                logger.info("IEEE Xplore 클라이언트 초기화 완료 (KAIST 프록시)")
            except Exception as e:
                logger.warning(f"IEEE Xplore 클라이언트 초기화 실패: {e}")

    def search(
        self,
        query: str,
        limit: int = 10,
        year_range: Optional[tuple[int, int]] = None,
        sources: Optional[list[str]] = None
    ) -> list[Paper]:
        """
        여러 소스에서 논문 검색

        Args:
            query: 검색어
            limit: 소스당 최대 결과 수
            year_range: (시작년도, 종료년도)
            sources: 검색할 소스 목록 ['semantic_scholar', 'crossref', 'openalex']

        Returns:
            중복 제거된 논문 목록 (인용 수 기준 정렬)
        """
        if sources is None:
            sources = ["semantic_scholar", "crossref", "openalex"]
            if self.ieee_client:
                sources.append("ieee_xplore")

        all_papers: list[Paper] = []
        seen_dois: set[str] = set()
        seen_titles: set[str] = set()

        # 각 소스에서 검색
        if "semantic_scholar" in sources:
            ss_papers = self.ss_client.search(query, limit, year_range)
            for p in ss_papers:
                if self._is_unique(p, seen_dois, seen_titles):
                    all_papers.append(p)
                    self._mark_seen(p, seen_dois, seen_titles)

        if "crossref" in sources:
            cr_papers = self.crossref_client.search(query, limit, year_range)
            for p in cr_papers:
                if self._is_unique(p, seen_dois, seen_titles):
                    all_papers.append(p)
                    self._mark_seen(p, seen_dois, seen_titles)

        if "openalex" in sources:
            oa_papers = self.openalex_client.search(query, limit, year_range)
            for p in oa_papers:
                if self._is_unique(p, seen_dois, seen_titles):
                    all_papers.append(p)
                    self._mark_seen(p, seen_dois, seen_titles)

        if "ieee_xplore" in sources and self.ieee_client:
            try:
                ieee_papers = self.ieee_client.search(query, limit, year_range)
                for p in ieee_papers:
                    if self._is_unique(p, seen_dois, seen_titles):
                        all_papers.append(p)
                        self._mark_seen(p, seen_dois, seen_titles)
            except Exception as e:
                logger.warning(f"[IEEE Xplore] 검색 오류: {e}")

        # 인용 수 기준 정렬
        all_papers.sort(key=lambda p: p.citation_count, reverse=True)

        return all_papers

    def _is_unique(self, paper: Paper, seen_dois: set[str], seen_titles: set[str]) -> bool:
        """논문 중복 확인"""
        if paper.doi and paper.doi.lower() in seen_dois:
            return False
        title_key = paper.title.lower().strip()
        if title_key in seen_titles:
            return False
        return True

    def _mark_seen(self, paper: Paper, seen_dois: set[str], seen_titles: set[str]):
        """논문을 본 것으로 표시"""
        if paper.doi:
            seen_dois.add(paper.doi.lower())
        seen_titles.add(paper.title.lower().strip())

    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """
        DOI로 논문 조회 (여러 소스 시도)

        Args:
            doi: 논문 DOI

        Returns:
            찾은 논문 또는 None
        """
        # IEEE DOI (10.1109/)는 IEEE 우선
        if self.ieee_client and doi.startswith("10.1109/"):
            try:
                paper = self.ieee_client.get_by_doi(doi)
                if paper:
                    return paper
            except Exception as e:
                logger.warning(f"[IEEE Xplore] DOI 조회 오류: {e}")

        # Semantic Scholar 먼저 시도 (가장 상세한 정보)
        paper = self.ss_client.get_by_doi(doi)
        if paper:
            return paper

        # CrossRef 시도
        paper = self.crossref_client.get_by_doi(doi)
        if paper:
            return paper

        # OpenAlex 시도
        paper = self.openalex_client.get_by_doi(doi)
        if paper:
            return paper

        # IEEE 폴백 (10.1109/ 이외의 IEEE DOI)
        if self.ieee_client and not doi.startswith("10.1109/"):
            try:
                paper = self.ieee_client.get_by_doi(doi)
                if paper:
                    return paper
            except Exception as e:
                logger.warning(f"[IEEE Xplore] DOI 조회 오류: {e}")

        return None

    def get_references(self, paper: Paper, limit: int = 30) -> list[Paper]:
        """
        논문의 참고문헌 조회

        Args:
            paper: 논문
            limit: 최대 결과 수

        Returns:
            참고문헌 목록
        """
        # Semantic Scholar가 가장 좋은 참조 데이터 제공
        if paper.semantic_scholar_id:
            refs = self.ss_client.get_references(paper, limit)
            if refs:
                return refs

        # OpenAlex로 폴백
        refs = self.openalex_client.get_references(paper, limit)
        return refs

    def get_citations(self, paper: Paper, limit: int = 30) -> list[Paper]:
        """
        논문을 인용한 논문 조회

        Args:
            paper: 논문
            limit: 최대 결과 수

        Returns:
            인용 논문 목록
        """
        # Semantic Scholar 시도
        if paper.semantic_scholar_id:
            citations = self.ss_client.get_citations(paper, limit)
            if citations:
                return citations

        # OpenAlex로 폴백
        citations = self.openalex_client.get_citations(paper, limit)
        return citations

    def get_recommendations(self, paper: Paper, limit: int = 10) -> list[Paper]:
        """
        관련 논문 추천

        Args:
            paper: 기준 논문
            limit: 최대 결과 수

        Returns:
            추천 논문 목록
        """
        # Semantic Scholar 추천 시도
        if paper.semantic_scholar_id:
            recs = self.ss_client.get_recommendations(paper, limit)
            if recs:
                return recs

        # OpenAlex 관련 논문으로 폴백
        recs = self.openalex_client.get_related_works(paper, limit)
        return recs

    def enrich_paper(self, paper: Paper) -> Paper:
        """
        논문 정보 보강 (여러 소스에서 정보 병합)

        Args:
            paper: 보강할 논문

        Returns:
            정보가 보강된 논문
        """
        if not paper.doi:
            return paper

        # 각 소스에서 정보 가져와 병합
        enriched = paper

        # Semantic Scholar에서 추가 정보
        if not paper.semantic_scholar_id:
            ss_paper = self.ss_client.get_by_doi(paper.doi)
            if ss_paper:
                enriched.semantic_scholar_id = ss_paper.semantic_scholar_id
                if not enriched.abstract:
                    enriched.abstract = ss_paper.abstract
                enriched.citation_count = max(enriched.citation_count, ss_paper.citation_count)

        # CrossRef에서 추가 정보
        cr_paper = self.crossref_client.get_by_doi(paper.doi)
        if cr_paper:
            if not enriched.publisher:
                enriched.publisher = cr_paper.publisher
            if not enriched.volume:
                enriched.volume = cr_paper.volume
            if not enriched.issue:
                enriched.issue = cr_paper.issue
            if not enriched.pages:
                enriched.pages = cr_paper.pages

        return enriched
