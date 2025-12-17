"""LaTeX Converter Module

Converts Markdown paper sections to LaTeX format with proper academic formatting.
"""

import re
import subprocess
import shutil
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
import json


class LatexConverter:
    """Markdown to LaTeX converter for academic papers"""

    # LaTeX 문서 템플릿
    DOCUMENT_TEMPLATE = r"""\documentclass[11pt,a4paper]{article}

\usepackage[utf8]{inputenc}
\usepackage[T1]{fontenc}
\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{hyperref}
\usepackage{natbib}
\usepackage{geometry}
\usepackage{fancyhdr}

\geometry{margin=2.5cm}
\setlength{\parindent}{0pt}
\setlength{\parskip}{0.5em}

\pagestyle{fancy}
\fancyhf{}
\rhead{%(short_title)s}
\lhead{\thepage}

\hypersetup{
    colorlinks=true,
    linkcolor=blue,
    citecolor=blue,
}

\title{\textbf{%(title)s}}
\author{%(author)s\\%(date)s}
\date{}

\begin{document}
\maketitle

%(content)s

\bibliographystyle{plainnat}
\bibliography{references}

\end{document}
"""

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.sections_dir = self.workspace_path / "sections"
        self.exports_dir = self.workspace_path / "exports"
        self.exports_dir.mkdir(parents=True, exist_ok=True)

    def _escape_latex(self, text: str) -> str:
        """LaTeX 특수문자 이스케이프"""
        # 수식 블록 보존
        math_blocks = []
        def save_math(m):
            math_blocks.append(m.group(0))
            return f"__MATH_{len(math_blocks)-1}__"

        # 인라인 수식과 디스플레이 수식 보존
        text = re.sub(r'\$\$[^$]+\$\$', save_math, text)
        text = re.sub(r'\$[^$]+\$', save_math, text)

        # LaTeX 명령어 보존
        latex_commands = []
        def save_cmd(m):
            latex_commands.append(m.group(0))
            return f"__CMD_{len(latex_commands)-1}__"

        text = re.sub(r'\\[a-zA-Z]+(?:\[[^\]]*\])?(?:\{[^}]*\})*', save_cmd, text)

        # 특수문자 이스케이프 (이미 이스케이프된 것 제외)
        escapes = [
            ('&', r'\&'),
            ('%', r'\%'),
            ('#', r'\#'),
            ('_', r'\_'),
        ]

        for char, escaped in escapes:
            # 이미 이스케이프되지 않은 것만
            text = re.sub(r'(?<!\\)' + re.escape(char), escaped, text)

        # 수식 및 명령어 복원
        for i, cmd in enumerate(latex_commands):
            text = text.replace(f"__CMD_{i}__", cmd)
        for i, math in enumerate(math_blocks):
            text = text.replace(f"__MATH_{i}__", math)

        return text

    def _convert_markdown_to_latex(self, content: str) -> str:
        """Markdown 콘텐츠를 LaTeX로 변환"""
        lines = content.split('\n')
        result = []
        in_list = False
        in_table = False
        table_rows = []
        list_type = None

        for i, line in enumerate(lines):
            # 빈 줄
            if not line.strip():
                if in_list:
                    if list_type == 'itemize':
                        result.append(r'\end{itemize}')
                    else:
                        result.append(r'\end{enumerate}')
                    in_list = False
                if in_table:
                    result.append(self._convert_table(table_rows))
                    table_rows = []
                    in_table = False
                result.append('')
                continue

            # 헤딩
            if line.startswith('# '):
                title = line[2:].strip()
                # 제목이면 스킵 (이미 \maketitle에서 처리)
                continue
            elif line.startswith('## '):
                if in_list:
                    result.append(r'\end{itemize}' if list_type == 'itemize' else r'\end{enumerate}')
                    in_list = False
                title = self._escape_latex(line[3:].strip())
                result.append(f'\\section{{{title}}}')
                continue
            elif line.startswith('### '):
                if in_list:
                    result.append(r'\end{itemize}' if list_type == 'itemize' else r'\end{enumerate}')
                    in_list = False
                title = self._escape_latex(line[4:].strip())
                result.append(f'\\subsection{{{title}}}')
                continue
            elif line.startswith('#### '):
                if in_list:
                    result.append(r'\end{itemize}' if list_type == 'itemize' else r'\end{enumerate}')
                    in_list = False
                title = self._escape_latex(line[5:].strip())
                result.append(f'\\subsubsection{{{title}}}')
                continue

            # 테이블
            if '|' in line and line.strip().startswith('|'):
                in_table = True
                table_rows.append(line)
                continue

            # 리스트
            if line.strip().startswith('- ') or line.strip().startswith('* '):
                if not in_list:
                    result.append(r'\begin{itemize}')
                    in_list = True
                    list_type = 'itemize'
                item = self._escape_latex(line.strip()[2:])
                item = self._convert_inline_formatting(item)
                result.append(f'    \\item {item}')
                continue

            # 번호 리스트
            numbered_match = re.match(r'^\d+\.\s+(.+)$', line.strip())
            if numbered_match:
                if not in_list:
                    result.append(r'\begin{enumerate}')
                    in_list = True
                    list_type = 'enumerate'
                item = self._escape_latex(numbered_match.group(1))
                item = self._convert_inline_formatting(item)
                result.append(f'    \\item {item}')
                continue

            # 수식 블록
            if line.strip().startswith('$$'):
                result.append(r'\begin{equation}')
                continue
            if line.strip().endswith('$$') and not line.strip().startswith('$$'):
                result.append(r'\end{equation}')
                continue

            # 일반 문단
            if in_list:
                result.append(r'\end{itemize}' if list_type == 'itemize' else r'\end{enumerate}')
                in_list = False

            # 메타데이터 라인 건너뛰기
            if line.startswith('**Topic:**') or line.startswith('**Generated:**'):
                continue
            if line.strip() == '---':
                continue

            # 인라인 포맷팅 변환
            converted_line = self._escape_latex(line)
            converted_line = self._convert_inline_formatting(converted_line)

            result.append(converted_line)

        # 마무리
        if in_list:
            result.append(r'\end{itemize}' if list_type == 'itemize' else r'\end{enumerate}')
        if in_table:
            result.append(self._convert_table(table_rows))

        return '\n'.join(result)

    def _convert_inline_formatting(self, text: str) -> str:
        """인라인 포맷팅 변환"""
        # **bold** -> \textbf{bold}
        text = re.sub(r'\*\*([^*]+)\*\*', r'\\textbf{\1}', text)

        # *italic* -> \textit{italic}
        text = re.sub(r'\*([^*]+)\*', r'\\textit{\1}', text)

        # `code` -> \texttt{code}
        text = re.sub(r'`([^`]+)`', r'\\texttt{\1}', text)

        # [text](url) -> \href{url}{text}
        text = re.sub(r'\[([^\]]+)\]\(([^)]+)\)', r'\\href{\2}{\1}', text)

        # Citation patterns: (Author et al., 2020) -> \citep{author2020}
        # 이미 \citep 또는 \citet로 변환된 것은 그대로 유지

        return text

    def _convert_table(self, rows: List[str]) -> str:
        """Markdown 테이블을 LaTeX로 변환"""
        if not rows:
            return ''

        # 헤더 행 파싱
        header_row = rows[0]
        headers = [h.strip() for h in header_row.split('|') if h.strip()]

        # 구분선 건너뛰기
        data_start = 1
        if len(rows) > 1 and re.match(r'^[\s|:-]+$', rows[1]):
            data_start = 2

        # 데이터 행
        data_rows = []
        for row in rows[data_start:]:
            cells = [c.strip() for c in row.split('|') if c.strip()]
            if cells:
                data_rows.append(cells)

        # LaTeX 테이블 생성
        num_cols = len(headers)
        col_spec = '@{}' + 'l' * num_cols + '@{}'

        result = [
            r'\begin{table}[htbp]',
            r'\centering',
            r'\caption{Table}',
            f'\\begin{{tabular}}{{{col_spec}}}',
            r'\toprule',
        ]

        # 헤더
        header_line = ' & '.join([f'\\textbf{{{self._escape_latex(h)}}}' for h in headers]) + r' \\'
        result.append(header_line)
        result.append(r'\midrule')

        # 데이터
        for row in data_rows:
            # 열 개수 맞추기
            while len(row) < num_cols:
                row.append('')
            row_line = ' & '.join([self._escape_latex(c) for c in row[:num_cols]]) + r' \\'
            result.append(row_line)

        result.extend([
            r'\bottomrule',
            r'\end{tabular}',
            r'\end{table}',
        ])

        return '\n'.join(result)

    def convert_sections_to_latex(
        self,
        title: str = "Paper Title",
        author: str = "Paper Writer Generated",
        output_filename: str = "paper.tex",
        include_abstract: bool = True,
    ) -> dict:
        """모든 섹션을 LaTeX 문서로 변환"""
        # 섹션 순서
        section_order = ["abstract", "introduction", "literature_review",
                        "methodology", "results", "discussion", "conclusion"]

        content_parts = []

        # Abstract 처리
        if include_abstract:
            abstract_content = self._read_section("abstract")
            if abstract_content:
                # Abstract에서 제목 제거하고 내용만 추출
                abstract_text = self._extract_abstract_text(abstract_content)
                content_parts.append(r'\begin{abstract}')
                content_parts.append(abstract_text)
                content_parts.append(r'\end{abstract}')
                content_parts.append('')

        # 목차
        content_parts.append(r'\tableofcontents')
        content_parts.append(r'\newpage')
        content_parts.append('')

        # 각 섹션 변환
        for section_name in section_order:
            if section_name == "abstract":
                continue  # 이미 처리됨

            section_content = self._read_section(section_name)
            if section_content:
                converted = self._convert_markdown_to_latex(section_content)
                content_parts.append(converted)
                content_parts.append('')

        # 순서에 없는 추가 섹션
        for f in self.sections_dir.glob("*.md"):
            if f.stem not in section_order:
                section_content = f.read_text(encoding='utf-8')
                converted = self._convert_markdown_to_latex(section_content)
                content_parts.append(converted)
                content_parts.append('')

        # 짧은 제목 (헤더용)
        short_title = title[:50] + "..." if len(title) > 50 else title

        # 문서 생성
        document = self.DOCUMENT_TEMPLATE % {
            "title": self._escape_latex(title),
            "short_title": self._escape_latex(short_title),
            "author": self._escape_latex(author),
            "date": datetime.now().strftime("%B %Y"),
            "content": '\n'.join(content_parts),
        }

        # 저장
        output_path = self.exports_dir / output_filename
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(document)

        return {
            "output": str(output_path),
            "size": len(document),
            "sections_included": [s for s in section_order if self._read_section(s)],
        }

    def _read_section(self, section_name: str) -> Optional[str]:
        """섹션 파일 읽기"""
        section_file = self.sections_dir / f"{section_name}.md"
        if section_file.exists():
            return section_file.read_text(encoding='utf-8')
        return None

    def _extract_abstract_text(self, abstract_content: str) -> str:
        """Abstract 마크다운에서 텍스트만 추출"""
        lines = abstract_content.split('\n')
        text_lines = []

        for line in lines:
            # 제목 건너뛰기
            if line.startswith('#'):
                continue
            # 메타데이터 건너뛰기
            if line.startswith('**') and ':' in line:
                continue
            if line.strip() == '---':
                continue
            # 영어 섹션만 (한국어 섹션 건너뛰기)
            if '한국어' in line or '키워드:' in line:
                break

            text_lines.append(line)

        # Keywords 처리
        result = '\n'.join(text_lines).strip()
        result = re.sub(r'\*\*Keywords:\*\*\s*(.+)',
                       r'\\vspace{0.5em}\n\\noindent\\textbf{Keywords:} \1', result)

        return self._escape_latex(result)

    def compile_pdf(self, tex_filename: str = "paper.tex", clean: bool = True) -> dict:
        """LaTeX를 PDF로 컴파일"""
        tex_path = self.exports_dir / tex_filename
        if not tex_path.exists():
            return {
                "success": False,
                "error": f"LaTeX file not found: {tex_path}",
            }

        # pdflatex 확인
        pdflatex = shutil.which("pdflatex")
        if not pdflatex:
            return {
                "success": False,
                "error": "pdflatex not found. Please install TeX distribution (texlive-latex-base).",
                "install_hint": "sudo apt-get install texlive-latex-base texlive-latex-extra texlive-fonts-recommended",
            }

        # bibtex 확인
        bibtex = shutil.which("bibtex")

        # 컴파일 디렉토리로 이동
        original_cwd = Path.cwd()

        try:
            import os
            os.chdir(self.exports_dir)

            base_name = tex_path.stem

            # 첫 번째 pdflatex 실행
            result1 = subprocess.run(
                ["pdflatex", "-interaction=nonstopmode", tex_filename],
                capture_output=True,
                text=True,
                timeout=120,
            )

            # bibtex 실행 (있으면)
            if bibtex and (self.exports_dir / "references.bib").exists():
                subprocess.run(
                    ["bibtex", base_name],
                    capture_output=True,
                    text=True,
                    timeout=60,
                )

                # 두 번째, 세 번째 pdflatex (참조 해결)
                subprocess.run(
                    ["pdflatex", "-interaction=nonstopmode", tex_filename],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )
                subprocess.run(
                    ["pdflatex", "-interaction=nonstopmode", tex_filename],
                    capture_output=True,
                    text=True,
                    timeout=120,
                )

            pdf_path = self.exports_dir / f"{base_name}.pdf"

            if pdf_path.exists():
                # 정리
                if clean:
                    for ext in ['.aux', '.log', '.out', '.toc', '.bbl', '.blg']:
                        aux_file = self.exports_dir / f"{base_name}{ext}"
                        if aux_file.exists():
                            aux_file.unlink()

                return {
                    "success": True,
                    "pdf_path": str(pdf_path),
                    "size": pdf_path.stat().st_size,
                }
            else:
                return {
                    "success": False,
                    "error": "PDF compilation failed",
                    "log": result1.stdout[-2000:] if result1.stdout else result1.stderr[-2000:],
                }

        except subprocess.TimeoutExpired:
            return {
                "success": False,
                "error": "Compilation timed out",
            }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }
        finally:
            os.chdir(original_cwd)

    def generate_full_paper(
        self,
        title: str = "Paper Title",
        author: str = "Paper Writer Generated",
        compile_pdf: bool = True,
    ) -> dict:
        """전체 논문 생성 워크플로우 (LaTeX + PDF)"""
        results = {
            "latex": None,
            "pdf": None,
        }

        # 1. LaTeX 변환
        latex_result = self.convert_sections_to_latex(
            title=title,
            author=author,
            output_filename="paper.tex",
        )
        results["latex"] = latex_result

        # 2. PDF 컴파일 (옵션)
        if compile_pdf:
            pdf_result = self.compile_pdf("paper.tex")
            results["pdf"] = pdf_result

        return results
