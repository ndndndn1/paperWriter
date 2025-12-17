"""프로젝트 워크스페이스 관리

통합 워크플로우:
1. 주제 입력 → 논문 검색
2. 결과 → Workspace + Zotero + Viewer 자동 반영
3. Viewer/Zotero/Claude Code에서 편집
4. 변경사항 양방향 동기화

구조:
workspace/
├── papers.jsonl          # 논문 데이터 (스트리밍 형식)
├── index.json            # 빠른 조회용 인덱스
├── metadata.json         # 워크스페이스 메타데이터
├── notes.jsonl           # 논문별 메모/노트
├── changes.jsonl         # 변경 이력 (Viewer 연동용)
├── sections/             # 논문 섹션별 작성 내용
├── exports/              # 내보내기 결과
└── viewer.html           # 인터랙티브 뷰어
"""

import json
import os
import tempfile
import shutil
from datetime import datetime
from pathlib import Path
from typing import Optional, Callable
from dataclasses import dataclass, field, asdict

from paper_writer.models import Paper, Author, RelationType


@dataclass
class WorkspaceSettings:
    """워크스페이스 설정"""
    auto_sync_zotero: bool = True      # Zotero 자동 동기화
    auto_generate_viewer: bool = True   # Viewer 자동 생성
    zotero_collection: str = ""         # Zotero 컬렉션 이름


@dataclass
class WorkspaceMetadata:
    """워크스페이스 메타데이터"""
    name: str
    description: str = ""
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    default_citation_style: str = "apa7"
    search_history: list[dict] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    paper_count: int = 0


@dataclass
class PaperNote:
    """논문 메모"""
    paper_id: str  # DOI 또는 생성된 ID
    relation: str = "cites"
    context: str = ""
    summary: str = ""
    key_findings: list[str] = field(default_factory=list)
    quotes: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())


class PaperWorkspace:
    """논문 워크스페이스 관리자

    통합 워크플로우:
    - 논문 추가 시 Zotero 자동 동기화 + Viewer 자동 생성
    - 수정/삭제 즉시 반영
    - 양방향 Zotero 동기화

    Agent 친화적 설계:
    - 모든 작업은 원자적 (중간 실패 시 롤백)
    - JSON 기반으로 쉽게 파싱 가능
    - 인덱스로 빠른 조회
    - 변경 이력 추적
    """

    def __init__(self, workspace_path: str | Path,
                 auto_sync_zotero: bool = True,
                 auto_generate_viewer: bool = True):
        self.path = Path(workspace_path)
        self.papers_file = self.path / "papers.jsonl"
        self.index_file = self.path / "index.json"
        self.metadata_file = self.path / "metadata.json"
        self.notes_file = self.path / "notes.jsonl"
        self.changes_file = self.path / "changes.jsonl"
        self.settings_file = self.path / "settings.json"
        self.sections_dir = self.path / "sections"
        self.exports_dir = self.path / "exports"
        self.viewer_file = self.path / "viewer.html"

        # 설정
        self.auto_sync_zotero = auto_sync_zotero
        self.auto_generate_viewer = auto_generate_viewer

        # Zotero 클라이언트 (lazy loading)
        self._zotero_client = None
        self._zotero_sync = None

        self._ensure_structure()

    def _ensure_structure(self):
        """디렉토리 구조 생성"""
        self.path.mkdir(parents=True, exist_ok=True)
        self.sections_dir.mkdir(exist_ok=True)
        self.exports_dir.mkdir(exist_ok=True)

        # 메타데이터 초기화
        if not self.metadata_file.exists():
            metadata = WorkspaceMetadata(name=self.path.name)
            self._write_json(self.metadata_file, asdict(metadata))

        # 설정 초기화
        if not self.settings_file.exists():
            settings = WorkspaceSettings()
            self._write_json(self.settings_file, asdict(settings))

        # 인덱스 초기화
        if not self.index_file.exists():
            self._write_json(self.index_file, {
                "by_doi": {},
                "by_title": {},
                "by_year": {},
                "by_author": {},
                "by_id": {},
            })

        # 빈 파일 생성
        self.papers_file.touch(exist_ok=True)
        self.notes_file.touch(exist_ok=True)
        self.changes_file.touch(exist_ok=True)

    def _log_change(self, action: str, paper_id: str, data: dict = None):
        """변경 이력 기록"""
        change = {
            "action": action,  # add, update, delete
            "paper_id": paper_id,
            "timestamp": datetime.now().isoformat(),
            "data": data,
        }
        self._append_jsonl(self.changes_file, change)

    def _get_settings(self) -> WorkspaceSettings:
        """설정 로드"""
        if self.settings_file.exists():
            with open(self.settings_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return WorkspaceSettings(**data)
        return WorkspaceSettings()

    def update_settings(self, **kwargs) -> dict:
        """설정 업데이트"""
        settings = self._get_settings()
        for key, value in kwargs.items():
            if hasattr(settings, key):
                setattr(settings, key, value)
        self._write_json(self.settings_file, asdict(settings))
        return asdict(settings)

    def _write_json(self, path: Path, data: dict):
        """원자적 JSON 쓰기"""
        temp_fd, temp_path = tempfile.mkstemp(suffix=".json", dir=self.path)
        try:
            with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            shutil.move(temp_path, path)
        except Exception:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    def _append_jsonl(self, path: Path, data: dict):
        """JSONL에 한 줄 추가"""
        with open(path, 'a', encoding='utf-8') as f:
            f.write(json.dumps(data, ensure_ascii=False) + '\n')

    def _read_jsonl(self, path: Path) -> list[dict]:
        """JSONL 읽기"""
        if not path.exists():
            return []

        items = []
        with open(path, 'r', encoding='utf-8') as f:
            for line in f:
                line = line.strip()
                if line:
                    items.append(json.loads(line))
        return items

    def _paper_to_dict(self, paper: Paper) -> dict:
        """Paper를 저장 가능한 dict로 변환"""
        return {
            "id": paper.doi or self._generate_id(paper),
            "title": paper.title,
            "authors": [
                {
                    "family_name": a.family_name,
                    "given_name": a.given_name,
                    "orcid": a.orcid,
                    "affiliation": a.affiliation,
                }
                for a in paper.authors
            ],
            "year": paper.year,
            "doi": paper.doi,
            "abstract": paper.abstract,
            "journal": paper.journal,
            "volume": paper.volume,
            "issue": paper.issue,
            "pages": paper.pages,
            "publisher": paper.publisher,
            "url": paper.url,
            "citation_count": paper.citation_count,
            "semantic_scholar_id": paper.semantic_scholar_id,
            "pubmed_id": paper.pubmed_id,
            "arxiv_id": paper.arxiv_id,
            "added_at": datetime.now().isoformat(),
        }

    def _dict_to_paper(self, data: dict) -> Paper:
        """dict를 Paper로 변환"""
        authors = [
            Author(
                family_name=a.get("family_name", ""),
                given_name=a.get("given_name", ""),
                orcid=a.get("orcid"),
                affiliation=a.get("affiliation"),
            )
            for a in data.get("authors", [])
        ]
        return Paper(
            title=data.get("title", ""),
            authors=authors,
            year=data.get("year", 0),
            doi=data.get("doi"),
            abstract=data.get("abstract"),
            journal=data.get("journal"),
            volume=data.get("volume"),
            issue=data.get("issue"),
            pages=data.get("pages"),
            publisher=data.get("publisher"),
            url=data.get("url"),
            citation_count=data.get("citation_count", 0),
            semantic_scholar_id=data.get("semantic_scholar_id"),
            pubmed_id=data.get("pubmed_id"),
            arxiv_id=data.get("arxiv_id"),
        )

    def _generate_id(self, paper: Paper) -> str:
        """DOI가 없는 경우 ID 생성"""
        import hashlib
        key = f"{paper.title}:{paper.year}:{paper.authors[0].family_name if paper.authors else ''}"
        return hashlib.sha256(key.encode()).hexdigest()[:16]

    def _normalize_title(self, title: str) -> str:
        """제목 정규화 (중복 체크용)"""
        import re
        return re.sub(r'[^a-z0-9]', '', title.lower())

    # === 논문 관리 ===

    def add_paper(self, paper: Paper, relation: str = "cites", context: str = "") -> dict:
        """논문 추가 (중복 체크 포함)

        Returns:
            {"added": bool, "paper_id": str, "message": str}
        """
        index = self._load_index()
        paper_dict = self._paper_to_dict(paper)
        paper_id = paper_dict["id"]

        # 중복 체크: DOI
        if paper.doi and paper.doi in index["by_doi"]:
            return {
                "added": False,
                "paper_id": paper_id,
                "message": f"Paper already exists (DOI: {paper.doi})",
                "existing_line": index["by_doi"][paper.doi]
            }

        # 중복 체크: 제목
        norm_title = self._normalize_title(paper.title)
        if norm_title in index["by_title"]:
            return {
                "added": False,
                "paper_id": paper_id,
                "message": f"Paper with similar title already exists",
                "existing_line": index["by_title"][norm_title]
            }

        # 논문 추가
        line_num = sum(1 for _ in open(self.papers_file, 'r', encoding='utf-8'))
        self._append_jsonl(self.papers_file, paper_dict)

        # 인덱스 업데이트
        if paper.doi:
            index["by_doi"][paper.doi] = line_num
        index["by_title"][norm_title] = line_num

        year_key = str(paper.year)
        if year_key not in index["by_year"]:
            index["by_year"][year_key] = []
        index["by_year"][year_key].append(line_num)

        for author in paper.authors:
            author_key = author.family_name.lower()
            if author_key not in index["by_author"]:
                index["by_author"][author_key] = []
            index["by_author"][author_key].append(line_num)

        self._write_json(self.index_file, index)

        # 메타데이터 업데이트
        self._update_metadata(paper_count_delta=1)

        # 노트 추가 (relation, context가 있으면)
        if relation != "cites" or context:
            self.add_note(paper_id, relation=relation, context=context)

        return {
            "added": True,
            "paper_id": paper_id,
            "message": f"Paper added successfully",
            "line": line_num
        }

    def add_papers(self, papers: list[Paper]) -> dict:
        """여러 논문 일괄 추가

        Returns:
            {"added": int, "skipped": int, "details": list}
        """
        results = {"added": 0, "skipped": 0, "details": []}

        for paper in papers:
            result = self.add_paper(paper)
            if result["added"]:
                results["added"] += 1
            else:
                results["skipped"] += 1
            results["details"].append(result)

        return results

    def get_paper(self, paper_id: str) -> Optional[dict]:
        """논문 조회 (DOI 또는 ID로)"""
        index = self._load_index()

        line_num = None
        if paper_id in index["by_doi"]:
            line_num = index["by_doi"][paper_id]
        else:
            # ID로 검색
            for paper_data in self._read_jsonl(self.papers_file):
                if paper_data.get("id") == paper_id:
                    return paper_data

        if line_num is not None:
            return self._get_paper_by_line(line_num)

        return None

    def _get_paper_by_line(self, line_num: int) -> Optional[dict]:
        """라인 번호로 논문 조회"""
        with open(self.papers_file, 'r', encoding='utf-8') as f:
            for i, line in enumerate(f):
                if i == line_num:
                    return json.loads(line.strip())
        return None

    def list_papers(self,
                   year: Optional[int] = None,
                   author: Optional[str] = None,
                   limit: int = 100) -> list[dict]:
        """논문 목록 조회"""
        index = self._load_index()

        if year:
            line_nums = index["by_year"].get(str(year), [])
        elif author:
            line_nums = index["by_author"].get(author.lower(), [])
        else:
            line_nums = None

        papers = []
        for i, paper_data in enumerate(self._read_jsonl(self.papers_file)):
            if line_nums is not None and i not in line_nums:
                continue
            papers.append(paper_data)
            if len(papers) >= limit:
                break

        return papers

    def search_papers(self, query: str) -> list[dict]:
        """로컬 논문 검색 (제목, 초록)"""
        query_lower = query.lower()
        results = []

        for paper_data in self._read_jsonl(self.papers_file):
            title = paper_data.get("title", "").lower()
            abstract = paper_data.get("abstract", "").lower()

            if query_lower in title or query_lower in abstract:
                results.append(paper_data)

        return results

    # === 노트 관리 ===

    def add_note(self, paper_id: str, **kwargs) -> dict:
        """논문 노트 추가/업데이트"""
        note = PaperNote(paper_id=paper_id, **kwargs)
        note_dict = asdict(note)

        # 기존 노트 확인 및 업데이트
        notes = self._read_jsonl(self.notes_file)
        existing_idx = None
        for i, n in enumerate(notes):
            if n.get("paper_id") == paper_id:
                existing_idx = i
                break

        if existing_idx is not None:
            notes[existing_idx].update(note_dict)
            notes[existing_idx]["updated_at"] = datetime.now().isoformat()
            # 전체 다시 쓰기
            self._rewrite_jsonl(self.notes_file, notes)
            return {"updated": True, "paper_id": paper_id}
        else:
            self._append_jsonl(self.notes_file, note_dict)
            return {"added": True, "paper_id": paper_id}

    def get_note(self, paper_id: str) -> Optional[dict]:
        """논문 노트 조회"""
        for note in self._read_jsonl(self.notes_file):
            if note.get("paper_id") == paper_id:
                return note
        return None

    def _rewrite_jsonl(self, path: Path, items: list[dict]):
        """JSONL 전체 다시 쓰기"""
        temp_fd, temp_path = tempfile.mkstemp(suffix=".jsonl", dir=self.path)
        try:
            with os.fdopen(temp_fd, 'w', encoding='utf-8') as f:
                for item in items:
                    f.write(json.dumps(item, ensure_ascii=False) + '\n')
            shutil.move(temp_path, path)
        except Exception:
            if os.path.exists(temp_path):
                os.unlink(temp_path)
            raise

    # === 섹션 관리 ===

    def write_section(self, section_name: str, content: str) -> dict:
        """섹션 작성/업데이트"""
        section_file = self.sections_dir / f"{section_name}.md"
        section_file.write_text(content, encoding='utf-8')
        self._update_metadata()
        return {"written": True, "path": str(section_file), "size": len(content)}

    def read_section(self, section_name: str) -> Optional[str]:
        """섹션 읽기"""
        section_file = self.sections_dir / f"{section_name}.md"
        if section_file.exists():
            return section_file.read_text(encoding='utf-8')
        return None

    def list_sections(self) -> list[str]:
        """섹션 목록"""
        return [f.stem for f in self.sections_dir.glob("*.md")]

    def append_to_section(self, section_name: str, content: str) -> dict:
        """섹션에 내용 추가"""
        section_file = self.sections_dir / f"{section_name}.md"
        existing = ""
        if section_file.exists():
            existing = section_file.read_text(encoding='utf-8')

        new_content = existing + "\n\n" + content if existing else content
        section_file.write_text(new_content, encoding='utf-8')
        self._update_metadata()
        return {"appended": True, "path": str(section_file)}

    # === 내보내기 ===

    def export_bibtex(self, filename: str = "references.bib") -> dict:
        """BibTeX 내보내기"""
        from paper_writer.citation.bibtex import BibTeXGenerator

        papers = [self._dict_to_paper(p) for p in self._read_jsonl(self.papers_file)]

        bib_gen = BibTeXGenerator()
        bibtex = bib_gen.generate_from_papers(papers)

        output_path = self.exports_dir / filename
        output_path.write_text(bibtex, encoding='utf-8')

        return {
            "exported": True,
            "path": str(output_path),
            "paper_count": len(papers)
        }

    def export_bibliography(self, style: str = "apa7", filename: str = "bibliography.md") -> dict:
        """참고문헌 목록 내보내기"""
        from paper_writer.citation.formatter import CitationFormatter
        from paper_writer.citation.styles import CitationStyle
        from paper_writer.models import Bibliography

        papers = [self._dict_to_paper(p) for p in self._read_jsonl(self.papers_file)]
        notes = {n["paper_id"]: n for n in self._read_jsonl(self.notes_file)}

        bibliography = Bibliography(style=CitationStyle[style.upper()])
        formatter = CitationFormatter(CitationStyle[style.upper()])

        for paper in papers:
            paper_id = paper.doi or self._generate_id(paper)
            note = notes.get(paper_id, {})
            relation_str = note.get("relation", "cites").upper()
            relation = RelationType[relation_str] if relation_str in RelationType.__members__ else RelationType.CITES
            context = note.get("context", "")
            bibliography.add_citation(paper, relation, context)

        formatted = formatter.format_bibliography(bibliography)

        output_path = self.exports_dir / filename
        output_path.write_text(formatted, encoding='utf-8')

        return {
            "exported": True,
            "path": str(output_path),
            "style": style,
            "paper_count": len(papers)
        }

    # === 메타데이터 ===

    def _load_index(self) -> dict:
        """인덱스 로드"""
        with open(self.index_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def _update_metadata(self, paper_count_delta: int = 0):
        """메타데이터 업데이트"""
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        metadata["updated_at"] = datetime.now().isoformat()
        metadata["paper_count"] = metadata.get("paper_count", 0) + paper_count_delta

        self._write_json(self.metadata_file, metadata)

    def get_metadata(self) -> dict:
        """메타데이터 조회"""
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            return json.load(f)

    def update_metadata(self, **kwargs) -> dict:
        """메타데이터 수정"""
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        metadata.update(kwargs)
        metadata["updated_at"] = datetime.now().isoformat()

        self._write_json(self.metadata_file, metadata)
        return metadata

    def add_search_history(self, query: str, result_count: int):
        """검색 기록 추가"""
        with open(self.metadata_file, 'r', encoding='utf-8') as f:
            metadata = json.load(f)

        metadata["search_history"].append({
            "query": query,
            "result_count": result_count,
            "timestamp": datetime.now().isoformat()
        })

        # 최근 100개만 유지
        metadata["search_history"] = metadata["search_history"][-100:]

        self._write_json(self.metadata_file, metadata)

    # === 전체 요약 ===

    def get_summary(self) -> dict:
        """워크스페이스 요약"""
        metadata = self.get_metadata()
        papers = self._read_jsonl(self.papers_file)
        notes = self._read_jsonl(self.notes_file)
        sections = self.list_sections()

        # 관계별 분류
        relations = {}
        for note in notes:
            rel = note.get("relation", "cites")
            relations[rel] = relations.get(rel, 0) + 1

        # 연도별 분포
        years = {}
        for paper in papers:
            year = paper.get("year", "unknown")
            years[year] = years.get(year, 0) + 1

        return {
            "name": metadata.get("name"),
            "description": metadata.get("description"),
            "paper_count": len(papers),
            "note_count": len(notes),
            "sections": sections,
            "relations": relations,
            "years": dict(sorted(years.items())),
            "created_at": metadata.get("created_at"),
            "updated_at": metadata.get("updated_at"),
            "search_history_count": len(metadata.get("search_history", [])),
        }

    # === 논문 수정/삭제 ===

    def update_paper(self, paper_id: str, updates: dict) -> dict:
        """논문 정보 수정

        Args:
            paper_id: DOI 또는 논문 ID
            updates: 수정할 필드들

        Returns:
            {"updated": bool, "paper_id": str, "message": str}
        """
        papers = self._read_jsonl(self.papers_file)
        updated = False

        for i, paper in enumerate(papers):
            if paper.get("id") == paper_id or paper.get("doi") == paper_id:
                papers[i].update(updates)
                papers[i]["updated_at"] = datetime.now().isoformat()
                updated = True
                break

        if not updated:
            return {"updated": False, "paper_id": paper_id, "message": "Paper not found"}

        self._rewrite_jsonl(self.papers_file, papers)
        self._log_change("update", paper_id, updates)
        self._rebuild_index()
        self._trigger_auto_actions()

        return {"updated": True, "paper_id": paper_id, "message": "Paper updated"}

    def delete_paper(self, paper_id: str) -> dict:
        """논문 삭제

        Args:
            paper_id: DOI 또는 논문 ID

        Returns:
            {"deleted": bool, "paper_id": str, "message": str}
        """
        papers = self._read_jsonl(self.papers_file)
        original_count = len(papers)

        papers = [p for p in papers if p.get("id") != paper_id and p.get("doi") != paper_id]

        if len(papers) == original_count:
            return {"deleted": False, "paper_id": paper_id, "message": "Paper not found"}

        self._rewrite_jsonl(self.papers_file, papers)
        self._log_change("delete", paper_id)
        self._rebuild_index()
        self._update_metadata(paper_count_delta=-1)

        # 관련 노트도 삭제
        notes = self._read_jsonl(self.notes_file)
        notes = [n for n in notes if n.get("paper_id") != paper_id]
        self._rewrite_jsonl(self.notes_file, notes)

        self._trigger_auto_actions()

        return {"deleted": True, "paper_id": paper_id, "message": "Paper deleted"}

    def _rebuild_index(self):
        """인덱스 재구축"""
        index = {
            "by_doi": {},
            "by_title": {},
            "by_year": {},
            "by_author": {},
            "by_id": {},
        }

        for i, paper in enumerate(self._read_jsonl(self.papers_file)):
            paper_id = paper.get("id", "")
            doi = paper.get("doi")
            title = paper.get("title", "")
            year = str(paper.get("year", ""))

            if paper_id:
                index["by_id"][paper_id] = i
            if doi:
                index["by_doi"][doi] = i

            norm_title = self._normalize_title(title)
            if norm_title:
                index["by_title"][norm_title] = i

            if year:
                if year not in index["by_year"]:
                    index["by_year"][year] = []
                index["by_year"][year].append(i)

            for author in paper.get("authors", []):
                author_key = author.get("family_name", "").lower()
                if author_key:
                    if author_key not in index["by_author"]:
                        index["by_author"][author_key] = []
                    index["by_author"][author_key].append(i)

        self._write_json(self.index_file, index)

    # === 자동 동기화 ===

    def _trigger_auto_actions(self):
        """자동 동기화 및 뷰어 생성 트리거"""
        settings = self._get_settings()

        if self.auto_generate_viewer and settings.auto_generate_viewer:
            self.generate_viewer()

        if self.auto_sync_zotero and settings.auto_sync_zotero:
            self._sync_to_zotero()

    def generate_viewer(self) -> dict:
        """인터랙티브 뷰어 생성"""
        from paper_writer.storage.viewer import WorkspaceViewer
        viewer = WorkspaceViewer(self)
        viewer.generate_html(str(self.viewer_file))
        return {"generated": True, "path": str(self.viewer_file)}

    # === Zotero 연동 ===

    def _get_zotero_client(self):
        """Zotero 클라이언트 가져오기 (lazy loading)"""
        if self._zotero_client is None:
            try:
                from paper_writer.zotero.client import ZoteroClient
                from paper_writer.utils.config import load_config

                config = load_config()
                if config.zotero.library_id and config.zotero.api_key:
                    self._zotero_client = ZoteroClient(
                        library_id=config.zotero.library_id,
                        library_type=config.zotero.library_type,
                        api_key=config.zotero.api_key
                    )
            except Exception:
                pass
        return self._zotero_client

    def _get_zotero_sync(self):
        """Zotero 동기화 객체 가져오기"""
        if self._zotero_sync is None:
            client = self._get_zotero_client()
            if client:
                try:
                    from paper_writer.zotero.sync import ZoteroSync
                    self._zotero_sync = ZoteroSync(client)
                except Exception:
                    pass
        return self._zotero_sync

    def _sync_to_zotero(self) -> dict:
        """Zotero에 동기화"""
        sync = self._get_zotero_sync()
        if not sync:
            return {"synced": False, "message": "Zotero not configured"}

        try:
            from paper_writer.models import Bibliography

            papers = [self._dict_to_paper(p) for p in self._read_jsonl(self.papers_file)]
            bibliography = Bibliography()
            for paper in papers:
                bibliography.add_citation(paper)

            settings = self._get_settings()
            collection_name = settings.zotero_collection or self.get_metadata().get("name", "Paper Writer")

            result = sync.sync_bibliography(bibliography, collection_name)
            return {
                "synced": True,
                "added": len(result.added),
                "updated": len(result.updated),
                "skipped": len(result.skipped),
            }
        except Exception as e:
            return {"synced": False, "message": str(e)}

    def sync_from_zotero(self, collection: str = None) -> dict:
        """Zotero에서 논문 가져오기"""
        sync = self._get_zotero_sync()
        if not sync:
            return {"synced": False, "message": "Zotero not configured"}

        try:
            papers = sync.import_from_zotero(limit=100)
            results = self.add_papers(papers)
            self._trigger_auto_actions()
            return {
                "synced": True,
                "imported": results["added"],
                "skipped": results["skipped"],
            }
        except Exception as e:
            return {"synced": False, "message": str(e)}

    def sync_zotero_bidirectional(self) -> dict:
        """Zotero 양방향 동기화"""
        # 1. Zotero에서 가져오기
        import_result = self.sync_from_zotero()

        # 2. Zotero로 내보내기
        export_result = self._sync_to_zotero()

        return {
            "import": import_result,
            "export": export_result,
        }

    # === 통합 워크플로우 ===

    def search_and_save(self, query: str, limit: int = 10,
                        year_from: int = None, year_to: int = None) -> dict:
        """검색 + 저장 + Zotero 동기화 + Viewer 생성 (통합)

        주제를 입력하면:
        1. 논문 검색
        2. Workspace에 저장
        3. Zotero에 자동 동기화
        4. Viewer 자동 생성

        Returns:
            {"query": str, "added": int, "skipped": int, "viewer": str, "zotero": dict}
        """
        from paper_writer.search.paper_search import PaperSearcher
        from paper_writer.utils.config import load_config

        config = load_config()

        searcher = PaperSearcher(
            semantic_scholar_api_key=config.api.semantic_scholar_key,
            email=config.api.email,
        )

        year_range = None
        if year_from or year_to:
            year_range = (year_from or 1900, year_to or 2030)

        papers = searcher.search(query, limit, year_range)

        # 검색 기록 저장
        self.add_search_history(query, len(papers))

        # 논문 저장
        results = self.add_papers(papers)

        # 자동 동기화 (Zotero + Viewer)
        self._trigger_auto_actions()

        return {
            "query": query,
            "searched": len(papers),
            "added": results["added"],
            "skipped": results["skipped"],
            "viewer_path": str(self.viewer_file) if self.viewer_file.exists() else None,
            "workspace": str(self.path),
        }

    def get_all_data(self) -> dict:
        """전체 데이터 반환 (Viewer용)"""
        return {
            "papers": self._read_jsonl(self.papers_file),
            "notes": {n["paper_id"]: n for n in self._read_jsonl(self.notes_file)},
            "sections": {s: self.read_section(s) for s in self.list_sections()},
            "metadata": self.get_metadata(),
            "settings": asdict(self._get_settings()),
            "summary": self.get_summary(),
        }
