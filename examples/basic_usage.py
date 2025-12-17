#!/usr/bin/env python3
"""
Paper Writer 기본 사용 예제

이 예제는 Paper Writer의 주요 기능을 보여줍니다:
1. 논문 검색
2. 참고문헌 관리
3. 인용 스타일 포맷팅
4. 관계 시각화
"""

from paper_writer.search.paper_search import PaperSearcher
from paper_writer.citation.formatter import CitationFormatter
from paper_writer.citation.styles import CitationStyle
from paper_writer.citation.bibtex import BibTeXGenerator
from paper_writer.models import Bibliography, RelationType, Paper, Author
from paper_writer.visualization.relationship import RelationshipVisualizer


def main():
    print("=" * 60)
    print("Paper Writer 사용 예제")
    print("=" * 60)

    # 1. 논문 검색
    print("\n1. 논문 검색")
    print("-" * 40)

    searcher = PaperSearcher(email="example@email.com")

    # 키워드로 검색
    print("'transformer attention' 검색 중...")
    papers = searcher.search("transformer attention mechanism", limit=5)

    print(f"\n검색 결과: {len(papers)}개 논문")
    for i, paper in enumerate(papers, 1):
        authors = ", ".join([a.family_name for a in paper.authors[:2]])
        print(f"  {i}. {paper.title[:50]}...")
        print(f"     {authors} ({paper.year}) - 인용: {paper.citation_count}")

    # 2. 참고문헌 목록 구축
    print("\n2. 참고문헌 목록 구축")
    print("-" * 40)

    bibliography = Bibliography()

    # 샘플 논문 추가 (실제 데이터)
    sample_papers = [
        Paper(
            title="Attention Is All You Need",
            authors=[
                Author(family_name="Vaswani", given_name="Ashish"),
                Author(family_name="Shazeer", given_name="Noam"),
            ],
            year=2017,
            doi="10.48550/arXiv.1706.03762",
            journal="Advances in Neural Information Processing Systems",
            citation_count=90000
        ),
        Paper(
            title="BERT: Pre-training of Deep Bidirectional Transformers for Language Understanding",
            authors=[
                Author(family_name="Devlin", given_name="Jacob"),
                Author(family_name="Chang", given_name="Ming-Wei"),
            ],
            year=2019,
            doi="10.18653/v1/N19-1423",
            journal="Proceedings of NAACL-HLT",
            citation_count=70000
        ),
    ]

    # 관계와 함께 추가
    ref1 = bibliography.add_citation(sample_papers[0], RelationType.SUPPORTS, "Transformer 기반 연구")
    ref2 = bibliography.add_citation(sample_papers[1], RelationType.EXTENDS, "BERT 사전학습")

    print(f"참고문헌 {len(bibliography.citations)}개 추가됨")
    print(f"  [{ref1}] {sample_papers[0].title}")
    print(f"  [{ref2}] {sample_papers[1].title}")

    # 3. 인용 스타일 포맷팅
    print("\n3. 인용 스타일 포맷팅")
    print("-" * 40)

    styles = [
        (CitationStyle.APA7, "APA 7th"),
        (CitationStyle.IEEE, "IEEE"),
        (CitationStyle.MLA9, "MLA 9th"),
    ]

    paper = sample_papers[0]

    for style, name in styles:
        formatter = CitationFormatter(style)
        print(f"\n{name}:")
        print(f"  본문 인용: {formatter.format_in_text(paper)}")
        print(f"  참고문헌: {formatter.format_bibliography_entry(paper)[:80]}...")

    # 4. BibTeX 생성
    print("\n4. BibTeX 생성")
    print("-" * 40)

    bib_gen = BibTeXGenerator()
    bibtex = bib_gen.generate_entry(paper)
    print(bibtex)

    # 5. 관계 시각화
    print("\n5. 관계 시각화")
    print("-" * 40)

    # 메인 논문 설정
    my_paper = Paper(
        title="딥러닝 기반 자연어 처리 연구",
        authors=[Author(family_name="김", given_name="연구")],
        year=2024
    )

    visualizer = RelationshipVisualizer()
    visualizer.set_main_paper(my_paper)
    visualizer.load_from_bibliography(bibliography, my_paper)

    # 텍스트 출력
    print(visualizer.render_text())

    # HTML 그래프 생성
    html_path = "./output/relationship_graph.html"
    try:
        import os
        os.makedirs("./output", exist_ok=True)
        visualizer.render_html(html_path)
        print(f"\nHTML 그래프 저장됨: {html_path}")
    except Exception as e:
        print(f"\nHTML 저장 오류: {e}")

    # 6. 전체 참고문헌 출력
    print("\n6. 전체 참고문헌 (APA 스타일)")
    print("-" * 40)

    formatter = CitationFormatter(CitationStyle.APA7)
    print(formatter.format_bibliography(bibliography))

    print("\n" + "=" * 60)
    print("예제 완료!")
    print("=" * 60)


if __name__ == "__main__":
    main()
