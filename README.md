# Paper Writer - 학술 논문 작성 및 인용 관리 도구

학술 논문 작성을 위한 통합 도구입니다. 실제 학술 데이터베이스에서 논문을 검색하고, 다양한 인용 스타일로 포맷팅하며, Zotero와 연동하여 서지를 관리하고, Claude Code와 통합하여 자동으로 논문을 생성합니다.

---

## 빠른 시작 가이드 (Quick Start)

Claude Code와 함께 사용하기 위한 필수 설정 단계입니다.

### 1단계: Zotero 계정 및 API 키 발급

1. **Zotero 계정 생성** (없는 경우)
   - https://www.zotero.org/user/register 에서 계정 생성

2. **API 키 발급**
   - https://www.zotero.org/settings/keys 접속
   - **"Create new private key"** 클릭
   - Key Name: `Paper Writer` (원하는 이름)
   - 권한 설정:
     - Personal Library: **Read/Write** 체크
     - **Allow library access** 체크
   - **Save Key** 클릭 후 생성된 키 복사 (한 번만 표시됨!)

3. **Library ID 확인**
   - https://www.zotero.org 로그인
   - 라이브러리 페이지 URL에서 숫자 확인:
     - `https://www.zotero.org/users/[YOUR_ID]/library` → YOUR_ID가 Library ID

### 2단계: 프로젝트 설치

```bash
# Git Clone
git clone https://github.com/your-repo/paper-writer.git
cd paper-writer

# 패키지 설치
pip install -e .
```

### 3단계: 설정 파일 작성

```bash
# 샘플 설정 파일 복사
cp config.example.yaml config.yaml

# 설정 파일 편집
nano config.yaml  # 또는 code config.yaml
```

**config.yaml** 내용:

```yaml
zotero:
  library_id: "12345678"       # 1단계에서 확인한 Library ID
  library_type: "user"         # 개인 라이브러리
  api_key: "aBcDeFgHiJkL..."   # 1단계에서 발급받은 API 키

api:
  email: "your@email.com"      # CrossRef/OpenAlex API용 (권장)
  semantic_scholar_key: null   # Semantic Scholar API 키 (선택)

export:
  default_citation_style: "apa7"
  output_dir: "./output"
```

### 4단계: Claude Code에서 사용

```bash
# Claude Code 시작
claude

# 주제 전달하여 논문 작성 시작
> Physics-Informed Neural Networks 주제로 리뷰 논문 작성해줘
```

Claude Code가 자동으로:
1. 관련 논문 검색 (Semantic Scholar, CrossRef, OpenAlex)
2. Zotero에 논문 동기화
3. 섹션별 논문 작성 (Abstract, Introduction, Literature Review, Discussion)
4. BibTeX 참고문헌 생성
5. LaTeX 변환 및 PDF 출력

---

## 전체 워크플로우 예시

```
사용자: "Transformer 아키텍처에 대한 리뷰 논문 작성해줘"

Claude Code 동작:
1. paper_full_workflow 실행 → 40개 논문 검색 & Zotero 동기화
2. workspace_write_section으로 각 섹션 작성:
   - abstract.md
   - introduction.md
   - literature_review.md
   - discussion.md
3. paper_merge_sections → full_paper.md 생성
4. paper_to_latex → paper.tex 생성
5. paper_compile_pdf → paper.pdf 출력

결과물:
- .paper_workspace/sections/*.md (마크다운 섹션들)
- .paper_workspace/full_paper.md (통합 마크다운)
- .paper_workspace/exports/references.bib (BibTeX)
- .paper_workspace/exports/paper.tex (LaTeX)
- .paper_workspace/exports/paper.pdf (PDF)
- .paper_workspace/viewer.html (인터랙티브 뷰어)
```

---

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

### 🤖 논문 작성 워크플로우
- 주제 기반 자동 논문 검색
- 섹션 구조 자동 제안
- 마크다운 섹션 작성 및 병합
- LaTeX 변환 (학술 형식)
- PDF 자동 컴파일

---

## MCP 도구 목록

### 기본 도구
| 도구 | 설명 |
|------|------|
| `search_papers` | 학술 데이터베이스에서 논문 검색 |
| `get_paper_by_doi` | DOI로 논문 상세 정보 조회 |
| `format_citation` | 다양한 스타일로 인용 포맷팅 |
| `generate_bibtex` | BibTeX 엔트리 생성 |
| `search_and_cite` | 검색 + 인용 포맷팅 원스텝 |

### 워크스페이스 도구
| 도구 | 설명 |
|------|------|
| `workspace_init` | 워크스페이스 초기화 |
| `workspace_add_paper` | 논문 추가 |
| `workspace_write_section` | 섹션 작성 |
| `workspace_export` | BibTeX/참고문헌 내보내기 |
| `workspace_sync_zotero` | Zotero 동기화 |
| `workspace_integrated_search` | 통합 검색 워크플로우 |

### 논문 작성 워크플로우 도구
| 도구 | 설명 |
|------|------|
| `paper_set_topic` | 논문 주제 설정 및 섹션 제안 |
| `paper_get_sections` | 섹션 템플릿 및 작성 가이드 |
| `paper_get_status` | 논문 작성 진행 현황 |
| `paper_merge_sections` | 모든 섹션을 단일 파일로 병합 |
| `paper_to_latex` | LaTeX 형식으로 변환 |
| `paper_compile_pdf` | PDF 컴파일 |
| `paper_full_workflow` | 전체 워크플로우 (검색→Zotero→뷰어) |
| `paper_export_all` | 모든 형식으로 내보내기 (MD+LaTeX+PDF) |

---

## 설치

### pip 설치

```bash
pip install paper-writer
```

### 소스 설치

```bash
git clone https://github.com/your-repo/paper-writer.git
cd paper-writer
pip install -e .
```

### PDF 컴파일을 위한 TeX 설치 (선택)

```bash
# Ubuntu/Debian
sudo apt-get install texlive-latex-base texlive-latex-extra texlive-fonts-recommended

# macOS
brew install --cask mactex-no-gui

# Windows
# MiKTeX 또는 TeX Live 설치
```

---

## 설정 (Configuration)

### 설정 파일 형식 (YAML)

```yaml
# config.yaml
zotero:
  library_id: "12345678"       # Zotero 라이브러리 ID
  library_type: "user"         # "user" 또는 "group"
  api_key: "xxxxxxxxxxxx"      # Zotero API 키

api:
  semantic_scholar_key: null   # Semantic Scholar API (선택)
  scite_api_key: null          # Scite.ai API (선택)
  email: "your@email.com"      # CrossRef/OpenAlex용 이메일 (권장)

export:
  default_citation_style: "apa7"
  output_dir: "./output"
```

### 환경변수 (대안)

설정 파일 대신 환경변수 사용 가능:

```bash
export ZOTERO_LIBRARY_ID="12345678"
export ZOTERO_API_KEY="your_api_key"
export SEMANTIC_SCHOLAR_API_KEY="your_key"
export PAPER_WRITER_EMAIL="your@email.com"
```

**우선순위**: 환경변수 > config.yaml > 기본값

### 설정 파일 위치

자동 탐색 순서:
1. `./config.yaml` (현재 디렉토리)
2. `./paper_writer.yaml`
3. `~/.config/paper_writer/config.yaml` (홈 디렉토리)

---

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
```

---

## CLI 사용

```bash
# 논문 검색
paper-writer search "transformer attention mechanism" --limit 20

# DOI로 조회
paper-writer doi "10.48550/arXiv.1706.03762"

# 인용 포맷팅
paper-writer cite references.json --style apa7

# Zotero 동기화
paper-writer zotero-sync --collection "My Research"
```

---

## Claude Code MCP 설정

### 자동 설정 (권장)

프로젝트에 포함된 `mcp.json`이 자동으로 MCP 서버를 설정합니다.

### 수동 설정

```bash
claude mcp add paper-writer paper-writer-mcp
```

### 권한 자동 승인

`.claude/settings.json`:

```json
{
  "permissions": {
    "allow": ["mcp__paper-writer__*"]
  }
}
```

---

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
      "authors": [{"family_name": "Smith", "given_name": "John"}],
      "year": 2023,
      "doi": "10.1234/example",
      "journal": "Journal Name",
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

---

## Zotero 플러그인 호환성

| 플러그인 | 기능 | 호환성 |
|---------|------|--------|
| Better BibTeX | 인용 키 관리 | ✅ 완전 호환 |
| Zotero MCP | AI 비서 | ✅ 지원 |
| Scite Plugin | 인용 분석 | ✅ v2.0+ |
| ZotMoov/Attanger | 파일 관리 | ✅ 권장 |

---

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

---

## 라이선스

MIT License

---

## 참고 자료

- [Semantic Scholar API](https://api.semanticscholar.org/)
- [CrossRef API](https://api.crossref.org/)
- [OpenAlex API](https://docs.openalex.org/)
- [Zotero Web API](https://www.zotero.org/support/dev/web_api/v3/start)
- [CSL (Citation Style Language)](https://citationstyles.org/)
