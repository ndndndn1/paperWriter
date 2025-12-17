# Paper Writer - AI Agent Guide

## 프로젝트 목적

**주제만 전달하면 학술 논문을 자동으로 작성하고, 실제 학술 데이터베이스의 논문들을 기반으로 근거를 제시하는 도구입니다.**

### 핵심 워크플로우

```
주제 입력 → 검색/저장/Zotero동기화/Viewer생성 (원스텝) → 확인 → 편집 (Viewer/Zotero/Claude Code) → 동기화 → 섹션 작성 → 내보내기
```

## 통합 워크플로우 (NEW)

### 원스텝 시작: `workspace_integrated_search`

**주제를 입력하면 즉시:**
1. 논문 검색
2. 워크스페이스에 저장
3. **Zotero에 자동 동기화**
4. **인터랙티브 Viewer 자동 생성**

```python
# 한 번의 호출로 모든 것이 준비됨
workspace_integrated_search(
    query="transformer attention mechanism",
    limit=20,
    workspace_name="NLP 연구"
)
# → .paper_workspace/viewer.html 열어서 즉시 확인 가능
# → Zotero에도 자동 반영됨
```

### 3가지 편집 경로

#### 1. Viewer에서 직접 편집
- `.paper_workspace/viewer.html` 열기
- 논문 추가/수정/삭제
- "변경사항 내보내기" 클릭
- Claude Code에 변경사항 파일 전달

```python
# Viewer에서 내보낸 변경사항 적용
workspace_apply_changes(changes_file="paper_changes_123.json")
# → 변경사항이 Workspace, Zotero, Viewer에 모두 반영됨
```

#### 2. Zotero에서 편집
- Zotero 앱에서 직접 편집
- Claude Code로 동기화 요청

```python
# Zotero → Workspace 동기화
workspace_sync_zotero(direction="import")
```

#### 3. Claude Code에서 직접 편집
```python
# 논문 수정
workspace_update_paper(paper_id="10.1234/example", updates={
    "title": "수정된 제목",
    "year": 2024
})

# 논문 삭제
workspace_delete_paper(paper_id="10.1234/example")
```

## 설계 방향

### 1. 즉각적인 결과 확인

- 주제 입력 → **즉시 Viewer와 Zotero에서 확인 가능**
- 검색/저장/동기화/뷰어생성이 하나의 명령으로 완료
- 대기 시간 없이 바로 편집 시작

### 2. 멀티 인터페이스 편집

- **Viewer**: 브라우저에서 시각적 편집
- **Zotero**: 익숙한 참조 관리자로 편집
- **Claude Code**: 프로그래매틱 편집
- 모든 경로에서 양방향 동기화

### 3. Agent 자유 활용

- 모든 MCP 도구는 **권한 승인 없이** 자유롭게 사용 가능
- 도구 조합으로 복잡한 연구 작업 수행
- 반복적인 검색-분석-작성 사이클 지원

### 4. 자동 동기화

- 논문 추가/수정/삭제 시 자동으로:
  - Zotero 동기화
  - Viewer 재생성
- 수동 동기화도 가능

## 워크스페이스 구조

```
.paper_workspace/
├── papers.jsonl          # 논문 데이터 (스트리밍 형식)
├── index.json            # 빠른 조회용 인덱스
├── metadata.json         # 워크스페이스 메타데이터
├── settings.json         # 자동 동기화 설정
├── notes.jsonl           # 논문별 메모/노트
├── changes.jsonl         # 변경 이력 추적
├── sections/             # 논문 섹션별 작성 내용
│   ├── introduction.md
│   ├── literature_review.md
│   ├── methods.md
│   ├── results.md
│   └── discussion.md
├── exports/              # 내보내기 결과
│   ├── references.bib
│   └── bibliography.md
└── viewer.html           # 인터랙티브 뷰어 (추가/수정/삭제 가능)
```

## MCP 도구 가이드

### 통합 워크플로우 도구 (권장)

#### workspace_integrated_search ⭐ NEW
**원스텝으로 검색 + 저장 + Zotero + Viewer**

```python
workspace_integrated_search(
    query="deep learning NLP",
    limit=20,
    year_from=2020,
    workspace_name="NLP 리뷰"
)
# 결과:
# - 논문 검색 및 저장
# - Zotero 자동 동기화
# - viewer.html 자동 생성
```

#### workspace_apply_changes ⭐ NEW
**Viewer에서 내보낸 변경사항 적용**

```python
# 파일에서 변경사항 로드
workspace_apply_changes(changes_file="paper_changes_123.json")

# 또는 직접 변경사항 전달
workspace_apply_changes(changes=[
    {"action": "add", "paper_id": "new_paper", "data": {...}},
    {"action": "update", "paper_id": "10.1234/...", "data": {...}},
    {"action": "delete", "paper_id": "10.5678/..."}
])
```

#### workspace_sync_zotero ⭐ NEW
**Zotero 양방향 동기화**

```python
# 양방향 동기화 (기본)
workspace_sync_zotero()

# Zotero → Workspace
workspace_sync_zotero(direction="import")

# Workspace → Zotero
workspace_sync_zotero(direction="export")
```

#### workspace_update_paper ⭐ NEW
**논문 메타데이터 수정**

```python
workspace_update_paper(
    paper_id="10.1234/example",
    updates={"title": "새 제목", "year": 2024}
)
```

#### workspace_delete_paper ⭐ NEW
**논문 삭제**

```python
workspace_delete_paper(paper_id="10.1234/example")
```

### 기존 도구 (계속 사용 가능)

#### workspace_init
- **용도**: 새 프로젝트 워크스페이스 생성

#### workspace_search_and_save
- **용도**: 온라인 검색 + 로컬 저장
- **자동 동기화**: Zotero + Viewer 자동 업데이트

#### workspace_add_paper
- **용도**: 단일 논문 수동 추가

#### workspace_list_papers
- **필터**: year, author로 필터링

#### workspace_add_note
- **용도**: 논문별 분석 노트 추가
- **필드**: relation, context, summary, key_findings, quotes, tags

#### workspace_write_section
- **용도**: 논문 섹션 작성 (Markdown)

#### workspace_export
- **형식**: bibtex, bibliography

#### workspace_generate_viewer
- **용도**: 인터랙티브 HTML 뷰어 생성

## Agent 권장 패턴

### 패턴 1: 원스텝 시작 (가장 빠름)

```python
# 1. 한 번에 모든 것 설정
workspace_integrated_search(
    query="attention mechanism neural network",
    limit=30,
    workspace_name="Attention 연구"
)

# 2. Viewer에서 확인 및 편집
# → .paper_workspace/viewer.html 열기

# 3. 변경사항 적용 (필요시)
workspace_apply_changes(changes_file="변경파일.json")

# 4. 섹션 작성
workspace_write_section(section="introduction", content="...")

# 5. 내보내기
workspace_export(format="bibtex")
```

### 패턴 2: 점진적 확장

```python
# 1. 초기 검색
workspace_integrated_search(query="transformer", limit=10)

# 2. 추가 검색 (자동으로 Zotero + Viewer 업데이트)
workspace_search_and_save(query="BERT language model", limit=10)
workspace_search_and_save(query="GPT architecture", limit=10)

# 3. Zotero에서 추가한 논문 동기화
workspace_sync_zotero(direction="import")

# 4. 요약 확인
workspace_summary()
```

### 패턴 3: Viewer 기반 작업

```python
# 1. 시작
workspace_integrated_search(query="연구 주제", limit=20)

# 2. Viewer에서 편집
# → 논문 추가/수정/삭제
# → "변경사항 내보내기" 클릭

# 3. 변경사항 적용
workspace_apply_changes(changes_file="paper_changes_xxx.json")

# 4. 다시 Viewer 확인
# → 새로고침하면 변경사항 반영됨
```

## 인터랙티브 Viewer 사용법

### 기능

1. **논문 추가**: "논문 추가" 버튼 클릭 → 정보 입력
2. **논문 수정**: 각 논문 카드의 ✏️ 버튼 클릭
3. **논문 삭제**: 각 논문 카드의 🗑️ 버튼 클릭
4. **검색/필터**: 상단 검색창과 관계 필터 사용
5. **변경사항 내보내기**: 헤더의 "변경사항 내보내기" 클릭

### 변경사항 흐름

```
Viewer에서 편집 → "변경사항 내보내기" → JSON 파일 다운로드
→ Claude Code에서 workspace_apply_changes 호출
→ Workspace/Zotero/Viewer 모두 업데이트
```

## 설정

### config.yaml

```yaml
zotero:
  library_id: "12345678"
  library_type: "user"
  api_key: "your_api_key"

api:
  semantic_scholar_key: null
  email: "your@email.com"

export:
  default_citation_style: "apa7"
```

### 자동 동기화 설정

```python
# 자동 동기화 끄기 (수동 제어)
workspace.update_settings(
    auto_sync_zotero=False,
    auto_generate_viewer=False
)
```

## 빠른 시작 예시

### "딥러닝 NLP 리뷰 논문 작성"

```python
# 1. 한 번에 시작
workspace_integrated_search(
    query="deep learning natural language processing review",
    limit=30,
    workspace_name="딥러닝 NLP 리뷰"
)

# 2. 추가 검색
workspace_search_and_save(query="transformer language model 2024", limit=20)
workspace_search_and_save(query="LLM efficiency optimization", limit=15)

# 3. viewer.html 열어서 확인/편집

# 4. 핵심 논문에 노트 추가
workspace_add_note(
    paper_id="10.48550/arXiv.1706.03762",
    relation="supports",
    summary="Transformer 아키텍처 제안",
    key_findings=["Self-attention 메커니즘", "병렬화 가능"],
    tags=["foundational", "transformer"]
)

# 5. 섹션 작성
workspace_write_section(section="introduction", content="""
# Introduction

자연어 처리는 Transformer의 등장으로 혁명적 변화를 겪었다 (Vaswani et al., 2017).
...
""")

# 6. 내보내기
workspace_export(format="bibtex")
workspace_export(format="bibliography", style="apa7")
```

**최종 산출물:**
- `.paper_workspace/viewer.html` - 인터랙티브 뷰어
- `.paper_workspace/sections/*.md` - 논문 각 섹션
- `.paper_workspace/exports/references.bib` - 참고문헌
- Zotero 라이브러리에 모든 논문 동기화됨

## 제약 사항

- 모든 인용은 **실제 존재하는 논문**만 사용 (생성 금지)
- 검색 결과가 없으면 사용자에게 알림
- API rate limit 고려 (대량 검색 시 딜레이)
- 워크스페이스 파일은 원자적 쓰기로 데이터 안전 보장

## 한글 PDF 작성 가이드

### 폰트 임베딩 및 띄어쓰기

한글 PDF 생성 시 **xelatex + xeCJK** 조합을 사용하여 폰트 임베딩 및 띄어쓰기를 올바르게 처리:

```latex
% !TEX program = xelatex
\usepackage{fontspec}
\usepackage{xeCJK}

% 한글 공백 유지 (필수)
\xeCJKsetup{CJKspace=true}

% 한글 폰트 설정
\setCJKmainfont[Scale=0.95]{Baekmuk Batang}
\setCJKsansfont[Scale=0.95]{UnDinaru}

% 영문 폰트 설정
\setmainfont{DejaVu Serif}
\setsansfont{DejaVu Sans}
```

**주의사항:**
- `pdflatex`은 한글 지원 불가 → `xelatex` 사용
- `lualatex`은 폰트 임베딩 문제 발생 가능 → `xelatex` 권장
- `CJKspace=true` 없으면 한글 단어 사이 띄어쓰기가 사라짐

### 컴파일 명령

```bash
xelatex -interaction=nonstopmode paper_korean.tex
xelatex -interaction=nonstopmode paper_korean.tex  # 참조 해결 위해 2회 실행
```

## 인용 스타일 가이드

### 스타일 참조 문서

인용 스타일 적용 시 **`src/paper_writer/citation/CITATION_STYLES_GUIDE.md`** 참조

### 지원 스타일 및 핵심 규칙

| 스타일 | 본문 인용 형식 | 분야 |
|--------|---------------|------|
| **IEEE** | [1], [2], [3] | 전기/전자/컴퓨터 공학 |
| **APA 7th** | (Author, Year) | 심리학/사회과학 |
| **MLA 9th** | (Author Page) | 인문학/문학 |
| **Chicago** | (Author Year) 또는 각주 | 역사/예술 |
| **Harvard** | (Author, Year) | 일반 학술/영국권 |
| **Vancouver** | (1), (2) 또는 위첨자 | 의학/생명과학 |
| **ACS** | 위첨자 ¹, ² | 화학/재료과학 |
| **Nature** | 위첨자 ¹, ² | 자연과학 |

### IEEE 스타일 적용 예시 (기본값)

**본문 인용:**
```latex
이온 주입은 반도체 제조의 핵심 공정이다 \cite{ref1}, \cite{ref2}.
PINN은 47배 가속을 달성한다 \cite{ref2}.
```

**참고문헌:**
```latex
\begin{thebibliography}{10}
\bibitem{ref1} A. Author, ``Title,'' \textit{Journal}, vol. X, pp. 1-10, 2025.
\bibitem{ref2} B. Author, ``Title,'' \textit{Journal}, 2025. doi: 10.xxxx/xxxxx.
\end{thebibliography}
```

**필수 확인사항:**
1. 본문 인용 번호 [1], [2]... = References 리스트 번호 (누락/불일치 금지)
2. 마지막 인용 번호 = References 총 개수
3. **등장 순서대로 번호 부여** (IEEE 핵심 규칙)

### IEEE 인용 번호 순서 규칙 (중요)

IEEE 스타일에서는 **본문에서 처음 등장하는 순서대로** 번호를 부여해야 한다:

```
본문 첫 등장 순서          References 순서
─────────────────────────────────────────
첫 번째 인용 → [1]         [1] 첫 번째 인용 논문
두 번째 인용 → [2]         [2] 두 번째 인용 논문
세 번째 인용 → [3]         [3] 세 번째 인용 논문
...
```

**작성 절차:**
1. 본문 작성 시 인용이 처음 등장하는 순서 기록
2. References 리스트를 등장 순서대로 재정렬
3. 본문의 모든 인용 번호를 새 순서에 맞게 수정

**예시:**
```
초록에서 [1], [2], [3] 순서로 인용 등장
→ References:
   [1] 초록에서 첫 번째로 인용된 논문
   [2] 초록에서 두 번째로 인용된 논문
   [3] 초록에서 세 번째로 인용된 논문
```

**잘못된 예:**
- 본문에서 [3]이 [1]보다 먼저 나오면 안 됨
- 번호가 순차적이지 않으면 안 됨 (예: [1], [3], [2])

## 파일 구조

```
src/paper_writer/
├── mcp_server.py      # MCP 서버 (Agent 진입점)
├── models.py          # 데이터 모델
├── storage/           # 로컬 파일 관리
│   ├── workspace.py   # 워크스페이스 관리 (자동 동기화 포함)
│   ├── index.py       # 인덱스 관리
│   └── viewer.py      # 인터랙티브 HTML 뷰어
├── search/            # 논문 검색
├── citation/          # 인용 포맷팅
├── zotero/            # Zotero 연동
├── visualization/     # 관계 시각화
└── utils/             # 설정, 내보내기
```
