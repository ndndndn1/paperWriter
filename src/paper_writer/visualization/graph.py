"""인용 그래프 모듈

논문 간의 인용 관계를 그래프로 표현합니다.
NetworkX를 사용하여 그래프 구조를 관리합니다.
"""

from typing import Optional
from dataclasses import dataclass
import json

try:
    import networkx as nx
    NETWORKX_AVAILABLE = True
except ImportError:
    NETWORKX_AVAILABLE = False

from paper_writer.models import Paper, PaperRelationship, RelationType, Bibliography


@dataclass
class NodeInfo:
    """그래프 노드 정보"""
    paper: Paper
    is_main: bool = False  # 메인 논문(작성 중인 논문)인지
    x: float = 0.0
    y: float = 0.0


@dataclass
class EdgeInfo:
    """그래프 엣지 정보"""
    source_id: str
    target_id: str
    relation_type: RelationType
    weight: float = 1.0


class CitationGraph:
    """인용 그래프 관리자"""

    # 관계 유형별 색상
    RELATION_COLORS = {
        RelationType.SUPPORTS: "#22c55e",      # 녹색 - 지지
        RelationType.CONTRADICTS: "#ef4444",   # 빨강 - 반박
        RelationType.EXTENDS: "#3b82f6",       # 파랑 - 보완
        RelationType.CITES: "#9ca3af",         # 회색 - 단순 인용
        RelationType.RELATED: "#a855f7",       # 보라 - 관련
    }

    # 관계 유형별 한글 레이블
    RELATION_LABELS = {
        RelationType.SUPPORTS: "지지",
        RelationType.CONTRADICTS: "반박",
        RelationType.EXTENDS: "보완",
        RelationType.CITES: "인용",
        RelationType.RELATED: "관련",
    }

    def __init__(self):
        """초기화"""
        if not NETWORKX_AVAILABLE:
            raise ImportError("networkx 패키지가 필요합니다. pip install networkx")

        self.graph = nx.DiGraph()
        self.nodes: dict[str, NodeInfo] = {}
        self.main_paper_id: Optional[str] = None

    def _get_paper_id(self, paper: Paper) -> str:
        """논문의 고유 ID 생성"""
        if paper.doi:
            return f"doi:{paper.doi}"
        if paper.semantic_scholar_id:
            return f"s2:{paper.semantic_scholar_id}"
        # 제목 기반 해시
        return f"title:{hash(paper.title.lower())}"

    def set_main_paper(self, paper: Paper):
        """
        메인 논문(작성 중인 논문) 설정

        Args:
            paper: 메인 논문
        """
        paper_id = self._get_paper_id(paper)
        self.main_paper_id = paper_id

        if paper_id not in self.nodes:
            self.add_paper(paper)

        self.nodes[paper_id].is_main = True
        self.graph.nodes[paper_id]["is_main"] = True

    def add_paper(self, paper: Paper) -> str:
        """
        논문을 그래프에 추가

        Args:
            paper: 추가할 논문

        Returns:
            논문 ID
        """
        paper_id = self._get_paper_id(paper)

        if paper_id not in self.nodes:
            node_info = NodeInfo(paper=paper)
            self.nodes[paper_id] = node_info

            # NetworkX 그래프에 추가
            self.graph.add_node(
                paper_id,
                title=paper.title,
                year=paper.year,
                authors=", ".join([a.family_name for a in paper.authors[:3]]),
                citation_count=paper.citation_count,
                is_main=False
            )

        return paper_id

    def add_relationship(
        self,
        source: Paper,
        target: Paper,
        relation_type: RelationType,
        confidence: float = 1.0
    ):
        """
        논문 간 관계 추가

        Args:
            source: 출발 논문 (인용하는 논문)
            target: 도착 논문 (인용되는 논문)
            relation_type: 관계 유형
            confidence: 신뢰도 (0~1)
        """
        source_id = self.add_paper(source)
        target_id = self.add_paper(target)

        self.graph.add_edge(
            source_id,
            target_id,
            relation_type=relation_type.value,
            color=self.RELATION_COLORS[relation_type],
            label=self.RELATION_LABELS[relation_type],
            confidence=confidence,
            weight=confidence
        )

    def add_from_bibliography(self, bibliography: Bibliography, main_paper: Optional[Paper] = None):
        """
        참고문헌에서 그래프 구축

        Args:
            bibliography: 참고문헌
            main_paper: 메인 논문
        """
        if main_paper:
            self.set_main_paper(main_paper)

        for citation in bibliography.citations:
            target_id = self.add_paper(citation.paper)

            if self.main_paper_id:
                self.graph.add_edge(
                    self.main_paper_id,
                    target_id,
                    relation_type=citation.relation_type.value,
                    color=self.RELATION_COLORS[citation.relation_type],
                    label=self.RELATION_LABELS[citation.relation_type],
                    confidence=1.0,
                    weight=1.0
                )

    def get_statistics(self) -> dict:
        """
        그래프 통계 정보

        Returns:
            통계 딕셔너리
        """
        stats = {
            "total_papers": self.graph.number_of_nodes(),
            "total_relationships": self.graph.number_of_edges(),
            "relation_counts": {},
        }

        # 관계 유형별 카운트
        for _, _, data in self.graph.edges(data=True):
            rel_type = data.get("relation_type", "cites")
            if rel_type not in stats["relation_counts"]:
                stats["relation_counts"][rel_type] = 0
            stats["relation_counts"][rel_type] += 1

        return stats

    def get_papers_by_relation(self, relation_type: RelationType) -> list[Paper]:
        """
        특정 관계 유형의 논문 목록 조회

        Args:
            relation_type: 관계 유형

        Returns:
            논문 목록
        """
        papers = []

        for _, target_id, data in self.graph.edges(data=True):
            if data.get("relation_type") == relation_type.value:
                if target_id in self.nodes:
                    papers.append(self.nodes[target_id].paper)

        return papers

    def calculate_layout(self, algorithm: str = "spring") -> dict[str, tuple[float, float]]:
        """
        그래프 레이아웃 계산

        Args:
            algorithm: 레이아웃 알고리즘 (spring, circular, kamada_kawai)

        Returns:
            {node_id: (x, y)} 형태의 위치 딕셔너리
        """
        if algorithm == "circular":
            pos = nx.circular_layout(self.graph)
        elif algorithm == "kamada_kawai":
            pos = nx.kamada_kawai_layout(self.graph)
        else:  # spring (default)
            pos = nx.spring_layout(self.graph, k=2, iterations=50)

        # 노드 위치 업데이트
        for node_id, (x, y) in pos.items():
            if node_id in self.nodes:
                self.nodes[node_id].x = float(x)
                self.nodes[node_id].y = float(y)

        return {k: (float(v[0]), float(v[1])) for k, v in pos.items()}

    def export_json(self) -> str:
        """
        그래프를 JSON으로 내보내기 (D3.js, vis.js 호환)

        Returns:
            JSON 문자열
        """
        self.calculate_layout()

        nodes = []
        for node_id, node_info in self.nodes.items():
            paper = node_info.paper
            nodes.append({
                "id": node_id,
                "title": paper.title,
                "year": paper.year,
                "authors": [a.full_name for a in paper.authors[:3]],
                "citation_count": paper.citation_count,
                "doi": paper.doi,
                "is_main": node_info.is_main,
                "x": node_info.x,
                "y": node_info.y
            })

        edges = []
        for source, target, data in self.graph.edges(data=True):
            edges.append({
                "source": source,
                "target": target,
                "relation_type": data.get("relation_type", "cites"),
                "color": data.get("color", "#9ca3af"),
                "label": data.get("label", "인용"),
                "confidence": data.get("confidence", 1.0)
            })

        return json.dumps({
            "nodes": nodes,
            "edges": edges,
            "statistics": self.get_statistics()
        }, ensure_ascii=False, indent=2)

    def export_graphml(self) -> str:
        """
        GraphML 형식으로 내보내기

        Returns:
            GraphML 문자열
        """
        from io import BytesIO
        buffer = BytesIO()
        nx.write_graphml(self.graph, buffer)
        return buffer.getvalue().decode("utf-8")

    def find_citation_path(self, source: Paper, target: Paper) -> list[Paper]:
        """
        두 논문 간의 인용 경로 찾기

        Args:
            source: 시작 논문
            target: 목표 논문

        Returns:
            경로상의 논문 목록
        """
        source_id = self._get_paper_id(source)
        target_id = self._get_paper_id(target)

        try:
            path = nx.shortest_path(self.graph, source_id, target_id)
            return [self.nodes[node_id].paper for node_id in path if node_id in self.nodes]
        except nx.NetworkXNoPath:
            return []

    def get_influence_score(self, paper: Paper) -> float:
        """
        논문의 영향력 점수 계산 (PageRank 기반)

        Args:
            paper: 논문

        Returns:
            영향력 점수 (0~1)
        """
        paper_id = self._get_paper_id(paper)

        if paper_id not in self.graph:
            return 0.0

        pagerank = nx.pagerank(self.graph)
        return pagerank.get(paper_id, 0.0)
