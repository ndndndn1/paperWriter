"""Scite.ai 연동 분석기

scite.ai의 Smart Citation 데이터를 활용하여
논문 간의 지지/반박/중립 관계를 분석합니다.

참고: scite.ai API는 유료입니다. 무료 대안으로
Semantic Scholar의 인용 맥락 분석을 사용할 수 있습니다.
"""

import time
from typing import Optional
from dataclasses import dataclass

import httpx

from paper_writer.models import Paper, RelationType


@dataclass
class SciteCitation:
    """Scite 인용 정보"""
    citing_paper_doi: str
    cited_paper_doi: str
    citation_type: str  # supporting, contradicting, mentioning
    excerpt: str
    section: Optional[str] = None


@dataclass
class SciteReport:
    """Scite 분석 리포트"""
    doi: str
    supporting_count: int
    contradicting_count: int
    mentioning_count: int
    total_citations: int
    citations: list[SciteCitation]


class SciteAnalyzer:
    """Scite.ai 분석기 (Zotero Scite Plugin 호환)"""

    BASE_URL = "https://api.scite.ai"

    def __init__(self, api_key: Optional[str] = None):
        """
        Args:
            api_key: Scite API 키 (선택, 없으면 제한된 기능만 사용)
        """
        self.api_key = api_key
        self.client = httpx.Client(timeout=30.0)
        self._last_request_time = 0
        self._min_interval = 1.0  # scite.ai rate limit

    def _rate_limit(self):
        """Rate limiting"""
        elapsed = time.time() - self._last_request_time
        if elapsed < self._min_interval:
            time.sleep(self._min_interval - elapsed)
        self._last_request_time = time.time()

    def _get_headers(self) -> dict:
        """API 헤더"""
        headers = {"Accept": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def get_paper_report(self, doi: str) -> Optional[SciteReport]:
        """
        논문의 Scite 리포트 조회

        Args:
            doi: 논문 DOI

        Returns:
            Scite 리포트 또는 None
        """
        if not self.api_key:
            print("[Scite] API 키가 필요합니다.")
            return None

        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/papers/{doi}",
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            return SciteReport(
                doi=doi,
                supporting_count=data.get("supporting", 0),
                contradicting_count=data.get("contradicting", 0),
                mentioning_count=data.get("mentioning", 0),
                total_citations=data.get("total", 0),
                citations=[]
            )

        except httpx.HTTPError as e:
            print(f"[Scite] API 오류: {e}")
            return None

    def get_citations(self, doi: str, limit: int = 50) -> list[SciteCitation]:
        """
        논문을 인용한 문헌의 상세 정보 조회

        Args:
            doi: 논문 DOI
            limit: 최대 결과 수

        Returns:
            인용 목록
        """
        if not self.api_key:
            return []

        self._rate_limit()

        try:
            response = self.client.get(
                f"{self.BASE_URL}/papers/{doi}/citations",
                params={"limit": limit},
                headers=self._get_headers()
            )
            response.raise_for_status()
            data = response.json()

            citations = []
            for item in data.get("citations", []):
                citations.append(SciteCitation(
                    citing_paper_doi=item.get("citingPaperDoi", ""),
                    cited_paper_doi=doi,
                    citation_type=item.get("type", "mentioning"),
                    excerpt=item.get("excerpt", ""),
                    section=item.get("section")
                ))

            return citations

        except httpx.HTTPError as e:
            print(f"[Scite] 인용 조회 오류: {e}")
            return []

    def analyze_relationship(self, paper: Paper) -> dict[str, list[tuple[str, str]]]:
        """
        논문의 관계 분석

        Args:
            paper: 분석할 논문

        Returns:
            {relation_type: [(doi, excerpt), ...]} 형태의 딕셔너리
        """
        if not paper.doi:
            return {}

        citations = self.get_citations(paper.doi)

        result: dict[str, list[tuple[str, str]]] = {
            "supporting": [],
            "contradicting": [],
            "mentioning": []
        }

        for cit in citations:
            result[cit.citation_type].append((cit.citing_paper_doi, cit.excerpt))

        return result

    def classify_citation_type(self, citation_text: str) -> RelationType:
        """
        인용 텍스트에서 관계 유형 추론 (간단한 규칙 기반)

        Args:
            citation_text: 인용 문맥 텍스트

        Returns:
            추론된 관계 유형
        """
        text_lower = citation_text.lower()

        # 지지 키워드
        support_keywords = [
            "supports", "confirms", "consistent with", "in agreement",
            "similar to", "validates", "corroborates", "demonstrates",
            "지지", "확인", "일치", "동의", "유사", "검증"
        ]

        # 반박 키워드
        contradict_keywords = [
            "contradicts", "contrary to", "disagrees", "challenges",
            "disputes", "refutes", "inconsistent", "opposes",
            "반박", "반대", "불일치", "논박", "도전"
        ]

        # 보완 키워드
        extend_keywords = [
            "extends", "builds upon", "expands", "further develops",
            "complements", "adds to", "enhances",
            "확장", "보완", "발전", "추가"
        ]

        for keyword in contradict_keywords:
            if keyword in text_lower:
                return RelationType.CONTRADICTS

        for keyword in support_keywords:
            if keyword in text_lower:
                return RelationType.SUPPORTS

        for keyword in extend_keywords:
            if keyword in text_lower:
                return RelationType.EXTENDS

        return RelationType.CITES

    def enrich_bibliography_relations(
        self,
        papers: list[Paper],
        main_paper: Optional[Paper] = None
    ) -> list[tuple[Paper, RelationType, float]]:
        """
        논문 목록의 관계 정보 보강

        Args:
            papers: 논문 목록
            main_paper: 메인 논문 (있으면 관계 분석)

        Returns:
            [(paper, relation_type, confidence), ...] 목록
        """
        enriched = []

        for paper in papers:
            relation_type = RelationType.CITES
            confidence = 0.5

            if paper.doi and self.api_key:
                # Scite 데이터 조회
                report = self.get_paper_report(paper.doi)
                if report:
                    # 가장 많은 유형 선택
                    max_type = "mentioning"
                    max_count = report.mentioning_count

                    if report.supporting_count > max_count:
                        max_type = "supporting"
                        max_count = report.supporting_count
                    if report.contradicting_count > max_count:
                        max_type = "contradicting"
                        max_count = report.contradicting_count

                    # 관계 유형 매핑
                    type_map = {
                        "supporting": RelationType.SUPPORTS,
                        "contradicting": RelationType.CONTRADICTS,
                        "mentioning": RelationType.CITES
                    }
                    relation_type = type_map.get(max_type, RelationType.CITES)

                    # 신뢰도 계산
                    if report.total_citations > 0:
                        confidence = max_count / report.total_citations

            enriched.append((paper, relation_type, confidence))

        return enriched

    def __del__(self):
        """클라이언트 종료"""
        self.client.close()


def analyze_citation_context_simple(context: str) -> RelationType:
    """
    간단한 규칙 기반 인용 맥락 분석 (API 없이)

    Args:
        context: 인용 문맥

    Returns:
        추론된 관계 유형
    """
    if not context:
        return RelationType.CITES

    context_lower = context.lower()

    # 부정/반박 패턴
    negative_patterns = [
        "however", "but", "although", "despite", "contrary",
        "disagree", "refute", "challenge", "incorrect", "wrong",
        "fail", "unable", "cannot", "not support", "inconsistent",
        "하지만", "그러나", "반박", "불일치", "틀린"
    ]

    # 긍정/지지 패턴
    positive_patterns = [
        "support", "confirm", "agree", "consistent", "similar",
        "demonstrate", "show", "prove", "validate", "corroborate",
        "지지", "확인", "동의", "일치", "증명", "보여"
    ]

    # 확장/보완 패턴
    extend_patterns = [
        "extend", "expand", "build on", "further", "additionally",
        "moreover", "complement", "enhance", "develop",
        "확장", "보완", "발전", "추가"
    ]

    # 패턴 매칭
    for pattern in negative_patterns:
        if pattern in context_lower:
            return RelationType.CONTRADICTS

    for pattern in positive_patterns:
        if pattern in context_lower:
            return RelationType.SUPPORTS

    for pattern in extend_patterns:
        if pattern in context_lower:
            return RelationType.EXTENDS

    return RelationType.CITES
