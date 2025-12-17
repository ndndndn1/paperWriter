"""인용 스타일 정의

각 학술 스타일의 포맷팅 규칙을 정의합니다.
"""

from dataclasses import dataclass
from enum import Enum
from typing import Optional

from paper_writer.models import Paper, Author


class CitationStyle(Enum):
    """인용 스타일 종류"""
    APA7 = "apa7"
    APA6 = "apa6"
    MLA9 = "mla9"
    CHICAGO_AUTHOR_DATE = "chicago-author-date"
    CHICAGO_NOTES = "chicago-notes"
    IEEE = "ieee"
    HARVARD = "harvard"
    VANCOUVER = "vancouver"
    ACS = "acs"
    NATURE = "nature"


@dataclass
class StyleConfig:
    """스타일 설정"""
    name: str
    in_text_format: str  # author_year, numeric, superscript
    bibliography_format: str
    et_al_threshold: int  # 이 수 이상이면 et al. 사용
    et_al_first: int  # et al. 전에 표시할 저자 수
    use_doi: bool
    use_url_if_no_doi: bool


def format_authors_apa(authors: list[Author], et_al_threshold: int = 20, et_al_first: int = 19) -> str:
    """APA 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) == 1:
        return f"{authors[0].family_name}, {authors[0].given_name[0]}." if authors[0].given_name else authors[0].family_name

    if len(authors) == 2:
        a1 = f"{authors[0].family_name}, {authors[0].given_name[0]}." if authors[0].given_name else authors[0].family_name
        a2 = f"{authors[1].family_name}, {authors[1].given_name[0]}." if authors[1].given_name else authors[1].family_name
        return f"{a1}, & {a2}"

    if len(authors) > et_al_threshold:
        # 처음 et_al_first명 + ... + 마지막 저자
        formatted = []
        for a in authors[:et_al_first]:
            name = f"{a.family_name}, {a.given_name[0]}." if a.given_name else a.family_name
            formatted.append(name)
        last = authors[-1]
        last_name = f"{last.family_name}, {last.given_name[0]}." if last.given_name else last.family_name
        return ", ".join(formatted) + f", ... {last_name}"

    # 일반적인 경우: 저자1, 저자2, ... & 마지막저자
    formatted = []
    for a in authors[:-1]:
        name = f"{a.family_name}, {a.given_name[0]}." if a.given_name else a.family_name
        formatted.append(name)
    last = authors[-1]
    last_name = f"{last.family_name}, {last.given_name[0]}." if last.given_name else last.family_name
    return ", ".join(formatted) + f", & {last_name}"


def format_authors_mla(authors: list[Author]) -> str:
    """MLA 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) == 1:
        return f"{authors[0].family_name}, {authors[0].given_name}"

    if len(authors) == 2:
        return f"{authors[0].family_name}, {authors[0].given_name}, and {authors[1].given_name} {authors[1].family_name}"

    if len(authors) > 2:
        return f"{authors[0].family_name}, {authors[0].given_name}, et al."

    return ""


def format_authors_chicago(authors: list[Author]) -> str:
    """Chicago 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) == 1:
        return f"{authors[0].family_name}, {authors[0].given_name}"

    if len(authors) == 2:
        return f"{authors[0].family_name}, {authors[0].given_name}, and {authors[1].given_name} {authors[1].family_name}"

    if len(authors) == 3:
        return (f"{authors[0].family_name}, {authors[0].given_name}, "
                f"{authors[1].given_name} {authors[1].family_name}, and "
                f"{authors[2].given_name} {authors[2].family_name}")

    if len(authors) > 3:
        return f"{authors[0].family_name}, {authors[0].given_name}, et al."

    return ""


def format_authors_ieee(authors: list[Author]) -> str:
    """IEEE 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) == 1:
        initial = authors[0].given_name[0] if authors[0].given_name else ""
        return f"{initial}. {authors[0].family_name}"

    if len(authors) <= 6:
        formatted = []
        for a in authors[:-1]:
            initial = a.given_name[0] if a.given_name else ""
            formatted.append(f"{initial}. {a.family_name}")
        last = authors[-1]
        last_initial = last.given_name[0] if last.given_name else ""
        return ", ".join(formatted) + f", and {last_initial}. {last.family_name}"

    # 6명 초과
    formatted = []
    for a in authors[:6]:
        initial = a.given_name[0] if a.given_name else ""
        formatted.append(f"{initial}. {a.family_name}")
    return ", ".join(formatted) + ", et al."


def format_authors_vancouver(authors: list[Author]) -> str:
    """Vancouver 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) <= 6:
        formatted = []
        for a in authors:
            initials = "".join([n[0] for n in a.given_name.split()]) if a.given_name else ""
            formatted.append(f"{a.family_name} {initials}")
        return ", ".join(formatted)

    # 6명 초과
    formatted = []
    for a in authors[:6]:
        initials = "".join([n[0] for n in a.given_name.split()]) if a.given_name else ""
        formatted.append(f"{a.family_name} {initials}")
    return ", ".join(formatted) + ", et al."


def format_authors_harvard(authors: list[Author]) -> str:
    """Harvard 스타일 저자 포맷팅"""
    if not authors:
        return ""

    if len(authors) == 1:
        return f"{authors[0].family_name}, {authors[0].given_name[0]}." if authors[0].given_name else authors[0].family_name

    if len(authors) == 2:
        a1 = f"{authors[0].family_name}, {authors[0].given_name[0]}." if authors[0].given_name else authors[0].family_name
        a2 = f"{authors[1].family_name}, {authors[1].given_name[0]}." if authors[1].given_name else authors[1].family_name
        return f"{a1} and {a2}"

    if len(authors) > 2:
        a1 = f"{authors[0].family_name}, {authors[0].given_name[0]}." if authors[0].given_name else authors[0].family_name
        return f"{a1} et al."

    return ""


CITATION_STYLES = {
    CitationStyle.APA7: StyleConfig(
        name="APA 7th Edition",
        in_text_format="author_year",
        bibliography_format="apa7",
        et_al_threshold=21,
        et_al_first=19,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.APA6: StyleConfig(
        name="APA 6th Edition",
        in_text_format="author_year",
        bibliography_format="apa6",
        et_al_threshold=8,
        et_al_first=6,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.MLA9: StyleConfig(
        name="MLA 9th Edition",
        in_text_format="author_page",
        bibliography_format="mla9",
        et_al_threshold=3,
        et_al_first=1,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.CHICAGO_AUTHOR_DATE: StyleConfig(
        name="Chicago Author-Date",
        in_text_format="author_year",
        bibliography_format="chicago-author-date",
        et_al_threshold=4,
        et_al_first=1,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.CHICAGO_NOTES: StyleConfig(
        name="Chicago Notes-Bibliography",
        in_text_format="footnote",
        bibliography_format="chicago-notes",
        et_al_threshold=4,
        et_al_first=1,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.IEEE: StyleConfig(
        name="IEEE",
        in_text_format="numeric",
        bibliography_format="ieee",
        et_al_threshold=7,
        et_al_first=6,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.HARVARD: StyleConfig(
        name="Harvard",
        in_text_format="author_year",
        bibliography_format="harvard",
        et_al_threshold=3,
        et_al_first=1,
        use_doi=True,
        use_url_if_no_doi=True,
    ),
    CitationStyle.VANCOUVER: StyleConfig(
        name="Vancouver",
        in_text_format="numeric",
        bibliography_format="vancouver",
        et_al_threshold=7,
        et_al_first=6,
        use_doi=False,
        use_url_if_no_doi=True,
    ),
    CitationStyle.ACS: StyleConfig(
        name="ACS (American Chemical Society)",
        in_text_format="superscript",
        bibliography_format="acs",
        et_al_threshold=10,
        et_al_first=9,
        use_doi=True,
        use_url_if_no_doi=False,
    ),
    CitationStyle.NATURE: StyleConfig(
        name="Nature",
        in_text_format="superscript",
        bibliography_format="nature",
        et_al_threshold=6,
        et_al_first=5,
        use_doi=True,
        use_url_if_no_doi=False,
    ),
}
