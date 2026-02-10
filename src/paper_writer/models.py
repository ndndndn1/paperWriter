"""논문 및 서지 정보 데이터 모델"""

from dataclasses import dataclass, field
from datetime import date
from enum import Enum
from typing import Optional


class RelationType(Enum):
    """논문 간 관계 유형"""
    SUPPORTS = "supports"        # 주장을 지지
    CONTRADICTS = "contradicts"  # 반박
    EXTENDS = "extends"          # 보완/확장
    CITES = "cites"              # 단순 인용
    RELATED = "related"          # 관련 주제


class CitationStyle(Enum):
    """인용 스타일"""
    APA7 = "apa7"
    APA6 = "apa6"
    MLA9 = "mla9"
    CHICAGO = "chicago"
    IEEE = "ieee"
    HARVARD = "harvard"
    VANCOUVER = "vancouver"
    ACS = "acs"


@dataclass
class Author:
    """저자 정보"""
    family_name: str
    given_name: str
    orcid: Optional[str] = None
    affiliation: Optional[str] = None

    @property
    def full_name(self) -> str:
        return f"{self.given_name} {self.family_name}"

    @property
    def citation_name(self) -> str:
        """인용용 이름 (성, 이름 이니셜)"""
        initial = self.given_name[0] if self.given_name else ""
        return f"{self.family_name}, {initial}."


@dataclass
class Paper:
    """논문 정보 - 실제 서지 데이터만 저장"""
    title: str
    authors: list[Author]
    year: int
    doi: Optional[str] = None
    abstract: Optional[str] = None
    journal: Optional[str] = None
    volume: Optional[str] = None
    issue: Optional[str] = None
    pages: Optional[str] = None
    publisher: Optional[str] = None
    url: Optional[str] = None

    # 외부 ID들
    semantic_scholar_id: Optional[str] = None
    pubmed_id: Optional[str] = None
    arxiv_id: Optional[str] = None
    ieee_article_number: Optional[str] = None

    # 인용 정보
    citation_count: int = 0
    reference_count: int = 0

    # Zotero 연동
    zotero_key: Optional[str] = None
    bibtex_key: Optional[str] = None

    def generate_bibtex_key(self) -> str:
        """BibTeX 키 생성 (Better BibTeX 스타일)"""
        if self.bibtex_key:
            return self.bibtex_key
        first_author = self.authors[0].family_name.lower() if self.authors else "unknown"
        # 특수문자 제거
        first_author = "".join(c for c in first_author if c.isalnum())
        return f"{first_author}{self.year}"


@dataclass
class Citation:
    """인용 정보"""
    paper: Paper
    reference_number: int
    relation_type: RelationType = RelationType.CITES
    context: Optional[str] = None  # 인용 맥락 (어떤 내용에서 인용했는지)
    page_reference: Optional[str] = None


@dataclass
class Bibliography:
    """참고문헌 목록"""
    citations: list[Citation] = field(default_factory=list)
    style: CitationStyle = CitationStyle.APA7

    def add_citation(self, paper: Paper, relation_type: RelationType = RelationType.CITES,
                     context: Optional[str] = None) -> int:
        """논문을 참고문헌에 추가하고 참조 번호 반환"""
        # 이미 존재하는지 확인
        for cit in self.citations:
            if cit.paper.doi and cit.paper.doi == paper.doi:
                return cit.reference_number
            if cit.paper.title.lower() == paper.title.lower():
                return cit.reference_number

        ref_num = len(self.citations) + 1
        citation = Citation(
            paper=paper,
            reference_number=ref_num,
            relation_type=relation_type,
            context=context
        )
        self.citations.append(citation)
        return ref_num

    def get_by_number(self, ref_num: int) -> Optional[Citation]:
        """참조 번호로 인용 정보 조회"""
        for cit in self.citations:
            if cit.reference_number == ref_num:
                return cit
        return None


@dataclass
class PaperRelationship:
    """논문 간 관계"""
    source_paper: Paper
    target_paper: Paper
    relation_type: RelationType
    confidence: float = 1.0  # scite.ai 등에서 분석한 신뢰도
    evidence: Optional[str] = None  # 관계를 나타내는 텍스트 증거
