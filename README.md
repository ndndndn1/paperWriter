# Paper Writer - 학술 논문 작성 및 인용 관리 도구

학술 논문 작성을 위한 통합 도구입니다. 실제 학술 데이터베이스에서 논문을 검색하고, 다양한 인용 스타일로 포맷팅하며, Zotero와 연동하여 서지를 관리합니다.

## 주요 기능

### 📚 논문 검색
- **Semantic Scholar**, **CrossRef**, **OpenAlex** 통합 검색
- DOI 기반 논문 조회
- 참고문헌 및 인용 논문 추적
- 관련 논문 추천

### 📝 인용 스타일 지원
- APA 7th / 6th Edition
- MLA 9th Edition
- Chicago (Author-Date / Notes-Bibliography)
- IEEE
- Harvard
- Vancouver
- ACS (American Chemical Society)
- Nature

### 🔗 Zotero 연동
- Zotero 7 완전 호환
- Better BibTeX 스타일 키 생성
- 컬렉션 관리 및 동기화
- Zotero MCP 지원

### 📊 관계 시각화
- 논문 간 관계 분석 (지지/반박/보완)
- 인터랙티브 HTML 그래프
- Obsidian Canvas 내보내기
- Scite.ai 연동 (선택)

## 설치

```bash
pip install paper-writer
```

또는 소스에서 설치:

```bash
git clone https://github.com/your-repo/paper-writer.git
cd paper-writer
pip install -e .
```

### 필수 의존성

```bash
pip install requests httpx pydantic rich typer networkx matplotlib pyzotero bibtexparser
```

## 빠른 시작

### 1. 설정 초기화

```bash
paper-writer config --init
```

생성된 `paper_writer.json` 파일을 편집하여 API 키를 입력합니다.

### 2. 논문 검색

```bash
# 키워드로 검색
paper-writer search "transformer attention mechanism" --limit 20

# DOI로 조회
paper-writer doi "10.48550/arXiv.1706.03762"
```

### 3. 참고문헌 포맷팅

```bash
# APA 스타일로 포맷팅
paper-writer cite references.json --style apa7 --output bibliography.txt

# IEEE 스타일로 포맷팅
paper-writer cite references.json --style ieee
```

### 4. 관계 시각화

```bash
# HTML 그래프 생성
paper-writer visualize references.json --output graph.html

# 터미널 출력
paper-writer visualize references.json --format text
```

### 5. Zotero 동기화

```bash
# Zotero에서 가져오기
paper-writer zotero-sync

# 참고문헌을 Zotero로 동기화
paper-writer zotero-sync --input references.json --collection "My Research"
```

## Python API 사용

```python
from paper_writer import PaperSearcher, CitationFormatter, CitationStyle
from paper_writer.models import Bibliography, RelationType

# 논문 검색
searcher = PaperSearcher(email="your@email.com")
papers = searcher.search("deep learning NLP", limit=10)

for paper in papers:
    print(f"{paper.title} ({paper.year}) - 인용: {paper.citation_count}")

# DOI로 조회
paper = searcher.get_by_doi("10.48550/arXiv.1706.03762")

# 인용 포맷팅
formatter = CitationFormatter(CitationStyle.APA7)

# 본문 인용
print(formatter.format_in_text(paper))  # (Vaswani et al., 2017)

# 참고문헌 항목
print(formatter.format_bibliography_entry(paper))

# 참고문헌 목록 관리
bibliography = Bibliography()
ref_num = bibliography.add_citation(paper, RelationType.SUPPORTS, "Transformer 기반 연구")

# 관계 시각화
from paper_writer import RelationshipVisualizer

visualizer = RelationshipVisualizer()
visualizer.set_main_paper(my_paper)
visualizer.load_from_bibliography(bibliography, my_paper)
visualizer.render_html("graph.html")
```

## Zotero 연동

### API 키 발급

1. [Zotero Settings](https://www.zotero.org/settings/keys)에서 API 키 생성
2. Library ID 확인 (URL에서 확인 가능)

### 설정

```json
{
  "zotero": {
    "library_id": "YOUR_LIBRARY_ID",
    "library_type": "user",
    "api_key": "YOUR_API_KEY"
  }
}
```

### Zotero 7 플러그인 호환성

| 플러그인 | 기능 | 호환성 |
|---------|------|--------|
| Better BibTeX | 인용 키 관리 | ✅ 완전 호환 |
| Zotero MCP | AI 비서 | ✅ 지원 |
| Scite Plugin | 인용 분석 | ✅ v2.0+ |
| ZotMoov/Attanger | 파일 관리 | ✅ 권장 |

## 참고문헌 JSON 형식

```json
{
  "main_paper": {
    "title": "작성 중인 논문 제목",
    "authors": [{"family_name": "홍", "given_name": "길동"}],
    "year": 2024
  },
  "references": [
    {
      "title": "인용할 논문 제목",
      "authors": [
        {"family_name": "Smith", "given_name": "John"}
      ],
      "year": 2023,
      "doi": "10.1234/example",
      "journal": "Journal Name",
      "volume": "10",
      "issue": "2",
      "pages": "100-110",
      "relation": "supports",
      "context": "이 논문이 어떻게 관련되는지 설명"
    }
  ]
}
```

### 관계 유형 (relation)

- `supports`: 주장을 지지하는 논문
- `contradicts`: 반박하는 논문
- `extends`: 보완/확장하는 논문
- `related`: 관련 주제
- `cites`: 단순 인용 (기본값)

## 내보내기 형식

### Markdown

```bash
paper-writer export references.json --format markdown --output paper.md
```

### LaTeX/BibTeX

```bash
paper-writer export references.json --format latex --output paper.tex
```

### Word (DOCX)

```bash
pip install python-docx
paper-writer export references.json --format docx --output paper.docx
```

## 환경 변수

```bash
# 설정 파일 경로
export PAPER_WRITER_CONFIG=/path/to/config.json

# API 키 (설정 파일 대신 사용 가능)
export SEMANTIC_SCHOLAR_API_KEY=your_key
export ZOTERO_API_KEY=your_key
```

## 개발

```bash
# 개발 의존성 설치
pip install -e ".[dev]"

# 테스트 실행
pytest

# 린팅
ruff check src/
black src/
```

## 라이선스

MIT License

## 참고 자료

- [Semantic Scholar API](https://api.semanticscholar.org/)
- [CrossRef API](https://api.crossref.org/)
- [OpenAlex API](https://docs.openalex.org/)
- [Zotero Web API](https://www.zotero.org/support/dev/web_api/v3/start)
- [CSL (Citation Style Language)](https://citationstyles.org/)
