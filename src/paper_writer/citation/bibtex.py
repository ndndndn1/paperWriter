"""BibTeX 생성기

Better BibTeX 호환 형식으로 BibTeX를 생성합니다.
"""

from typing import Optional

from paper_writer.models import Paper, Bibliography


class BibTeXGenerator:
    """BibTeX 생성기 - Better BibTeX 호환"""

    def __init__(self, key_format: str = "authoryear"):
        """
        Args:
            key_format: 키 생성 형식 (authoryear, doi, custom)
        """
        self.key_format = key_format
        self._used_keys: set[str] = set()

    def generate_key(self, paper: Paper) -> str:
        """
        BibTeX 키 생성 (Better BibTeX 스타일)

        Args:
            paper: 논문

        Returns:
            고유한 BibTeX 키
        """
        if paper.bibtex_key and paper.bibtex_key not in self._used_keys:
            self._used_keys.add(paper.bibtex_key)
            return paper.bibtex_key

        # 기본 키 생성
        if paper.authors:
            first_author = paper.authors[0].family_name.lower()
            # 특수문자 제거
            first_author = "".join(c for c in first_author if c.isalnum())
        else:
            first_author = "unknown"

        base_key = f"{first_author}{paper.year}"

        # 중복 확인 및 suffix 추가
        key = base_key
        suffix = ord('a')
        while key in self._used_keys:
            key = f"{base_key}{chr(suffix)}"
            suffix += 1

        self._used_keys.add(key)
        return key

    def _escape_bibtex(self, text: str) -> str:
        """BibTeX 특수문자 이스케이프"""
        if not text:
            return ""

        # 기본 이스케이프
        replacements = [
            ("&", r"\&"),
            ("%", r"\%"),
            ("_", r"\_"),
            ("#", r"\#"),
            ("$", r"\$"),
        ]

        for old, new in replacements:
            text = text.replace(old, new)

        return text

    def generate_entry(self, paper: Paper, entry_type: str = "article") -> str:
        """
        BibTeX 항목 생성

        Args:
            paper: 논문
            entry_type: 항목 유형 (article, inproceedings, book 등)

        Returns:
            BibTeX 항목 문자열
        """
        key = self.generate_key(paper)

        lines = [f"@{entry_type}{{{key},"]

        # 저자
        if paper.authors:
            author_strs = []
            for a in paper.authors:
                author_strs.append(f"{a.family_name}, {a.given_name}")
            lines.append(f"  author = {{{' and '.join(author_strs)}}},")

        # 제목
        lines.append(f"  title = {{{{{self._escape_bibtex(paper.title)}}}}},")

        # 연도
        lines.append(f"  year = {{{paper.year}}},")

        # 저널
        if paper.journal:
            lines.append(f"  journal = {{{self._escape_bibtex(paper.journal)}}},")

        # 볼륨
        if paper.volume:
            lines.append(f"  volume = {{{paper.volume}}},")

        # 이슈/번호
        if paper.issue:
            lines.append(f"  number = {{{paper.issue}}},")

        # 페이지
        if paper.pages:
            lines.append(f"  pages = {{{paper.pages}}},")

        # 출판사
        if paper.publisher:
            lines.append(f"  publisher = {{{self._escape_bibtex(paper.publisher)}}},")

        # DOI
        if paper.doi:
            lines.append(f"  doi = {{{paper.doi}}},")

        # URL
        if paper.url:
            lines.append(f"  url = {{{paper.url}}},")

        # 초록
        if paper.abstract:
            # 초록은 너무 길 수 있으므로 처음 500자만
            abstract = paper.abstract[:500]
            if len(paper.abstract) > 500:
                abstract += "..."
            lines.append(f"  abstract = {{{self._escape_bibtex(abstract)}}},")

        # 외부 ID들
        if paper.pubmed_id:
            lines.append(f"  pmid = {{{paper.pubmed_id}}},")

        if paper.arxiv_id:
            lines.append(f"  eprint = {{{paper.arxiv_id}}},")
            lines.append("  archiveprefix = {arXiv},")

        # 마지막 쉼표 제거
        if lines[-1].endswith(","):
            lines[-1] = lines[-1][:-1]

        lines.append("}")

        return "\n".join(lines)

    def generate_bibliography(self, bibliography: Bibliography) -> str:
        """
        참고문헌 전체를 BibTeX로 변환

        Args:
            bibliography: 참고문헌 객체

        Returns:
            BibTeX 파일 내용
        """
        entries = []
        for citation in bibliography.citations:
            entry = self.generate_entry(citation.paper)
            entries.append(entry)

        return "\n\n".join(entries)

    def generate_from_papers(self, papers: list[Paper]) -> str:
        """
        논문 목록을 BibTeX로 변환

        Args:
            papers: 논문 목록

        Returns:
            BibTeX 파일 내용
        """
        entries = []
        for paper in papers:
            entry = self.generate_entry(paper)
            entries.append(entry)

        return "\n\n".join(entries)

    def reset_keys(self):
        """사용된 키 초기화"""
        self._used_keys.clear()
