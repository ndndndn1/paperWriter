"""로컬 파일 저장소 관리

문제점 및 해결책:
1. 중복 저장 → DOI/제목 기반 중복 제거
2. 파일 형식 → JSON Lines (.jsonl) + 인덱스 파일
3. 동시 접근 → 원자적 파일 쓰기 (임시 파일 사용)
4. 대용량 처리 → 프로젝트별 분리 + 스트리밍 읽기
5. 검색 효율 → 인덱스 파일로 빠른 조회
6. 상태 추적 → 메타데이터 파일
"""

from paper_writer.storage.workspace import PaperWorkspace
from paper_writer.storage.index import PaperIndex
from paper_writer.storage.viewer import WorkspaceViewer, generate_workspace_viewer

__all__ = ["PaperWorkspace", "PaperIndex", "WorkspaceViewer", "generate_workspace_viewer"]
