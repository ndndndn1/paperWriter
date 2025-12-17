"""Paper Generator Module

Handles the complete paper generation workflow:
- Topic-based section suggestions
- Section content generation templates
- Paper structure management
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field


@dataclass
class SectionTemplate:
    """Template for a paper section"""
    name: str
    title: str
    description: str
    required: bool = True
    order: int = 0
    subsections: List[str] = field(default_factory=list)
    prompts: List[str] = field(default_factory=list)


# 기본 학술 논문 섹션 템플릿
DEFAULT_SECTIONS = [
    SectionTemplate(
        name="abstract",
        title="Abstract",
        description="Summary of the paper including background, methods, results, and conclusions",
        required=True,
        order=0,
        prompts=[
            "What is the main research question or problem?",
            "What methods were used?",
            "What are the key findings?",
            "What are the implications?",
        ]
    ),
    SectionTemplate(
        name="introduction",
        title="Introduction",
        description="Background, motivation, problem statement, and research objectives",
        required=True,
        order=1,
        subsections=[
            "Background and Motivation",
            "Problem Statement",
            "Research Objectives",
            "Contributions",
            "Paper Organization",
        ],
        prompts=[
            "What is the broader context of this research?",
            "What problem does this research address?",
            "What are the specific research questions?",
        ]
    ),
    SectionTemplate(
        name="literature_review",
        title="Literature Review",
        description="Review of related work, theoretical foundations, and research gaps",
        required=True,
        order=2,
        subsections=[
            "Theoretical Foundations",
            "Related Work",
            "Research Gaps",
        ],
        prompts=[
            "What are the key theories and concepts?",
            "What previous work has been done?",
            "What gaps exist in current research?",
        ]
    ),
    SectionTemplate(
        name="methodology",
        title="Methodology",
        description="Research methods, data collection, and analysis procedures",
        required=False,
        order=3,
        subsections=[
            "Research Design",
            "Data Collection",
            "Analysis Methods",
        ],
        prompts=[
            "What research methodology was used?",
            "How was data collected?",
            "How was data analyzed?",
        ]
    ),
    SectionTemplate(
        name="results",
        title="Results",
        description="Research findings and experimental results",
        required=False,
        order=4,
        prompts=[
            "What are the main findings?",
            "How do results answer the research questions?",
        ]
    ),
    SectionTemplate(
        name="discussion",
        title="Discussion",
        description="Interpretation of results, implications, limitations, and future work",
        required=True,
        order=5,
        subsections=[
            "Summary of Findings",
            "Implications",
            "Limitations",
            "Future Research Directions",
            "Conclusion",
        ],
        prompts=[
            "What do the results mean?",
            "What are the practical implications?",
            "What are the limitations?",
            "What future research is needed?",
        ]
    ),
]

# 리뷰 논문용 섹션 템플릿
REVIEW_SECTIONS = [
    SectionTemplate(
        name="abstract",
        title="Abstract",
        description="Summary of the review scope, methodology, and key findings",
        required=True,
        order=0,
    ),
    SectionTemplate(
        name="introduction",
        title="Introduction",
        description="Background, motivation, and scope of the review",
        required=True,
        order=1,
        subsections=[
            "Background and Motivation",
            "Scope and Objectives",
            "Review Methodology",
            "Paper Organization",
        ],
    ),
    SectionTemplate(
        name="literature_review",
        title="Literature Review",
        description="Comprehensive analysis of reviewed papers",
        required=True,
        order=2,
        subsections=[
            "Theoretical Foundations",
            "Classification of Approaches",
            "Comparative Analysis",
            "Research Trends",
        ],
    ),
    SectionTemplate(
        name="discussion",
        title="Discussion",
        description="Synthesis, challenges, and future directions",
        required=True,
        order=3,
        subsections=[
            "Summary of Findings",
            "Strengths and Limitations",
            "Comparison with Existing Work",
            "Future Research Directions",
            "Recommendations",
            "Conclusion",
        ],
    ),
]


class PaperGenerator:
    """논문 생성 워크플로우 관리"""

    def __init__(self, workspace_path: str):
        self.workspace_path = Path(workspace_path)
        self.sections_dir = self.workspace_path / "sections"
        self.exports_dir = self.workspace_path / "exports"
        self.config_file = self.workspace_path / "paper_config.json"

        # 디렉토리 생성
        self.sections_dir.mkdir(parents=True, exist_ok=True)
        self.exports_dir.mkdir(parents=True, exist_ok=True)

        # 설정 로드
        self.config = self._load_config()

    def _load_config(self) -> dict:
        """설정 로드"""
        if self.config_file.exists():
            with open(self.config_file, 'r', encoding='utf-8') as f:
                return json.load(f)
        return {
            "title": "",
            "topic": "",
            "paper_type": "review",  # review, research, survey
            "language": "en",
            "sections": [],
            "created_at": datetime.now().isoformat(),
        }

    def _save_config(self):
        """설정 저장"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.config, f, ensure_ascii=False, indent=2)

    def set_topic(self, topic: str, title: str = "", paper_type: str = "review") -> dict:
        """논문 주제 설정"""
        self.config["topic"] = topic
        self.config["title"] = title or f"A Comprehensive Review of {topic}"
        self.config["paper_type"] = paper_type
        self._save_config()

        return {
            "topic": topic,
            "title": self.config["title"],
            "paper_type": paper_type,
        }

    def get_suggested_sections(self, paper_type: str = None) -> List[Dict[str, Any]]:
        """논문 유형에 따른 섹션 제안"""
        paper_type = paper_type or self.config.get("paper_type", "review")

        if paper_type in ("review", "survey"):
            templates = REVIEW_SECTIONS
        else:
            templates = DEFAULT_SECTIONS

        return [
            {
                "name": s.name,
                "title": s.title,
                "description": s.description,
                "required": s.required,
                "order": s.order,
                "subsections": s.subsections,
                "prompts": s.prompts,
            }
            for s in templates
        ]

    def configure_sections(self, sections: List[str]) -> dict:
        """사용할 섹션 구성"""
        self.config["sections"] = sections
        self._save_config()

        return {
            "configured_sections": sections,
            "count": len(sections),
        }

    def get_section_template(self, section_name: str) -> Optional[Dict[str, Any]]:
        """섹션 템플릿 가져오기"""
        paper_type = self.config.get("paper_type", "review")
        templates = REVIEW_SECTIONS if paper_type in ("review", "survey") else DEFAULT_SECTIONS

        for t in templates:
            if t.name == section_name:
                return {
                    "name": t.name,
                    "title": t.title,
                    "description": t.description,
                    "subsections": t.subsections,
                    "prompts": t.prompts,
                }
        return None

    def write_section(self, section_name: str, content: str) -> dict:
        """섹션 작성"""
        section_file = self.sections_dir / f"{section_name}.md"

        with open(section_file, 'w', encoding='utf-8') as f:
            f.write(content)

        return {
            "section": section_name,
            "path": str(section_file),
            "size": len(content),
            "lines": content.count('\n') + 1,
        }

    def read_section(self, section_name: str) -> Optional[str]:
        """섹션 읽기"""
        section_file = self.sections_dir / f"{section_name}.md"

        if section_file.exists():
            with open(section_file, 'r', encoding='utf-8') as f:
                return f.read()
        return None

    def list_written_sections(self) -> List[Dict[str, Any]]:
        """작성된 섹션 목록"""
        sections = []

        for f in self.sections_dir.glob("*.md"):
            stat = f.stat()
            content = f.read_text(encoding='utf-8')
            sections.append({
                "name": f.stem,
                "path": str(f),
                "size": stat.st_size,
                "lines": content.count('\n') + 1,
                "modified": datetime.fromtimestamp(stat.st_mtime).isoformat(),
            })

        return sorted(sections, key=lambda x: x["name"])

    def merge_sections(self, output_filename: str = "full_paper.md") -> dict:
        """모든 섹션을 하나의 파일로 병합"""
        paper_type = self.config.get("paper_type", "review")
        templates = REVIEW_SECTIONS if paper_type in ("review", "survey") else DEFAULT_SECTIONS

        # 섹션 순서 정의
        section_order = [t.name for t in sorted(templates, key=lambda x: x.order)]

        # 존재하는 섹션만 순서대로 병합
        merged_content = []

        # 헤더 추가
        title = self.config.get("title", "Paper Title")
        topic = self.config.get("topic", "")

        merged_content.append(f"# {title}\n")
        merged_content.append(f"**Topic:** {topic}\n")
        merged_content.append(f"**Generated:** {datetime.now().strftime('%Y-%m-%d')}\n")
        merged_content.append("---\n")

        sections_merged = []
        for section_name in section_order:
            content = self.read_section(section_name)
            if content:
                merged_content.append(content)
                merged_content.append("\n---\n")
                sections_merged.append(section_name)

        # 순서에 없는 추가 섹션
        for f in self.sections_dir.glob("*.md"):
            if f.stem not in section_order:
                content = f.read_text(encoding='utf-8')
                merged_content.append(content)
                merged_content.append("\n---\n")
                sections_merged.append(f.stem)

        # 저장
        output_path = self.workspace_path / output_filename
        full_content = "\n".join(merged_content)

        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(full_content)

        return {
            "output": str(output_path),
            "sections_merged": sections_merged,
            "total_sections": len(sections_merged),
            "size": len(full_content),
        }

    def get_paper_status(self) -> dict:
        """논문 작성 현황"""
        paper_type = self.config.get("paper_type", "review")
        suggested = self.get_suggested_sections(paper_type)
        written = self.list_written_sections()
        written_names = {s["name"] for s in written}

        required_sections = [s for s in suggested if s["required"]]
        optional_sections = [s for s in suggested if not s["required"]]

        return {
            "topic": self.config.get("topic", ""),
            "title": self.config.get("title", ""),
            "paper_type": paper_type,
            "required_sections": {
                "total": len(required_sections),
                "completed": len([s for s in required_sections if s["name"] in written_names]),
                "pending": [s["name"] for s in required_sections if s["name"] not in written_names],
            },
            "optional_sections": {
                "total": len(optional_sections),
                "completed": len([s for s in optional_sections if s["name"] in written_names]),
            },
            "written_sections": written,
            "progress_percent": (
                len([s for s in required_sections if s["name"] in written_names]) /
                len(required_sections) * 100 if required_sections else 0
            ),
        }
