"""검색 클라이언트 기본 클래스"""

from abc import ABC, abstractmethod
from typing import Optional

from paper_writer.models import Paper


class BaseSearchClient(ABC):
    """논문 검색 클라이언트 기본 클래스"""

    @abstractmethod
    def search(self, query: str, limit: int = 10) -> list[Paper]:
        """키워드로 논문 검색"""
        pass

    @abstractmethod
    def get_by_doi(self, doi: str) -> Optional[Paper]:
        """DOI로 논문 조회"""
        pass

    @abstractmethod
    def get_references(self, paper: Paper) -> list[Paper]:
        """논문의 참고문헌 목록 조회"""
        pass

    @abstractmethod
    def get_citations(self, paper: Paper) -> list[Paper]:
        """논문을 인용한 논문 목록 조회"""
        pass
