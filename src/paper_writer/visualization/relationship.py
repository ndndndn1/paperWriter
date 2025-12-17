"""논문 관계 시각화

논문 간의 관계를 다양한 형태로 시각화합니다.
- HTML 기반 인터랙티브 그래프
- 터미널 텍스트 출력
- Matplotlib 이미지
"""

from typing import Optional
from pathlib import Path
import html

from paper_writer.models import Paper, Bibliography, RelationType, PaperRelationship
from paper_writer.visualization.graph import CitationGraph


class RelationshipVisualizer:
    """논문 관계 시각화"""

    def __init__(self, bibliography: Optional[Bibliography] = None):
        """
        Args:
            bibliography: 참고문헌 (선택)
        """
        self.bibliography = bibliography
        self.graph = CitationGraph()
        self.main_paper: Optional[Paper] = None
        self.relationships: list[PaperRelationship] = []

    def set_main_paper(self, paper: Paper):
        """메인 논문 설정"""
        self.main_paper = paper
        self.graph.set_main_paper(paper)

    def add_relationship(
        self,
        target: Paper,
        relation_type: RelationType,
        confidence: float = 1.0,
        evidence: Optional[str] = None
    ):
        """
        관계 추가

        Args:
            target: 대상 논문
            relation_type: 관계 유형
            confidence: 신뢰도
            evidence: 증거 텍스트
        """
        if not self.main_paper:
            raise ValueError("메인 논문을 먼저 설정해야 합니다.")

        rel = PaperRelationship(
            source_paper=self.main_paper,
            target_paper=target,
            relation_type=relation_type,
            confidence=confidence,
            evidence=evidence
        )
        self.relationships.append(rel)
        self.graph.add_relationship(self.main_paper, target, relation_type, confidence)

    def load_from_bibliography(self, bibliography: Bibliography, main_paper: Optional[Paper] = None):
        """
        참고문헌에서 관계 로드

        Args:
            bibliography: 참고문헌
            main_paper: 메인 논문
        """
        self.bibliography = bibliography

        if main_paper:
            self.set_main_paper(main_paper)

        for citation in bibliography.citations:
            if self.main_paper:
                self.add_relationship(
                    citation.paper,
                    citation.relation_type,
                    evidence=citation.context
                )

    def render_text(self) -> str:
        """
        터미널 텍스트 출력

        Returns:
            포맷팅된 텍스트
        """
        lines = []

        if self.main_paper:
            lines.append("=" * 60)
            lines.append(f"📄 메인 논문: {self.main_paper.title}")
            lines.append(f"   저자: {', '.join([a.full_name for a in self.main_paper.authors[:3]])}")
            lines.append(f"   연도: {self.main_paper.year}")
            lines.append("=" * 60)
            lines.append("")

        # 관계 유형별 그룹화
        by_type: dict[RelationType, list[PaperRelationship]] = {}
        for rel in self.relationships:
            if rel.relation_type not in by_type:
                by_type[rel.relation_type] = []
            by_type[rel.relation_type].append(rel)

        # 출력 순서: 지지 → 보완 → 반박 → 관련 → 인용
        order = [
            (RelationType.SUPPORTS, "✅ 지지하는 논문 (Supporting)"),
            (RelationType.EXTENDS, "🔄 보완하는 논문 (Extending)"),
            (RelationType.CONTRADICTS, "❌ 반박하는 논문 (Contradicting)"),
            (RelationType.RELATED, "🔗 관련 논문 (Related)"),
            (RelationType.CITES, "📚 인용 논문 (Cited)"),
        ]

        for rel_type, header in order:
            if rel_type in by_type:
                lines.append(header)
                lines.append("-" * 40)

                for rel in by_type[rel_type]:
                    paper = rel.target_paper
                    confidence_str = f"[{rel.confidence:.0%}]" if rel.confidence < 1.0 else ""

                    lines.append(f"  • {paper.title} {confidence_str}")
                    lines.append(f"    {', '.join([a.family_name for a in paper.authors[:3]])} ({paper.year})")

                    if paper.doi:
                        lines.append(f"    DOI: {paper.doi}")

                    if rel.evidence:
                        lines.append(f"    💡 {rel.evidence[:100]}...")

                    lines.append("")

                lines.append("")

        # 통계
        stats = self.graph.get_statistics()
        lines.append("=" * 60)
        lines.append("📊 통계")
        lines.append(f"   총 논문 수: {stats['total_papers']}")
        lines.append(f"   총 관계 수: {stats['total_relationships']}")
        for rel_type, count in stats.get("relation_counts", {}).items():
            lines.append(f"   - {rel_type}: {count}")
        lines.append("=" * 60)

        return "\n".join(lines)

    def render_html(self, output_path: Optional[str] = None) -> str:
        """
        HTML 인터랙티브 그래프 생성

        Args:
            output_path: 출력 파일 경로 (선택)

        Returns:
            HTML 문자열
        """
        graph_json = self.graph.export_json()

        # 색상 매핑
        color_map = {
            "supports": "#22c55e",
            "contradicts": "#ef4444",
            "extends": "#3b82f6",
            "cites": "#9ca3af",
            "related": "#a855f7",
        }

        html_template = f'''<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>논문 관계 시각화</title>
    <script src="https://d3js.org/d3.v7.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        body {{
            font-family: 'Noto Sans KR', -apple-system, BlinkMacSystemFont, sans-serif;
            background: #0f172a;
            color: #e2e8f0;
        }}
        #container {{
            display: flex;
            height: 100vh;
        }}
        #graph {{
            flex: 1;
            background: #1e293b;
        }}
        #sidebar {{
            width: 350px;
            padding: 20px;
            background: #1e293b;
            border-left: 1px solid #334155;
            overflow-y: auto;
        }}
        h1 {{
            font-size: 1.5rem;
            margin-bottom: 20px;
            color: #f1f5f9;
        }}
        h2 {{
            font-size: 1.1rem;
            margin: 15px 0 10px;
            color: #94a3b8;
        }}
        .legend {{
            margin: 20px 0;
        }}
        .legend-item {{
            display: flex;
            align-items: center;
            margin: 8px 0;
            font-size: 0.9rem;
        }}
        .legend-color {{
            width: 20px;
            height: 4px;
            margin-right: 10px;
            border-radius: 2px;
        }}
        .stats {{
            background: #334155;
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
        }}
        .stat-item {{
            display: flex;
            justify-content: space-between;
            margin: 5px 0;
            font-size: 0.9rem;
        }}
        #paper-info {{
            background: #334155;
            padding: 15px;
            border-radius: 8px;
            margin: 15px 0;
            display: none;
        }}
        #paper-info h3 {{
            font-size: 1rem;
            margin-bottom: 10px;
            color: #f1f5f9;
        }}
        #paper-info p {{
            font-size: 0.85rem;
            margin: 5px 0;
            color: #94a3b8;
        }}
        #paper-info a {{
            color: #60a5fa;
            text-decoration: none;
        }}
        .node {{
            cursor: pointer;
        }}
        .node circle {{
            stroke: #475569;
            stroke-width: 2px;
        }}
        .node.main circle {{
            stroke: #fbbf24;
            stroke-width: 3px;
        }}
        .node text {{
            font-size: 10px;
            fill: #e2e8f0;
        }}
        .link {{
            fill: none;
            stroke-opacity: 0.6;
        }}
        .link-label {{
            font-size: 9px;
            fill: #94a3b8;
        }}
    </style>
</head>
<body>
    <div id="container">
        <svg id="graph"></svg>
        <div id="sidebar">
            <h1>📊 논문 관계 시각화</h1>

            <div class="legend">
                <h2>범례</h2>
                <div class="legend-item">
                    <div class="legend-color" style="background: {color_map['supports']}"></div>
                    <span>지지 (Supports)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: {color_map['extends']}"></div>
                    <span>보완 (Extends)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: {color_map['contradicts']}"></div>
                    <span>반박 (Contradicts)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: {color_map['related']}"></div>
                    <span>관련 (Related)</span>
                </div>
                <div class="legend-item">
                    <div class="legend-color" style="background: {color_map['cites']}"></div>
                    <span>인용 (Cites)</span>
                </div>
            </div>

            <div class="stats" id="stats">
                <h2>통계</h2>
            </div>

            <div id="paper-info">
                <h3 id="paper-title"></h3>
                <p id="paper-authors"></p>
                <p id="paper-year"></p>
                <p id="paper-doi"></p>
            </div>
        </div>
    </div>

    <script>
        const data = {graph_json};

        const width = document.getElementById('graph').clientWidth;
        const height = document.getElementById('graph').clientHeight || window.innerHeight;

        const svg = d3.select('#graph')
            .attr('width', width)
            .attr('height', height);

        // Stats
        const statsDiv = document.getElementById('stats');
        statsDiv.innerHTML = `
            <h2>통계</h2>
            <div class="stat-item"><span>총 논문 수</span><span>${{data.statistics.total_papers}}</span></div>
            <div class="stat-item"><span>총 관계 수</span><span>${{data.statistics.total_relationships}}</span></div>
        `;

        // Simulation
        const simulation = d3.forceSimulation(data.nodes)
            .force('link', d3.forceLink(data.edges).id(d => d.id).distance(150))
            .force('charge', d3.forceManyBody().strength(-400))
            .force('center', d3.forceCenter(width / 2, height / 2))
            .force('collision', d3.forceCollide().radius(50));

        // Links
        const link = svg.append('g')
            .selectAll('path')
            .data(data.edges)
            .join('path')
            .attr('class', 'link')
            .attr('stroke', d => d.color)
            .attr('stroke-width', d => Math.max(1, d.confidence * 3))
            .attr('marker-end', 'url(#arrowhead)');

        // Arrow marker
        svg.append('defs').append('marker')
            .attr('id', 'arrowhead')
            .attr('viewBox', '-0 -5 10 10')
            .attr('refX', 20)
            .attr('refY', 0)
            .attr('orient', 'auto')
            .attr('markerWidth', 6)
            .attr('markerHeight', 6)
            .append('path')
            .attr('d', 'M 0,-5 L 10,0 L 0,5')
            .attr('fill', '#475569');

        // Nodes
        const node = svg.append('g')
            .selectAll('g')
            .data(data.nodes)
            .join('g')
            .attr('class', d => d.is_main ? 'node main' : 'node')
            .call(d3.drag()
                .on('start', dragstarted)
                .on('drag', dragged)
                .on('end', dragended));

        node.append('circle')
            .attr('r', d => d.is_main ? 20 : Math.max(10, Math.sqrt(d.citation_count || 1) * 3))
            .attr('fill', d => d.is_main ? '#fbbf24' : '#3b82f6');

        node.append('text')
            .attr('dx', 15)
            .attr('dy', 4)
            .text(d => d.title.length > 30 ? d.title.substring(0, 30) + '...' : d.title);

        // Tooltip
        node.on('click', function(event, d) {{
            const info = document.getElementById('paper-info');
            info.style.display = 'block';
            document.getElementById('paper-title').textContent = d.title;
            document.getElementById('paper-authors').textContent = '저자: ' + d.authors.join(', ');
            document.getElementById('paper-year').textContent = '연도: ' + d.year;
            document.getElementById('paper-doi').innerHTML = d.doi ?
                'DOI: <a href="https://doi.org/' + d.doi + '" target="_blank">' + d.doi + '</a>' : '';
        }});

        // Simulation tick
        simulation.on('tick', () => {{
            link.attr('d', d => {{
                const dx = d.target.x - d.source.x;
                const dy = d.target.y - d.source.y;
                return `M${{d.source.x}},${{d.source.y}}L${{d.target.x}},${{d.target.y}}`;
            }});

            node.attr('transform', d => `translate(${{d.x}},${{d.y}})`);
        }});

        function dragstarted(event, d) {{
            if (!event.active) simulation.alphaTarget(0.3).restart();
            d.fx = d.x;
            d.fy = d.y;
        }}

        function dragged(event, d) {{
            d.fx = event.x;
            d.fy = event.y;
        }}

        function dragended(event, d) {{
            if (!event.active) simulation.alphaTarget(0);
            d.fx = null;
            d.fy = null;
        }}
    </script>
</body>
</html>'''

        if output_path:
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(html_template)

        return html_template

    def render_matplotlib(self, output_path: Optional[str] = None, figsize: tuple = (14, 10)):
        """
        Matplotlib으로 그래프 이미지 생성

        Args:
            output_path: 출력 파일 경로 (선택)
            figsize: 그림 크기

        Returns:
            matplotlib Figure 객체
        """
        try:
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
            import networkx as nx
        except ImportError:
            raise ImportError("matplotlib 패키지가 필요합니다. pip install matplotlib")

        fig, ax = plt.subplots(figsize=figsize)
        ax.set_facecolor('#1e293b')
        fig.patch.set_facecolor('#0f172a')

        # 레이아웃 계산
        pos = self.graph.calculate_layout("spring")

        # 엣지 색상
        edge_colors = []
        for _, _, data in self.graph.graph.edges(data=True):
            edge_colors.append(data.get("color", "#9ca3af"))

        # 노드 색상
        node_colors = []
        node_sizes = []
        for node_id in self.graph.graph.nodes():
            if node_id in self.graph.nodes and self.graph.nodes[node_id].is_main:
                node_colors.append('#fbbf24')
                node_sizes.append(800)
            else:
                node_colors.append('#3b82f6')
                node_sizes.append(300)

        # 그래프 그리기
        nx.draw_networkx_edges(
            self.graph.graph, pos,
            edge_color=edge_colors,
            arrows=True,
            arrowsize=15,
            alpha=0.7,
            ax=ax
        )

        nx.draw_networkx_nodes(
            self.graph.graph, pos,
            node_color=node_colors,
            node_size=node_sizes,
            alpha=0.9,
            ax=ax
        )

        # 레이블
        labels = {}
        for node_id in self.graph.graph.nodes():
            if node_id in self.graph.nodes:
                title = self.graph.nodes[node_id].paper.title
                labels[node_id] = title[:25] + "..." if len(title) > 25 else title

        nx.draw_networkx_labels(
            self.graph.graph, pos,
            labels=labels,
            font_size=8,
            font_color='#e2e8f0',
            ax=ax
        )

        # 범례
        legend_items = [
            mpatches.Patch(color='#22c55e', label='지지 (Supports)'),
            mpatches.Patch(color='#3b82f6', label='보완 (Extends)'),
            mpatches.Patch(color='#ef4444', label='반박 (Contradicts)'),
            mpatches.Patch(color='#a855f7', label='관련 (Related)'),
            mpatches.Patch(color='#9ca3af', label='인용 (Cites)'),
        ]
        ax.legend(handles=legend_items, loc='upper left', facecolor='#334155',
                  edgecolor='#475569', labelcolor='#e2e8f0')

        ax.set_title('논문 관계 시각화', color='#f1f5f9', fontsize=14, pad=20)
        ax.axis('off')

        plt.tight_layout()

        if output_path:
            plt.savefig(output_path, dpi=150, facecolor='#0f172a', edgecolor='none')

        return fig

    def export_obsidian_canvas(self, output_path: str):
        """
        Obsidian Canvas 형식으로 내보내기

        Args:
            output_path: 출력 파일 경로 (.canvas)
        """
        import json

        self.graph.calculate_layout()

        nodes = []
        edges = []

        # 스케일 조정
        scale = 500

        for node_id, node_info in self.graph.nodes.items():
            paper = node_info.paper

            # Obsidian 텍스트 노드
            nodes.append({
                "id": node_id,
                "type": "text",
                "x": int(node_info.x * scale),
                "y": int(node_info.y * scale),
                "width": 300,
                "height": 100,
                "text": f"**{paper.title}**\n\n"
                        f"{', '.join([a.family_name for a in paper.authors[:3]])} ({paper.year})\n\n"
                        f"[DOI](https://doi.org/{paper.doi})" if paper.doi else ""
            })

        for source, target, data in self.graph.graph.edges(data=True):
            edges.append({
                "id": f"{source}-{target}",
                "fromNode": source,
                "toNode": target,
                "fromSide": "right",
                "toSide": "left",
                "label": data.get("label", "인용")
            })

        canvas_data = {
            "nodes": nodes,
            "edges": edges
        }

        with open(output_path, "w", encoding="utf-8") as f:
            json.dump(canvas_data, f, ensure_ascii=False, indent=2)
