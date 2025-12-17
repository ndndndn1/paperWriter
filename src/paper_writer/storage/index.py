"""논문 인덱스 관리

빠른 조회를 위한 인덱스 구조:
- by_doi: DOI → 라인 번호
- by_title: 정규화된 제목 → 라인 번호
- by_year: 연도 → 라인 번호 리스트
- by_author: 저자 성 → 라인 번호 리스트
- by_tag: 태그 → 논문 ID 리스트
"""

import json
from pathlib import Path
from typing import Optional
from dataclasses import dataclass, field


@dataclass
class PaperIndex:
    """논문 인덱스

    Agent 친화적 인터페이스:
    - 모든 조회는 O(1) 또는 O(log n)
    - 결과는 항상 dict 형태로 반환
    """
    by_doi: dict[str, int] = field(default_factory=dict)
    by_title: dict[str, int] = field(default_factory=dict)
    by_year: dict[str, list[int]] = field(default_factory=dict)
    by_author: dict[str, list[int]] = field(default_factory=dict)
    by_tag: dict[str, list[str]] = field(default_factory=dict)

    @classmethod
    def load(cls, path: Path) -> "PaperIndex":
        """파일에서 인덱스 로드"""
        if not path.exists():
            return cls()

        with open(path, 'r', encoding='utf-8') as f:
            data = json.load(f)

        return cls(
            by_doi=data.get("by_doi", {}),
            by_title=data.get("by_title", {}),
            by_year=data.get("by_year", {}),
            by_author=data.get("by_author", {}),
            by_tag=data.get("by_tag", {}),
        )

    def save(self, path: Path):
        """인덱스 저장"""
        data = {
            "by_doi": self.by_doi,
            "by_title": self.by_title,
            "by_year": self.by_year,
            "by_author": self.by_author,
            "by_tag": self.by_tag,
        }
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)

    def has_doi(self, doi: str) -> bool:
        """DOI 존재 여부"""
        return doi in self.by_doi

    def has_title(self, normalized_title: str) -> bool:
        """제목 존재 여부"""
        return normalized_title in self.by_title

    def get_line_by_doi(self, doi: str) -> Optional[int]:
        """DOI로 라인 번호 조회"""
        return self.by_doi.get(doi)

    def get_lines_by_year(self, year: int) -> list[int]:
        """연도별 라인 번호 조회"""
        return self.by_year.get(str(year), [])

    def get_lines_by_author(self, author_family_name: str) -> list[int]:
        """저자별 라인 번호 조회"""
        return self.by_author.get(author_family_name.lower(), [])

    def get_papers_by_tag(self, tag: str) -> list[str]:
        """태그별 논문 ID 조회"""
        return self.by_tag.get(tag.lower(), [])

    def add_paper(self, paper_id: str, doi: Optional[str], normalized_title: str,
                  year: int, authors: list[str], line_num: int):
        """논문 인덱스 추가"""
        if doi:
            self.by_doi[doi] = line_num

        self.by_title[normalized_title] = line_num

        year_key = str(year)
        if year_key not in self.by_year:
            self.by_year[year_key] = []
        self.by_year[year_key].append(line_num)

        for author in authors:
            author_key = author.lower()
            if author_key not in self.by_author:
                self.by_author[author_key] = []
            self.by_author[author_key].append(line_num)

    def add_tag(self, paper_id: str, tag: str):
        """논문에 태그 추가"""
        tag_key = tag.lower()
        if tag_key not in self.by_tag:
            self.by_tag[tag_key] = []
        if paper_id not in self.by_tag[tag_key]:
            self.by_tag[tag_key].append(paper_id)

    def get_stats(self) -> dict:
        """인덱스 통계"""
        return {
            "total_papers": len(self.by_title),
            "papers_with_doi": len(self.by_doi),
            "years": list(sorted(self.by_year.keys())),
            "authors_count": len(self.by_author),
            "tags": list(self.by_tag.keys()),
        }
