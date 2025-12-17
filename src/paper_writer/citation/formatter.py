"""인용 스타일 포맷터

각 인용 스타일에 맞게 참고문헌과 본문 인용을 포맷팅합니다.
"""

from typing import Optional

from paper_writer.models import Paper, Bibliography, Citation
from paper_writer.citation.styles import (
    CitationStyle,
    CITATION_STYLES,
    format_authors_apa,
    format_authors_mla,
    format_authors_chicago,
    format_authors_ieee,
    format_authors_vancouver,
    format_authors_harvard,
)


class CitationFormatter:
    """인용 스타일 포맷터"""

    def __init__(self, style: CitationStyle = CitationStyle.APA7):
        """
        Args:
            style: 인용 스타일
        """
        self.style = style
        self.config = CITATION_STYLES[style]

    def format_in_text(self, paper: Paper, page: Optional[str] = None) -> str:
        """
        본문 내 인용 포맷팅

        Args:
            paper: 인용할 논문
            page: 페이지 번호 (선택)

        Returns:
            포맷팅된 인용 문자열
        """
        if self.config.in_text_format == "author_year":
            return self._format_author_year(paper, page)
        elif self.config.in_text_format == "author_page":
            return self._format_author_page(paper, page)
        elif self.config.in_text_format == "numeric":
            # 숫자 인용은 참조 번호가 필요
            return "[#]"
        elif self.config.in_text_format == "superscript":
            return "^#"
        elif self.config.in_text_format == "footnote":
            return self._format_footnote(paper, page)
        return ""

    def format_in_text_numeric(self, ref_number: int) -> str:
        """
        숫자 기반 본문 인용 포맷팅

        Args:
            ref_number: 참조 번호

        Returns:
            포맷팅된 인용 (예: [1], ^1)
        """
        if self.config.in_text_format == "numeric":
            return f"[{ref_number}]"
        elif self.config.in_text_format == "superscript":
            return f"^{ref_number}"
        return f"[{ref_number}]"

    def _format_author_year(self, paper: Paper, page: Optional[str] = None) -> str:
        """저자-연도 형식"""
        if not paper.authors:
            return f"({paper.year})"

        if len(paper.authors) == 1:
            author_str = paper.authors[0].family_name
        elif len(paper.authors) == 2:
            author_str = f"{paper.authors[0].family_name} & {paper.authors[1].family_name}"
        else:
            author_str = f"{paper.authors[0].family_name} et al."

        if page:
            return f"({author_str}, {paper.year}, p. {page})"
        return f"({author_str}, {paper.year})"

    def _format_author_page(self, paper: Paper, page: Optional[str] = None) -> str:
        """저자-페이지 형식 (MLA)"""
        if not paper.authors:
            return f'("{paper.title[:30]}...")'

        author_str = paper.authors[0].family_name

        if page:
            return f"({author_str} {page})"
        return f"({author_str})"

    def _format_footnote(self, paper: Paper, page: Optional[str] = None) -> str:
        """각주 형식 (Chicago Notes)"""
        authors = paper.authors
        if not authors:
            author_str = ""
        elif len(authors) == 1:
            author_str = f"{authors[0].given_name} {authors[0].family_name}"
        elif len(authors) == 2:
            author_str = f"{authors[0].given_name} {authors[0].family_name} and {authors[1].given_name} {authors[1].family_name}"
        else:
            author_str = f"{authors[0].given_name} {authors[0].family_name} et al."

        parts = [author_str, f'"{paper.title},"']

        if paper.journal:
            parts.append(f"*{paper.journal}*")
            if paper.volume:
                parts.append(f"{paper.volume}")
                if paper.issue:
                    parts[-1] += f", no. {paper.issue}"
            parts.append(f"({paper.year})")
        else:
            parts.append(f"({paper.year})")

        if page:
            parts.append(f"{page}")

        return ", ".join(parts) + "."

    def format_bibliography_entry(self, paper: Paper) -> str:
        """
        참고문헌 항목 포맷팅

        Args:
            paper: 논문

        Returns:
            포맷팅된 참고문헌 항목
        """
        style_format = self.config.bibliography_format

        if style_format.startswith("apa"):
            return self._format_apa(paper)
        elif style_format.startswith("mla"):
            return self._format_mla(paper)
        elif style_format.startswith("chicago"):
            return self._format_chicago(paper)
        elif style_format == "ieee":
            return self._format_ieee(paper)
        elif style_format == "vancouver":
            return self._format_vancouver(paper)
        elif style_format == "harvard":
            return self._format_harvard(paper)
        elif style_format == "acs":
            return self._format_acs(paper)
        elif style_format == "nature":
            return self._format_nature(paper)

        return self._format_apa(paper)  # 기본값

    def _format_apa(self, paper: Paper) -> str:
        """APA 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_apa(paper.authors)
        if authors:
            parts.append(authors)

        # 연도
        parts.append(f"({paper.year}).")

        # 제목
        parts.append(f"{paper.title}.")

        # 저널/출판 정보
        if paper.journal:
            journal_info = f"*{paper.journal}*"
            if paper.volume:
                journal_info += f", *{paper.volume}*"
                if paper.issue:
                    journal_info += f"({paper.issue})"
            if paper.pages:
                journal_info += f", {paper.pages}"
            journal_info += "."
            parts.append(journal_info)

        # DOI
        if self.config.use_doi and paper.doi:
            parts.append(f"https://doi.org/{paper.doi}")
        elif self.config.use_url_if_no_doi and paper.url and not paper.doi:
            parts.append(f"Retrieved from {paper.url}")

        return " ".join(parts)

    def _format_mla(self, paper: Paper) -> str:
        """MLA 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_mla(paper.authors)
        if authors:
            parts.append(f"{authors}.")

        # 제목 (따옴표)
        parts.append(f'"{paper.title}."')

        # 저널 정보
        if paper.journal:
            parts.append(f"*{paper.journal}*,")
            if paper.volume:
                vol_info = f"vol. {paper.volume}"
                if paper.issue:
                    vol_info += f", no. {paper.issue}"
                parts.append(f"{vol_info},")
            parts.append(f"{paper.year},")
            if paper.pages:
                parts.append(f"pp. {paper.pages}.")
            else:
                # 마지막 쉼표를 마침표로 변경
                parts[-1] = parts[-1].rstrip(",") + "."

        # DOI
        if paper.doi:
            parts.append(f"https://doi.org/{paper.doi}.")

        return " ".join(parts)

    def _format_chicago(self, paper: Paper) -> str:
        """Chicago 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_chicago(paper.authors)
        if authors:
            parts.append(f"{authors}.")

        # 제목 (따옴표)
        parts.append(f'"{paper.title}."')

        # 저널 정보
        if paper.journal:
            parts.append(f"*{paper.journal}*")
            if paper.volume:
                parts.append(f"{paper.volume}")
                if paper.issue:
                    parts[-1] += f", no. {paper.issue}"
            parts.append(f"({paper.year})")
            if paper.pages:
                parts[-1] += f": {paper.pages}"
            parts[-1] += "."

        # DOI
        if paper.doi:
            parts.append(f"https://doi.org/{paper.doi}.")

        return " ".join(parts)

    def _format_ieee(self, paper: Paper) -> str:
        """IEEE 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_ieee(paper.authors)
        if authors:
            parts.append(f"{authors},")

        # 제목 (따옴표)
        parts.append(f'"{paper.title},"')

        # 저널 정보
        if paper.journal:
            parts.append(f"*{paper.journal}*,")
            if paper.volume:
                parts.append(f"vol. {paper.volume},")
            if paper.issue:
                parts.append(f"no. {paper.issue},")
            if paper.pages:
                parts.append(f"pp. {paper.pages},")
            parts.append(f"{paper.year}.")
        else:
            parts.append(f"{paper.year}.")

        # DOI
        if paper.doi:
            parts.append(f"doi: {paper.doi}.")

        return " ".join(parts)

    def _format_vancouver(self, paper: Paper) -> str:
        """Vancouver 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_vancouver(paper.authors)
        if authors:
            parts.append(f"{authors}.")

        # 제목
        parts.append(f"{paper.title}.")

        # 저널 정보
        if paper.journal:
            parts.append(f"{paper.journal}.")
            parts.append(f"{paper.year}")
            if paper.volume:
                parts[-1] += f";{paper.volume}"
                if paper.issue:
                    parts[-1] += f"({paper.issue})"
            if paper.pages:
                parts[-1] += f":{paper.pages}"
            parts[-1] += "."

        return " ".join(parts)

    def _format_harvard(self, paper: Paper) -> str:
        """Harvard 스타일 참고문헌"""
        parts = []

        # 저자
        authors = format_authors_harvard(paper.authors)
        if authors:
            parts.append(authors)

        # 연도
        parts.append(f"({paper.year})")

        # 제목 (따옴표)
        parts.append(f"'{paper.title}',")

        # 저널 정보
        if paper.journal:
            parts.append(f"*{paper.journal}*,")
            if paper.volume:
                parts.append(f"vol. {paper.volume},")
            if paper.issue:
                parts.append(f"no. {paper.issue},")
            if paper.pages:
                parts.append(f"pp. {paper.pages}.")
            else:
                parts[-1] = parts[-1].rstrip(",") + "."

        # DOI
        if paper.doi:
            parts.append(f"doi: {paper.doi}.")

        return " ".join(parts)

    def _format_acs(self, paper: Paper) -> str:
        """ACS 스타일 참고문헌"""
        parts = []

        # 저자 (성, 이니셜.; ...)
        if paper.authors:
            author_parts = []
            for a in paper.authors[:10]:  # 최대 10명
                initial = a.given_name[0] if a.given_name else ""
                author_parts.append(f"{a.family_name}, {initial}.")
            if len(paper.authors) > 10:
                author_parts.append("et al.")
            parts.append("; ".join(author_parts))

        # 제목
        parts.append(f"{paper.title}.")

        # 저널 정보 (이탤릭 저널명, 연도, 볼륨, 페이지)
        if paper.journal:
            parts.append(f"*{paper.journal}*")
            parts.append(f"**{paper.year}**,")
            if paper.volume:
                parts.append(f"*{paper.volume}*")
            if paper.pages:
                parts[-1] += f", {paper.pages}."
            else:
                parts[-1] += "."

        # DOI
        if paper.doi:
            parts.append(f"DOI: {paper.doi}")

        return " ".join(parts)

    def _format_nature(self, paper: Paper) -> str:
        """Nature 스타일 참고문헌"""
        parts = []

        # 저자
        if paper.authors:
            author_parts = []
            for a in paper.authors[:5]:
                author_parts.append(f"{a.family_name}, {a.given_name[0]}." if a.given_name else a.family_name)
            if len(paper.authors) > 5:
                author_parts.append("et al.")
            parts.append(" & ".join(author_parts) if len(author_parts) == 2 else ", ".join(author_parts))

        # 제목
        parts.append(f"{paper.title}.")

        # 저널 정보
        if paper.journal:
            parts.append(f"*{paper.journal}*")
            if paper.volume:
                parts.append(f"**{paper.volume}**,")
            if paper.pages:
                parts.append(f"{paper.pages}")
            parts.append(f"({paper.year}).")

        # DOI
        if paper.doi:
            parts.append(f"https://doi.org/{paper.doi}")

        return " ".join(parts)

    def format_bibliography(self, bibliography: Bibliography) -> str:
        """
        전체 참고문헌 목록 포맷팅

        Args:
            bibliography: 참고문헌 객체

        Returns:
            포맷팅된 참고문헌 목록
        """
        lines = []

        # 스타일에 따른 정렬
        if self.config.in_text_format in ["numeric", "superscript"]:
            # 숫자 인용: 인용 순서대로
            sorted_citations = sorted(bibliography.citations, key=lambda c: c.reference_number)
            for cit in sorted_citations:
                entry = self.format_bibliography_entry(cit.paper)
                lines.append(f"[{cit.reference_number}] {entry}")
        else:
            # 저자-연도: 알파벳 순
            sorted_citations = sorted(
                bibliography.citations,
                key=lambda c: (c.paper.authors[0].family_name if c.paper.authors else "", c.paper.year)
            )
            for cit in sorted_citations:
                entry = self.format_bibliography_entry(cit.paper)
                lines.append(entry)

        return "\n\n".join(lines)

    def set_style(self, style: CitationStyle):
        """인용 스타일 변경"""
        self.style = style
        self.config = CITATION_STYLES[style]
