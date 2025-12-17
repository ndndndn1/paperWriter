"""문서 내보내기 모듈"""

from typing import Optional
from pathlib import Path
import re

from paper_writer.models import Paper, Bibliography
from paper_writer.citation.formatter import CitationFormatter
from paper_writer.citation.styles import CitationStyle


def export_to_markdown(
    content: str,
    bibliography: Bibliography,
    output_path: str,
    style: CitationStyle = CitationStyle.APA7
) -> str:
    """
    마크다운 파일로 내보내기

    Args:
        content: 본문 내용 (인용 마커 포함)
        bibliography: 참고문헌
        output_path: 출력 파일 경로
        style: 인용 스타일

    Returns:
        생성된 마크다운 내용
    """
    formatter = CitationFormatter(style)

    # 인용 마커를 포맷팅된 인용으로 변환
    # 마커 형식: {{cite:1}} 또는 {{cite:1,2,3}}
    def replace_citation(match):
        refs = match.group(1).split(",")
        citations = []
        for ref in refs:
            try:
                ref_num = int(ref.strip())
                cit = bibliography.get_by_number(ref_num)
                if cit:
                    citations.append(formatter.format_in_text_numeric(ref_num))
            except ValueError:
                pass
        return "".join(citations)

    processed_content = re.sub(r"\{\{cite:([0-9,\s]+)\}\}", replace_citation, content)

    # 참고문헌 추가
    references = formatter.format_bibliography(bibliography)

    full_content = f"""{processed_content}

---

## References

{references}
"""

    # 파일 저장
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        f.write(full_content)

    return full_content


def export_to_word(
    content: str,
    bibliography: Bibliography,
    output_path: str,
    style: CitationStyle = CitationStyle.APA7,
    title: Optional[str] = None,
    author: Optional[str] = None
):
    """
    Word 문서로 내보내기 (python-docx 필요)

    Args:
        content: 본문 내용
        bibliography: 참고문헌
        output_path: 출력 파일 경로
        style: 인용 스타일
        title: 문서 제목
        author: 저자
    """
    try:
        from docx import Document
        from docx.shared import Pt, Inches
        from docx.enum.text import WD_PARAGRAPH_ALIGNMENT
    except ImportError:
        raise ImportError("python-docx 패키지가 필요합니다. pip install python-docx")

    doc = Document()
    formatter = CitationFormatter(style)

    # 제목
    if title:
        title_para = doc.add_heading(title, 0)
        title_para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

    # 저자
    if author:
        author_para = doc.add_paragraph(author)
        author_para.alignment = WD_PARAGRAPH_ALIGNMENT.CENTER

    # 본문
    # 인용 마커 처리
    def replace_citation(match):
        refs = match.group(1).split(",")
        citations = []
        for ref in refs:
            try:
                ref_num = int(ref.strip())
                citations.append(formatter.format_in_text_numeric(ref_num))
            except ValueError:
                pass
        return "".join(citations)

    processed_content = re.sub(r"\{\{cite:([0-9,\s]+)\}\}", replace_citation, content)

    # 단락별 추가
    for para in processed_content.split("\n\n"):
        if para.strip():
            p = doc.add_paragraph(para.strip())
            p.paragraph_format.first_line_indent = Inches(0.5)

    # 참고문헌 섹션
    doc.add_page_break()
    doc.add_heading("References", 1)

    for citation in sorted(bibliography.citations, key=lambda c: c.reference_number):
        entry = formatter.format_bibliography_entry(citation.paper)
        p = doc.add_paragraph()

        # 숫자 인용 스타일인 경우 번호 추가
        if formatter.config.in_text_format in ["numeric", "superscript"]:
            p.add_run(f"[{citation.reference_number}] ")

        p.add_run(entry)
        p.paragraph_format.left_indent = Inches(0.5)
        p.paragraph_format.first_line_indent = Inches(-0.5)  # hanging indent

    # 저장
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    doc.save(output_path)


def export_to_latex(
    content: str,
    bibliography: Bibliography,
    output_path: str,
    bibtex_path: Optional[str] = None
) -> tuple[str, str]:
    """
    LaTeX 파일로 내보내기

    Args:
        content: 본문 내용
        bibliography: 참고문헌
        output_path: 출력 파일 경로 (.tex)
        bibtex_path: BibTeX 파일 경로 (.bib)

    Returns:
        (tex_content, bib_content) 튜플
    """
    from paper_writer.citation.bibtex import BibTeXGenerator

    bib_generator = BibTeXGenerator()

    # 인용 마커를 LaTeX \cite로 변환
    # 키 매핑 생성
    cite_keys = {}
    for citation in bibliography.citations:
        key = bib_generator.generate_key(citation.paper)
        cite_keys[citation.reference_number] = key
        citation.paper.bibtex_key = key

    def replace_citation(match):
        refs = match.group(1).split(",")
        keys = []
        for ref in refs:
            try:
                ref_num = int(ref.strip())
                if ref_num in cite_keys:
                    keys.append(cite_keys[ref_num])
            except ValueError:
                pass
        if keys:
            return f"\\cite{{{','.join(keys)}}}"
        return match.group(0)

    processed_content = re.sub(r"\{\{cite:([0-9,\s]+)\}\}", replace_citation, content)

    # LaTeX 문서 생성
    tex_content = f"""\\documentclass[12pt]{{article}}
\\usepackage[utf8]{{inputenc}}
\\usepackage{{natbib}}
\\usepackage{{hyperref}}

\\begin{{document}}

{processed_content}

\\bibliographystyle{{plainnat}}
\\bibliography{{{Path(bibtex_path or 'references').stem}}}

\\end{{document}}
"""

    # BibTeX 생성
    bib_generator.reset_keys()  # 키 재생성을 위해 리셋
    bib_content = bib_generator.generate_bibliography(bibliography)

    # 파일 저장
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write(tex_content)

    bib_path = bibtex_path or output_path.replace(".tex", ".bib")
    with open(bib_path, "w", encoding="utf-8") as f:
        f.write(bib_content)

    return tex_content, bib_content


def insert_citation_markers(text: str, positions: list[tuple[int, list[int]]]) -> str:
    """
    텍스트에 인용 마커 삽입

    Args:
        text: 원본 텍스트
        positions: [(위치, [참조번호들]), ...] 목록

    Returns:
        마커가 삽입된 텍스트
    """
    # 위치 역순 정렬 (뒤에서부터 삽입해야 인덱스 유지)
    sorted_positions = sorted(positions, key=lambda x: x[0], reverse=True)

    result = text
    for pos, refs in sorted_positions:
        refs_str = ",".join(str(r) for r in refs)
        marker = f"{{{{cite:{refs_str}}}}}"
        result = result[:pos] + marker + result[pos:]

    return result
