"""CLI 인터페이스

Typer와 Rich를 사용한 명령줄 인터페이스입니다.
"""

from pathlib import Path
from typing import Optional
from enum import Enum

import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel
from rich.progress import Progress, SpinnerColumn, TextColumn
from rich import print as rprint

from paper_writer.models import Paper, Bibliography, RelationType
from paper_writer.citation.styles import CitationStyle
from paper_writer.citation.formatter import CitationFormatter
from paper_writer.citation.bibtex import BibTeXGenerator
from paper_writer.search.paper_search import PaperSearcher
from paper_writer.visualization.relationship import RelationshipVisualizer
from paper_writer.utils.config import load_config, save_config, create_sample_config, Config

app = typer.Typer(
    name="paper-writer",
    help="학술 논문 작성 및 인용 관리 도구",
    add_completion=False
)
console = Console()


class StyleChoice(str, Enum):
    """인용 스타일 선택"""
    apa7 = "apa7"
    apa6 = "apa6"
    mla9 = "mla9"
    chicago = "chicago"
    ieee = "ieee"
    harvard = "harvard"
    vancouver = "vancouver"


# === 검색 명령어 ===

@app.command("search")
def search_papers(
    query: str = typer.Argument(..., help="검색어"),
    limit: int = typer.Option(10, "--limit", "-n", help="최대 결과 수"),
    year_from: Optional[int] = typer.Option(None, "--from", help="시작 연도"),
    year_to: Optional[int] = typer.Option(None, "--to", help="종료 연도"),
    source: Optional[str] = typer.Option(None, "--source", "-s",
        help="검색 소스 (semantic_scholar, crossref, openalex)"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="BibTeX 출력 파일"),
):
    """
    학술 논문 검색

    여러 학술 데이터베이스에서 논문을 검색합니다.
    """
    config = load_config()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        progress.add_task("논문 검색 중...", total=None)

        searcher = PaperSearcher(
            semantic_scholar_api_key=config.api.semantic_scholar_key,
            email=config.api.email
        )

        year_range = None
        if year_from or year_to:
            year_range = (year_from or 1900, year_to or 2030)

        sources = [source] if source else None
        papers = searcher.search(query, limit, year_range, sources)

    if not papers:
        console.print("[yellow]검색 결과가 없습니다.[/yellow]")
        return

    # 결과 테이블 출력
    table = Table(title=f"검색 결과: '{query}'")
    table.add_column("#", style="dim")
    table.add_column("제목", style="cyan", max_width=50)
    table.add_column("저자", style="green")
    table.add_column("연도", style="yellow")
    table.add_column("인용", justify="right")
    table.add_column("DOI", style="dim")

    for i, paper in enumerate(papers, 1):
        authors = ", ".join([a.family_name for a in paper.authors[:3]])
        if len(paper.authors) > 3:
            authors += " et al."

        table.add_row(
            str(i),
            paper.title[:50] + "..." if len(paper.title) > 50 else paper.title,
            authors,
            str(paper.year),
            str(paper.citation_count),
            paper.doi or "-"
        )

    console.print(table)

    # BibTeX 출력
    if output:
        bib_gen = BibTeXGenerator()
        bibtex = bib_gen.generate_from_papers(papers)
        Path(output).write_text(bibtex, encoding="utf-8")
        console.print(f"\n[green]BibTeX 저장됨: {output}[/green]")


@app.command("doi")
def get_by_doi(
    doi: str = typer.Argument(..., help="논문 DOI"),
    style: StyleChoice = typer.Option(StyleChoice.apa7, "--style", "-s", help="인용 스타일"),
):
    """
    DOI로 논문 조회 및 인용 생성
    """
    config = load_config()

    with Progress(
        SpinnerColumn(),
        TextColumn("[progress.description]{task.description}"),
        console=console
    ) as progress:
        progress.add_task("논문 조회 중...", total=None)

        searcher = PaperSearcher(email=config.api.email)
        paper = searcher.get_by_doi(doi)

    if not paper:
        console.print(f"[red]DOI '{doi}'에 해당하는 논문을 찾을 수 없습니다.[/red]")
        return

    # 논문 정보 출력
    console.print(Panel(
        f"[bold cyan]{paper.title}[/bold cyan]\n\n"
        f"[green]저자:[/green] {', '.join([a.full_name for a in paper.authors])}\n"
        f"[yellow]연도:[/yellow] {paper.year}\n"
        f"[blue]저널:[/blue] {paper.journal or '-'}\n"
        f"[dim]DOI:[/dim] {paper.doi}\n"
        f"[dim]인용 수:[/dim] {paper.citation_count}",
        title="논문 정보"
    ))

    # 인용 포맷팅
    citation_style = CitationStyle[style.value.upper()]
    formatter = CitationFormatter(citation_style)

    console.print("\n[bold]인용 형식:[/bold]")
    console.print(f"  본문 내: {formatter.format_in_text(paper)}")
    console.print(f"  참고문헌: {formatter.format_bibliography_entry(paper)}")

    # BibTeX
    bib_gen = BibTeXGenerator()
    console.print(f"\n[bold]BibTeX:[/bold]")
    console.print(bib_gen.generate_entry(paper))


# === 인용 명령어 ===

@app.command("cite")
def format_citation(
    input_file: str = typer.Argument(..., help="입력 파일 (JSON 또는 BibTeX)"),
    style: StyleChoice = typer.Option(StyleChoice.apa7, "--style", "-s", help="인용 스타일"),
    output: Optional[str] = typer.Option(None, "--output", "-o", help="출력 파일"),
):
    """
    참고문헌 목록을 원하는 스타일로 포맷팅
    """
    import json

    input_path = Path(input_file)
    if not input_path.exists():
        console.print(f"[red]파일을 찾을 수 없습니다: {input_file}[/red]")
        raise typer.Exit(1)

    # JSON 파일 로드
    if input_path.suffix == ".json":
        with open(input_path, "r", encoding="utf-8") as f:
            data = json.load(f)

        # Paper 객체 생성
        from paper_writer.models import Author
        papers = []
        for item in data.get("papers", data if isinstance(data, list) else []):
            authors = [Author(**a) if isinstance(a, dict) else Author(family_name=a, given_name="")
                      for a in item.get("authors", [])]
            papers.append(Paper(
                title=item.get("title", ""),
                authors=authors,
                year=item.get("year", 0),
                doi=item.get("doi"),
                journal=item.get("journal"),
                volume=item.get("volume"),
                issue=item.get("issue"),
                pages=item.get("pages"),
            ))
    else:
        console.print("[red]현재 JSON 파일만 지원됩니다.[/red]")
        raise typer.Exit(1)

    # 참고문헌 생성
    bibliography = Bibliography(style=CitationStyle[style.value.upper()])
    for paper in papers:
        bibliography.add_citation(paper)

    # 포맷팅
    formatter = CitationFormatter(CitationStyle[style.value.upper()])
    formatted = formatter.format_bibliography(bibliography)

    if output:
        Path(output).write_text(formatted, encoding="utf-8")
        console.print(f"[green]저장됨: {output}[/green]")
    else:
        console.print(Panel(formatted, title=f"참고문헌 ({style.value.upper()})"))


# === 시각화 명령어 ===

@app.command("visualize")
def visualize_relationships(
    input_file: str = typer.Argument(..., help="참고문헌 JSON 파일"),
    output: str = typer.Option("./graph.html", "--output", "-o", help="출력 파일"),
    format: str = typer.Option("html", "--format", "-f", help="출력 형식 (html, png, json)"),
):
    """
    논문 관계를 시각화

    참고문헌 간의 관계(지지/반박/보완)를 그래프로 표시합니다.
    """
    import json

    input_path = Path(input_file)
    if not input_path.exists():
        console.print(f"[red]파일을 찾을 수 없습니다: {input_file}[/red]")
        raise typer.Exit(1)

    with open(input_path, "r", encoding="utf-8") as f:
        data = json.load(f)

    # 데이터 파싱
    from paper_writer.models import Author

    main_paper = None
    if "main_paper" in data:
        mp = data["main_paper"]
        main_paper = Paper(
            title=mp.get("title", "작성 중인 논문"),
            authors=[Author(family_name=a.get("family_name", ""), given_name=a.get("given_name", ""))
                    for a in mp.get("authors", [])],
            year=mp.get("year", 2024)
        )

    bibliography = Bibliography()
    for item in data.get("references", []):
        authors = [Author(family_name=a.get("family_name", ""), given_name=a.get("given_name", ""))
                  for a in item.get("authors", [])]

        paper = Paper(
            title=item.get("title", ""),
            authors=authors,
            year=item.get("year", 0),
            doi=item.get("doi"),
            journal=item.get("journal"),
        )

        rel_type_str = item.get("relation", "cites").lower()
        rel_type = RelationType[rel_type_str.upper()] if rel_type_str.upper() in RelationType.__members__ else RelationType.CITES

        bibliography.add_citation(paper, rel_type, item.get("context"))

    # 시각화
    visualizer = RelationshipVisualizer()
    if main_paper:
        visualizer.set_main_paper(main_paper)
    visualizer.load_from_bibliography(bibliography, main_paper)

    if format == "html":
        visualizer.render_html(output)
        console.print(f"[green]HTML 그래프 저장됨: {output}[/green]")
    elif format == "png":
        visualizer.render_matplotlib(output)
        console.print(f"[green]PNG 이미지 저장됨: {output}[/green]")
    elif format == "json":
        json_output = visualizer.graph.export_json()
        Path(output).write_text(json_output, encoding="utf-8")
        console.print(f"[green]JSON 저장됨: {output}[/green]")
    else:
        console.print(visualizer.render_text())


# === Zotero 명령어 ===

@app.command("zotero-sync")
def zotero_sync(
    collection: Optional[str] = typer.Option(None, "--collection", "-c", help="컬렉션 이름"),
    input_file: Optional[str] = typer.Option(None, "--input", "-i", help="동기화할 참고문헌 파일"),
):
    """
    Zotero와 참고문헌 동기화
    """
    config = load_config()

    if not config.zotero.library_id or not config.zotero.api_key:
        console.print("[red]Zotero 설정이 필요합니다. 'paper-writer config' 명령으로 설정하세요.[/red]")
        raise typer.Exit(1)

    from paper_writer.zotero.client import ZoteroClient
    from paper_writer.zotero.sync import ZoteroSync

    try:
        client = ZoteroClient(
            library_id=config.zotero.library_id,
            library_type=config.zotero.library_type,
            api_key=config.zotero.api_key
        )
    except ImportError:
        console.print("[red]pyzotero 패키지가 필요합니다: pip install pyzotero[/red]")
        raise typer.Exit(1)

    sync = ZoteroSync(client)

    if input_file:
        # 파일에서 동기화
        import json
        from paper_writer.models import Author

        with open(input_file, "r", encoding="utf-8") as f:
            data = json.load(f)

        bibliography = Bibliography()
        for item in data.get("references", data if isinstance(data, list) else []):
            authors = [Author(family_name=a.get("family_name", ""), given_name=a.get("given_name", ""))
                      for a in item.get("authors", [])]
            paper = Paper(
                title=item.get("title", ""),
                authors=authors,
                year=item.get("year", 0),
                doi=item.get("doi"),
            )
            bibliography.add_citation(paper)

        with Progress(
            SpinnerColumn(),
            TextColumn("[progress.description]{task.description}"),
            console=console
        ) as progress:
            progress.add_task("Zotero 동기화 중...", total=None)
            result = sync.sync_bibliography(bibliography, collection)

        console.print(f"\n[green]동기화 완료:[/green]")
        console.print(f"  추가됨: {len(result.added)}")
        console.print(f"  업데이트됨: {len(result.updated)}")
        console.print(f"  건너뜀 (중복): {len(result.skipped)}")
        if result.errors:
            console.print(f"  [red]오류: {len(result.errors)}[/red]")
    else:
        # Zotero에서 가져오기
        papers = sync.import_from_zotero(limit=50)
        console.print(f"[green]Zotero에서 {len(papers)}개 논문 로드됨[/green]")

        table = Table(title="Zotero 라이브러리")
        table.add_column("제목", style="cyan", max_width=50)
        table.add_column("저자", style="green")
        table.add_column("연도", style="yellow")

        for paper in papers[:20]:
            authors = ", ".join([a.family_name for a in paper.authors[:2]])
            table.add_row(
                paper.title[:50] + "..." if len(paper.title) > 50 else paper.title,
                authors,
                str(paper.year)
            )

        console.print(table)


# === 설정 명령어 ===

@app.command("config")
def configure(
    init: bool = typer.Option(False, "--init", help="샘플 설정 파일 생성"),
    show: bool = typer.Option(False, "--show", help="현재 설정 표시"),
):
    """
    설정 관리
    """
    if init:
        path = create_sample_config()
        console.print(f"[green]샘플 설정 파일 생성됨: {path}[/green]")
        console.print("파일을 편집하여 API 키와 Zotero 설정을 입력하세요.")
        return

    if show:
        config = load_config()
        console.print(Panel(
            f"[bold]Zotero:[/bold]\n"
            f"  Library ID: {config.zotero.library_id or '(미설정)'}\n"
            f"  Type: {config.zotero.library_type}\n"
            f"  API Key: {'****' + config.zotero.api_key[-4:] if config.zotero.api_key else '(미설정)'}\n\n"
            f"[bold]API:[/bold]\n"
            f"  Semantic Scholar: {'설정됨' if config.api.semantic_scholar_key else '(미설정)'}\n"
            f"  Scite: {'설정됨' if config.api.scite_api_key else '(미설정)'}\n"
            f"  Email: {config.api.email or '(미설정)'}\n\n"
            f"[bold]Export:[/bold]\n"
            f"  Default Style: {config.export.default_citation_style}\n"
            f"  Output Dir: {config.export.output_dir}",
            title="현재 설정"
        ))
        return

    # 대화형 설정
    console.print("[bold]Paper Writer 설정[/bold]\n")

    config = load_config()

    # Zotero 설정
    config.zotero.library_id = typer.prompt(
        "Zotero Library ID",
        default=config.zotero.library_id or ""
    )
    config.zotero.api_key = typer.prompt(
        "Zotero API Key",
        default=config.zotero.api_key or "",
        hide_input=True
    )

    # API 설정
    config.api.email = typer.prompt(
        "이메일 (API rate limit용)",
        default=config.api.email or ""
    )

    save_config(config)
    console.print("\n[green]설정이 저장되었습니다.[/green]")


# === 메인 ===

def main():
    """CLI 메인 엔트리포인트"""
    app()


if __name__ == "__main__":
    main()
