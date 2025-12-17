"""워크스페이스 인터랙티브 HTML 뷰어

워크스페이스의 논문, 노트, 섹션을 인터랙티브 HTML로 시각화합니다.
추가/수정/삭제 기능을 포함하여 변경사항을 저장합니다.
"""

import json
from pathlib import Path
from datetime import datetime

from paper_writer.storage.workspace import PaperWorkspace


class WorkspaceViewer:
    """워크스페이스 인터랙티브 HTML 뷰어"""

    def __init__(self, workspace: PaperWorkspace):
        self.workspace = workspace

    def generate_html(self, output_path: str = None) -> str:
        """인터랙티브 HTML 뷰어 생성"""
        summary = self.workspace.get_summary()
        papers = self.workspace.list_papers(limit=1000)
        notes = {n["paper_id"]: n for n in self.workspace._read_jsonl(self.workspace.notes_file)}
        sections = self.workspace.list_sections()
        metadata = self.workspace.get_metadata()

        html = self._generate_html(summary, papers, notes, sections, metadata)

        if output_path:
            Path(output_path).write_text(html, encoding='utf-8')

        return html

    def _generate_html(self, summary, papers, notes, sections, metadata) -> str:
        """인터랙티브 HTML 생성"""
        papers_json = json.dumps(papers, ensure_ascii=False)
        notes_json = json.dumps(notes, ensure_ascii=False)
        summary_json = json.dumps(summary, ensure_ascii=False)
        workspace_path = str(self.workspace.path)

        # 섹션 내용 로드
        sections_content = {}
        for section in sections:
            content = self.workspace.read_section(section)
            if content:
                sections_content[section] = content
        sections_json = json.dumps(sections_content, ensure_ascii=False)

        return f'''<!DOCTYPE html>
<html lang="ko">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{summary.get("name", "Paper Workspace")} - Interactive Viewer</title>
    <style>
        :root {{
            --bg-primary: #0d1117;
            --bg-secondary: #161b22;
            --bg-tertiary: #21262d;
            --text-primary: #c9d1d9;
            --text-secondary: #8b949e;
            --accent: #58a6ff;
            --accent-hover: #79c0ff;
            --border: #30363d;
            --success: #3fb950;
            --warning: #d29922;
            --danger: #f85149;
        }}

        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}

        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, sans-serif;
            background: var(--bg-primary);
            color: var(--text-primary);
            line-height: 1.6;
        }}

        .container {{
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }}

        header {{
            background: var(--bg-secondary);
            border-bottom: 1px solid var(--border);
            padding: 20px;
            margin-bottom: 20px;
            border-radius: 8px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            flex-wrap: wrap;
            gap: 15px;
        }}

        header h1 {{
            color: var(--accent);
            font-size: 1.8rem;
            margin-bottom: 8px;
        }}

        header p {{
            color: var(--text-secondary);
        }}

        .header-actions {{
            display: flex;
            gap: 10px;
            flex-wrap: wrap;
        }}

        .btn {{
            background: var(--accent);
            color: #fff;
            border: none;
            padding: 10px 20px;
            border-radius: 6px;
            cursor: pointer;
            font-size: 0.9rem;
            font-weight: 500;
            transition: all 0.2s;
            display: flex;
            align-items: center;
            gap: 6px;
        }}

        .btn:hover {{
            background: var(--accent-hover);
            transform: translateY(-1px);
        }}

        .btn-success {{
            background: var(--success);
        }}

        .btn-success:hover {{
            background: #4cc45d;
        }}

        .btn-danger {{
            background: var(--danger);
        }}

        .btn-danger:hover {{
            background: #f96056;
        }}

        .btn-secondary {{
            background: var(--bg-tertiary);
            border: 1px solid var(--border);
        }}

        .btn-secondary:hover {{
            background: var(--border);
        }}

        .btn-sm {{
            padding: 6px 12px;
            font-size: 0.8rem;
        }}

        .stats {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(120px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }}

        .stat-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 15px;
            text-align: center;
        }}

        .stat-card .value {{
            font-size: 2rem;
            font-weight: bold;
            color: var(--accent);
        }}

        .stat-card .label {{
            color: var(--text-secondary);
            font-size: 0.9rem;
        }}

        .pending-changes {{
            background: rgba(210, 153, 34, 0.1);
            border: 1px solid var(--warning);
            border-radius: 8px;
            padding: 15px;
            margin-bottom: 20px;
            display: none;
        }}

        .pending-changes.show {{
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .pending-changes .count {{
            color: var(--warning);
            font-weight: bold;
        }}

        .tabs {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            border-bottom: 1px solid var(--border);
            padding-bottom: 10px;
        }}

        .tab {{
            background: transparent;
            border: none;
            color: var(--text-secondary);
            padding: 10px 20px;
            cursor: pointer;
            font-size: 1rem;
            border-radius: 6px;
            transition: all 0.2s;
        }}

        .tab:hover {{
            background: var(--bg-tertiary);
            color: var(--text-primary);
        }}

        .tab.active {{
            background: var(--accent);
            color: #fff;
        }}

        .tab-content {{
            display: none;
        }}

        .tab-content.active {{
            display: block;
        }}

        .toolbar {{
            display: flex;
            gap: 10px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }}

        .search-box {{
            flex: 1;
            min-width: 200px;
            padding: 12px 16px;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            color: var(--text-primary);
            font-size: 1rem;
        }}

        .search-box:focus {{
            outline: none;
            border-color: var(--accent);
        }}

        .paper-list {{
            display: flex;
            flex-direction: column;
            gap: 15px;
        }}

        .paper-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 20px;
            transition: all 0.2s;
        }}

        .paper-card:hover {{
            border-color: var(--accent);
        }}

        .paper-card.expanded {{
            border-color: var(--accent);
        }}

        .paper-card.modified {{
            border-left: 3px solid var(--warning);
        }}

        .paper-card.new {{
            border-left: 3px solid var(--success);
        }}

        .paper-card.deleted {{
            opacity: 0.5;
            border-left: 3px solid var(--danger);
        }}

        .paper-header {{
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 15px;
        }}

        .paper-info {{
            flex: 1;
            cursor: pointer;
        }}

        .paper-actions {{
            display: flex;
            gap: 8px;
            flex-shrink: 0;
        }}

        .paper-title {{
            color: var(--accent);
            font-size: 1.1rem;
            margin-bottom: 8px;
            font-weight: 600;
        }}

        .paper-meta {{
            display: flex;
            gap: 15px;
            flex-wrap: wrap;
            color: var(--text-secondary);
            font-size: 0.9rem;
            margin-bottom: 10px;
        }}

        .paper-meta span {{
            display: flex;
            align-items: center;
            gap: 5px;
        }}

        .paper-abstract {{
            color: var(--text-secondary);
            font-size: 0.9rem;
            margin-top: 10px;
            display: none;
        }}

        .paper-card.expanded .paper-abstract {{
            display: block;
        }}

        .paper-note {{
            background: var(--bg-tertiary);
            border-radius: 6px;
            padding: 15px;
            margin-top: 15px;
            display: none;
        }}

        .paper-card.expanded .paper-note {{
            display: block;
        }}

        .relation-badge {{
            display: inline-block;
            padding: 3px 10px;
            border-radius: 12px;
            font-size: 0.8rem;
            font-weight: 500;
        }}

        .relation-supports {{ background: rgba(63, 185, 80, 0.2); color: var(--success); }}
        .relation-contradicts {{ background: rgba(248, 81, 73, 0.2); color: var(--danger); }}
        .relation-extends {{ background: rgba(210, 153, 34, 0.2); color: var(--warning); }}
        .relation-cites {{ background: rgba(88, 166, 255, 0.2); color: var(--accent); }}
        .relation-related {{ background: rgba(139, 148, 158, 0.2); color: var(--text-secondary); }}

        .section-list {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 15px;
        }}

        .section-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 20px;
        }}

        .section-card h3 {{
            color: var(--accent);
            margin-bottom: 10px;
            text-transform: capitalize;
        }}

        .section-content {{
            color: var(--text-secondary);
            font-size: 0.9rem;
            max-height: 200px;
            overflow-y: auto;
            white-space: pre-wrap;
        }}

        .chart-container {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(300px, 1fr));
            gap: 20px;
            margin-top: 20px;
        }}

        .chart-card {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 20px;
        }}

        .chart-card h3 {{
            color: var(--text-primary);
            margin-bottom: 15px;
            font-size: 1rem;
        }}

        .bar-chart {{
            display: flex;
            flex-direction: column;
            gap: 8px;
        }}

        .bar-item {{
            display: flex;
            align-items: center;
            gap: 10px;
        }}

        .bar-label {{
            width: 80px;
            font-size: 0.85rem;
            color: var(--text-secondary);
        }}

        .bar-fill {{
            height: 20px;
            background: var(--accent);
            border-radius: 4px;
            min-width: 2px;
            transition: width 0.3s;
        }}

        .bar-value {{
            font-size: 0.85rem;
            color: var(--text-secondary);
            min-width: 30px;
        }}

        .empty-state {{
            text-align: center;
            padding: 40px;
            color: var(--text-secondary);
        }}

        .tag {{
            display: inline-block;
            background: var(--bg-tertiary);
            padding: 2px 8px;
            border-radius: 4px;
            font-size: 0.8rem;
            margin: 2px;
        }}

        /* Modal */
        .modal-overlay {{
            display: none;
            position: fixed;
            top: 0;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(0, 0, 0, 0.8);
            z-index: 1000;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }}

        .modal-overlay.show {{
            display: flex;
        }}

        .modal {{
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 12px;
            max-width: 700px;
            width: 100%;
            max-height: 90vh;
            overflow-y: auto;
        }}

        .modal-header {{
            padding: 20px;
            border-bottom: 1px solid var(--border);
            display: flex;
            justify-content: space-between;
            align-items: center;
        }}

        .modal-header h2 {{
            color: var(--accent);
            font-size: 1.3rem;
        }}

        .modal-close {{
            background: none;
            border: none;
            color: var(--text-secondary);
            font-size: 1.5rem;
            cursor: pointer;
            padding: 5px;
        }}

        .modal-close:hover {{
            color: var(--text-primary);
        }}

        .modal-body {{
            padding: 20px;
        }}

        .modal-footer {{
            padding: 20px;
            border-top: 1px solid var(--border);
            display: flex;
            justify-content: flex-end;
            gap: 10px;
        }}

        .form-group {{
            margin-bottom: 20px;
        }}

        .form-group label {{
            display: block;
            margin-bottom: 8px;
            color: var(--text-primary);
            font-weight: 500;
        }}

        .form-group input,
        .form-group textarea,
        .form-group select {{
            width: 100%;
            padding: 12px;
            background: var(--bg-tertiary);
            border: 1px solid var(--border);
            border-radius: 6px;
            color: var(--text-primary);
            font-size: 0.95rem;
        }}

        .form-group input:focus,
        .form-group textarea:focus,
        .form-group select:focus {{
            outline: none;
            border-color: var(--accent);
        }}

        .form-group textarea {{
            min-height: 100px;
            resize: vertical;
        }}

        .form-row {{
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 15px;
        }}

        .toast {{
            position: fixed;
            bottom: 20px;
            right: 20px;
            background: var(--bg-secondary);
            border: 1px solid var(--border);
            border-radius: 8px;
            padding: 15px 20px;
            z-index: 2000;
            display: none;
            animation: slideIn 0.3s ease;
        }}

        .toast.show {{
            display: block;
        }}

        .toast.success {{
            border-color: var(--success);
        }}

        .toast.error {{
            border-color: var(--danger);
        }}

        @keyframes slideIn {{
            from {{
                transform: translateX(100%);
                opacity: 0;
            }}
            to {{
                transform: translateX(0);
                opacity: 1;
            }}
        }}

        @media (max-width: 768px) {{
            .container {{
                padding: 10px;
            }}

            .tabs {{
                flex-wrap: wrap;
            }}

            .paper-meta {{
                flex-direction: column;
                gap: 5px;
            }}

            .form-row {{
                grid-template-columns: 1fr;
            }}

            .header-actions {{
                width: 100%;
            }}
        }}
    </style>
</head>
<body>
    <div class="container">
        <header>
            <div>
                <h1>{summary.get("name", "Paper Workspace")}</h1>
                <p>{summary.get("description", "학술 논문 워크스페이스")}</p>
                <p style="font-size: 0.85rem; margin-top: 8px;">
                    생성: {metadata.get("created_at", "")[:10]} |
                    수정: {metadata.get("updated_at", "")[:10]} |
                    경로: <code style="color: var(--accent);">{workspace_path}</code>
                </p>
            </div>
            <div class="header-actions">
                <button class="btn btn-success" onclick="openAddModal()">
                    + 논문 추가
                </button>
                <button class="btn" onclick="exportChanges()">
                    변경사항 내보내기
                </button>
                <button class="btn btn-secondary" onclick="refreshViewer()">
                    새로고침
                </button>
            </div>
        </header>

        <div class="pending-changes" id="pendingChanges">
            <span><span class="count" id="changeCount">0</span>개의 변경사항이 대기 중입니다.</span>
            <div>
                <button class="btn btn-sm btn-secondary" onclick="clearChanges()">취소</button>
                <button class="btn btn-sm btn-success" onclick="exportChanges()">저장</button>
            </div>
        </div>

        <div class="stats">
            <div class="stat-card">
                <div class="value" id="paperCount">{summary.get("paper_count", 0)}</div>
                <div class="label">논문</div>
            </div>
            <div class="stat-card">
                <div class="value" id="noteCount">{summary.get("note_count", 0)}</div>
                <div class="label">노트</div>
            </div>
            <div class="stat-card">
                <div class="value">{len(sections)}</div>
                <div class="label">섹션</div>
            </div>
            <div class="stat-card">
                <div class="value">{summary.get("search_history_count", 0)}</div>
                <div class="label">검색 기록</div>
            </div>
        </div>

        <div class="tabs">
            <button class="tab active" data-tab="papers">논문 목록</button>
            <button class="tab" data-tab="sections">섹션</button>
            <button class="tab" data-tab="stats">통계</button>
            <button class="tab" data-tab="changes">변경 기록</button>
        </div>

        <div id="papers" class="tab-content active">
            <div class="toolbar">
                <input type="text" class="search-box" placeholder="논문 검색 (제목, 저자, 초록...)" id="searchInput">
                <select id="filterRelation" class="search-box" style="flex: 0 0 150px;">
                    <option value="">모든 관계</option>
                    <option value="supports">지지</option>
                    <option value="contradicts">반박</option>
                    <option value="extends">확장</option>
                    <option value="cites">인용</option>
                    <option value="related">관련</option>
                </select>
            </div>
            <div class="paper-list" id="paperList"></div>
        </div>

        <div id="sections" class="tab-content">
            <div class="section-list" id="sectionList"></div>
        </div>

        <div id="stats" class="tab-content">
            <div class="chart-container">
                <div class="chart-card">
                    <h3>연도별 분포</h3>
                    <div class="bar-chart" id="yearChart"></div>
                </div>
                <div class="chart-card">
                    <h3>관계 유형</h3>
                    <div class="bar-chart" id="relationChart"></div>
                </div>
            </div>
        </div>

        <div id="changes" class="tab-content">
            <div id="changesList"></div>
        </div>
    </div>

    <!-- Add/Edit Modal -->
    <div class="modal-overlay" id="paperModal">
        <div class="modal">
            <div class="modal-header">
                <h2 id="modalTitle">논문 추가</h2>
                <button class="modal-close" onclick="closeModal()">&times;</button>
            </div>
            <div class="modal-body">
                <input type="hidden" id="editPaperId">

                <div class="form-group">
                    <label>제목 *</label>
                    <input type="text" id="paperTitle" placeholder="논문 제목">
                </div>

                <div class="form-group">
                    <label>저자 (쉼표로 구분)</label>
                    <input type="text" id="paperAuthors" placeholder="홍길동, Kim, John">
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label>연도</label>
                        <input type="number" id="paperYear" placeholder="2024">
                    </div>
                    <div class="form-group">
                        <label>DOI</label>
                        <input type="text" id="paperDoi" placeholder="10.1234/example">
                    </div>
                </div>

                <div class="form-group">
                    <label>저널/출처</label>
                    <input type="text" id="paperJournal" placeholder="Journal Name">
                </div>

                <div class="form-row">
                    <div class="form-group">
                        <label>Volume</label>
                        <input type="text" id="paperVolume" placeholder="10">
                    </div>
                    <div class="form-group">
                        <label>Pages</label>
                        <input type="text" id="paperPages" placeholder="100-110">
                    </div>
                </div>

                <div class="form-group">
                    <label>초록</label>
                    <textarea id="paperAbstract" placeholder="논문 초록..."></textarea>
                </div>

                <div class="form-group">
                    <label>URL</label>
                    <input type="text" id="paperUrl" placeholder="https://...">
                </div>

                <hr style="border-color: var(--border); margin: 20px 0;">

                <h3 style="margin-bottom: 15px; color: var(--text-primary);">노트</h3>

                <div class="form-row">
                    <div class="form-group">
                        <label>관계 유형</label>
                        <select id="noteRelation">
                            <option value="cites">인용 (cites)</option>
                            <option value="supports">지지 (supports)</option>
                            <option value="contradicts">반박 (contradicts)</option>
                            <option value="extends">확장 (extends)</option>
                            <option value="related">관련 (related)</option>
                        </select>
                    </div>
                    <div class="form-group">
                        <label>태그 (쉼표로 구분)</label>
                        <input type="text" id="noteTags" placeholder="AI, NLP, Transformer">
                    </div>
                </div>

                <div class="form-group">
                    <label>맥락/메모</label>
                    <textarea id="noteContext" placeholder="이 논문이 연구에 어떻게 관련되는지..."></textarea>
                </div>
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeModal()">취소</button>
                <button class="btn btn-success" onclick="savePaper()">저장</button>
            </div>
        </div>
    </div>

    <!-- Delete Confirmation Modal -->
    <div class="modal-overlay" id="deleteModal">
        <div class="modal" style="max-width: 400px;">
            <div class="modal-header">
                <h2>논문 삭제</h2>
                <button class="modal-close" onclick="closeDeleteModal()">&times;</button>
            </div>
            <div class="modal-body">
                <p>정말로 이 논문을 삭제하시겠습니까?</p>
                <p style="margin-top: 10px; color: var(--text-secondary);" id="deleteTitle"></p>
                <input type="hidden" id="deletePaperId">
            </div>
            <div class="modal-footer">
                <button class="btn btn-secondary" onclick="closeDeleteModal()">취소</button>
                <button class="btn btn-danger" onclick="confirmDelete()">삭제</button>
            </div>
        </div>
    </div>

    <!-- Toast -->
    <div class="toast" id="toast"></div>

    <script>
        // 데이터
        let papers = {papers_json};
        let notes = {notes_json};
        const sections = {sections_json};
        const summary = {summary_json};
        const workspacePath = "{workspace_path}";

        // 변경사항 추적
        let pendingChanges = [];

        // 탭 전환
        document.querySelectorAll('.tab').forEach(tab => {{
            tab.addEventListener('click', () => {{
                document.querySelectorAll('.tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(c => c.classList.remove('active'));
                tab.classList.add('active');
                document.getElementById(tab.dataset.tab).classList.add('active');
            }});
        }});

        // 논문 렌더링
        function renderPapers(filteredPapers) {{
            const list = document.getElementById('paperList');

            if (filteredPapers.length === 0) {{
                list.innerHTML = '<div class="empty-state">검색 결과가 없습니다.</div>';
                return;
            }}

            list.innerHTML = filteredPapers.map((paper, idx) => {{
                const paperId = paper.doi || paper.id;
                const note = notes[paperId] || {{}};
                const authors = (paper.authors || []).map(a => a.family_name || a).join(', ');
                const relationClass = note.relation ? 'relation-' + note.relation : '';

                // 변경 상태 확인
                const change = pendingChanges.find(c => c.paper_id === paperId);
                let statusClass = '';
                if (change) {{
                    if (change.action === 'add') statusClass = 'new';
                    else if (change.action === 'update') statusClass = 'modified';
                    else if (change.action === 'delete') statusClass = 'deleted';
                }}

                return `
                    <div class="paper-card ${{statusClass}}" data-paper-id="${{paperId}}">
                        <div class="paper-header">
                            <div class="paper-info" onclick="toggleExpand(this.parentElement.parentElement)">
                                <div class="paper-title">${{paper.title}}</div>
                                <div class="paper-meta">
                                    <span>👤 ${{authors || 'Unknown'}}</span>
                                    <span>📅 ${{paper.year || 'N/A'}}</span>
                                    <span>📊 인용 ${{paper.citation_count || 0}}</span>
                                    ${{paper.doi ? `<span>🔗 ${{paper.doi}}</span>` : ''}}
                                </div>
                                ${{note.relation ? `<span class="relation-badge ${{relationClass}}">${{note.relation}}</span>` : ''}}
                            </div>
                            <div class="paper-actions">
                                <button class="btn btn-sm btn-secondary" onclick="editPaper('${{paperId}}')" title="수정">
                                    ✏️
                                </button>
                                <button class="btn btn-sm btn-danger" onclick="deletePaper('${{paperId}}')" title="삭제">
                                    🗑️
                                </button>
                            </div>
                        </div>
                        ${{paper.abstract ? `<div class="paper-abstract">${{paper.abstract}}</div>` : ''}}
                        ${{Object.keys(note).length > 0 ? `
                            <div class="paper-note">
                                ${{note.context ? `<p><strong>맥락:</strong> ${{note.context}}</p>` : ''}}
                                ${{note.summary ? `<p><strong>요약:</strong> ${{note.summary}}</p>` : ''}}
                                ${{note.key_findings && note.key_findings.length ? `
                                    <p><strong>주요 발견:</strong></p>
                                    <ul>${{note.key_findings.map(f => `<li>${{f}}</li>`).join('')}}</ul>
                                ` : ''}}
                                ${{note.tags && note.tags.length ? `
                                    <p>${{note.tags.map(t => `<span class="tag">${{t}}</span>`).join('')}}</p>
                                ` : ''}}
                            </div>
                        ` : ''}}
                    </div>
                `;
            }}).join('');
        }}

        function toggleExpand(element) {{
            element.classList.toggle('expanded');
        }}

        // 검색 및 필터
        function filterPapers() {{
            const query = document.getElementById('searchInput').value.toLowerCase();
            const relation = document.getElementById('filterRelation').value;

            const filtered = papers.filter(p => {{
                const paperId = p.doi || p.id;
                const note = notes[paperId] || {{}};

                // 텍스트 검색
                const searchText = [
                    p.title,
                    p.abstract,
                    ...(p.authors || []).map(a => (a.family_name || '') + ' ' + (a.given_name || '')),
                    p.journal
                ].filter(Boolean).join(' ').toLowerCase();
                const matchesQuery = !query || searchText.includes(query);

                // 관계 필터
                const matchesRelation = !relation || note.relation === relation;

                return matchesQuery && matchesRelation;
            }});

            renderPapers(filtered);
        }}

        document.getElementById('searchInput').addEventListener('input', filterPapers);
        document.getElementById('filterRelation').addEventListener('change', filterPapers);

        // 섹션 렌더링
        function renderSections() {{
            const list = document.getElementById('sectionList');
            const sectionNames = Object.keys(sections);

            if (sectionNames.length === 0) {{
                list.innerHTML = '<div class="empty-state">작성된 섹션이 없습니다.</div>';
                return;
            }}

            list.innerHTML = sectionNames.map(name => `
                <div class="section-card">
                    <h3>${{name}}</h3>
                    <div class="section-content">${{sections[name] || '(빈 섹션)'}}</div>
                </div>
            `).join('');
        }}

        // 통계 차트 렌더링
        function renderCharts() {{
            // 연도별 분포
            const years = summary.years || {{}};
            const maxYear = Math.max(...Object.values(years), 1);
            const yearChart = document.getElementById('yearChart');
            yearChart.innerHTML = Object.entries(years)
                .sort((a, b) => b[0] - a[0])
                .slice(0, 10)
                .map(([year, count]) => `
                    <div class="bar-item">
                        <span class="bar-label">${{year}}</span>
                        <div class="bar-fill" style="width: ${{(count / maxYear) * 200}}px"></div>
                        <span class="bar-value">${{count}}</span>
                    </div>
                `).join('');

            // 관계 유형
            const relations = summary.relations || {{}};
            const maxRel = Math.max(...Object.values(relations), 1);
            const relationChart = document.getElementById('relationChart');
            const relationLabels = {{
                supports: '지지',
                contradicts: '반박',
                extends: '확장',
                cites: '인용',
                related: '관련'
            }};
            relationChart.innerHTML = Object.entries(relations)
                .map(([rel, count]) => `
                    <div class="bar-item">
                        <span class="bar-label">${{relationLabels[rel] || rel}}</span>
                        <div class="bar-fill" style="width: ${{(count / maxRel) * 200}}px"></div>
                        <span class="bar-value">${{count}}</span>
                    </div>
                `).join('');
        }}

        // 변경사항 관리
        function addChange(action, paperId, data) {{
            // 기존 변경 제거 (같은 paper_id)
            pendingChanges = pendingChanges.filter(c => c.paper_id !== paperId);

            pendingChanges.push({{
                action: action,
                paper_id: paperId,
                data: data,
                timestamp: new Date().toISOString()
            }});

            updatePendingUI();
            renderChanges();
        }}

        function updatePendingUI() {{
            const el = document.getElementById('pendingChanges');
            const count = document.getElementById('changeCount');

            if (pendingChanges.length > 0) {{
                el.classList.add('show');
                count.textContent = pendingChanges.length;
            }} else {{
                el.classList.remove('show');
            }}
        }}

        function renderChanges() {{
            const list = document.getElementById('changesList');

            if (pendingChanges.length === 0) {{
                list.innerHTML = '<div class="empty-state">변경사항이 없습니다.</div>';
                return;
            }}

            const actionLabels = {{
                add: '추가',
                update: '수정',
                delete: '삭제'
            }};

            list.innerHTML = pendingChanges.map((change, idx) => `
                <div class="paper-card" style="margin-bottom: 10px;">
                    <div style="display: flex; justify-content: space-between; align-items: center;">
                        <div>
                            <span class="relation-badge relation-${{change.action === 'add' ? 'supports' : change.action === 'delete' ? 'contradicts' : 'extends'}}">
                                ${{actionLabels[change.action] || change.action}}
                            </span>
                            <span style="margin-left: 10px;">${{change.data?.title || change.paper_id}}</span>
                        </div>
                        <button class="btn btn-sm btn-secondary" onclick="removeChange(${{idx}})">취소</button>
                    </div>
                </div>
            `).join('');
        }}

        function removeChange(idx) {{
            const change = pendingChanges[idx];
            pendingChanges.splice(idx, 1);

            // 데이터 복원 (delete의 경우)
            if (change.action === 'delete') {{
                // 삭제 취소 - 다시 표시
                renderPapers(papers);
            }}

            updatePendingUI();
            renderChanges();
            filterPapers();
        }}

        function clearChanges() {{
            pendingChanges = [];
            updatePendingUI();
            renderChanges();
            filterPapers();
            showToast('변경사항이 취소되었습니다.');
        }}

        // Modal 관련
        function openAddModal() {{
            document.getElementById('modalTitle').textContent = '논문 추가';
            document.getElementById('editPaperId').value = '';
            clearModalForm();
            document.getElementById('paperModal').classList.add('show');
        }}

        function editPaper(paperId) {{
            const paper = papers.find(p => (p.doi || p.id) === paperId);
            if (!paper) return;

            const note = notes[paperId] || {{}};

            document.getElementById('modalTitle').textContent = '논문 수정';
            document.getElementById('editPaperId').value = paperId;

            document.getElementById('paperTitle').value = paper.title || '';
            document.getElementById('paperAuthors').value = (paper.authors || [])
                .map(a => a.family_name ? `${{a.family_name}}, ${{a.given_name || ''}}` : a)
                .join('; ');
            document.getElementById('paperYear').value = paper.year || '';
            document.getElementById('paperDoi').value = paper.doi || '';
            document.getElementById('paperJournal').value = paper.journal || '';
            document.getElementById('paperVolume').value = paper.volume || '';
            document.getElementById('paperPages').value = paper.pages || '';
            document.getElementById('paperAbstract').value = paper.abstract || '';
            document.getElementById('paperUrl').value = paper.url || '';

            document.getElementById('noteRelation').value = note.relation || 'cites';
            document.getElementById('noteTags').value = (note.tags || []).join(', ');
            document.getElementById('noteContext').value = note.context || '';

            document.getElementById('paperModal').classList.add('show');
        }}

        function closeModal() {{
            document.getElementById('paperModal').classList.remove('show');
        }}

        function clearModalForm() {{
            ['paperTitle', 'paperAuthors', 'paperYear', 'paperDoi', 'paperJournal',
             'paperVolume', 'paperPages', 'paperAbstract', 'paperUrl', 'noteTags', 'noteContext']
                .forEach(id => document.getElementById(id).value = '');
            document.getElementById('noteRelation').value = 'cites';
        }}

        function parseAuthors(authorsStr) {{
            if (!authorsStr) return [];
            return authorsStr.split(/[;|]/).map(a => {{
                const parts = a.trim().split(',').map(p => p.trim());
                if (parts.length >= 2) {{
                    return {{ family_name: parts[0], given_name: parts[1] }};
                }}
                return {{ family_name: parts[0], given_name: '' }};
            }});
        }}

        function savePaper() {{
            const title = document.getElementById('paperTitle').value.trim();
            if (!title) {{
                showToast('제목을 입력하세요.', 'error');
                return;
            }}

            const editPaperId = document.getElementById('editPaperId').value;
            const isEdit = !!editPaperId;

            const paperData = {{
                title: title,
                authors: parseAuthors(document.getElementById('paperAuthors').value),
                year: parseInt(document.getElementById('paperYear').value) || null,
                doi: document.getElementById('paperDoi').value.trim() || null,
                journal: document.getElementById('paperJournal').value.trim() || null,
                volume: document.getElementById('paperVolume').value.trim() || null,
                pages: document.getElementById('paperPages').value.trim() || null,
                abstract: document.getElementById('paperAbstract').value.trim() || null,
                url: document.getElementById('paperUrl').value.trim() || null,
            }};

            const noteData = {{
                relation: document.getElementById('noteRelation').value,
                tags: document.getElementById('noteTags').value.split(',').map(t => t.trim()).filter(Boolean),
                context: document.getElementById('noteContext').value.trim() || null,
            }};

            if (isEdit) {{
                // 수정
                const idx = papers.findIndex(p => (p.doi || p.id) === editPaperId);
                if (idx !== -1) {{
                    papers[idx] = {{ ...papers[idx], ...paperData }};
                    notes[editPaperId] = {{ paper_id: editPaperId, ...noteData }};
                }}
                addChange('update', editPaperId, {{ paper: paperData, note: noteData }});
                showToast('논문이 수정되었습니다.');
            }} else {{
                // 추가
                const paperId = paperData.doi || 'temp_' + Date.now();
                paperData.id = paperId;
                papers.push(paperData);
                notes[paperId] = {{ paper_id: paperId, ...noteData }};
                addChange('add', paperId, {{ paper: paperData, note: noteData }});
                showToast('논문이 추가되었습니다.');

                // 통계 업데이트
                document.getElementById('paperCount').textContent = papers.length;
            }}

            closeModal();
            filterPapers();
        }}

        // 삭제 관련
        function deletePaper(paperId) {{
            const paper = papers.find(p => (p.doi || p.id) === paperId);
            if (!paper) return;

            document.getElementById('deletePaperId').value = paperId;
            document.getElementById('deleteTitle').textContent = paper.title;
            document.getElementById('deleteModal').classList.add('show');
        }}

        function closeDeleteModal() {{
            document.getElementById('deleteModal').classList.remove('show');
        }}

        function confirmDelete() {{
            const paperId = document.getElementById('deletePaperId').value;
            const paper = papers.find(p => (p.doi || p.id) === paperId);

            addChange('delete', paperId, {{ title: paper?.title }});

            // 로컬 데이터에서는 유지하되 UI에서 삭제 표시
            showToast('논문 삭제가 예약되었습니다.');
            closeDeleteModal();
            filterPapers();
        }}

        // 변경사항 내보내기
        function exportChanges() {{
            if (pendingChanges.length === 0) {{
                showToast('변경사항이 없습니다.', 'error');
                return;
            }}

            const exportData = {{
                workspace: workspacePath,
                exported_at: new Date().toISOString(),
                changes: pendingChanges
            }};

            const blob = new Blob([JSON.stringify(exportData, null, 2)], {{ type: 'application/json' }});
            const url = URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `paper_changes_${{Date.now()}}.json`;
            a.click();
            URL.revokeObjectURL(url);

            // 변경사항을 clipboard에도 복사
            navigator.clipboard.writeText(JSON.stringify(exportData, null, 2));

            showToast('변경사항이 저장되었습니다. (클립보드에도 복사됨)');
        }}

        function refreshViewer() {{
            window.location.reload();
        }}

        // Toast
        function showToast(message, type = 'success') {{
            const toast = document.getElementById('toast');
            toast.textContent = message;
            toast.className = 'toast show ' + type;
            setTimeout(() => toast.classList.remove('show'), 3000);
        }}

        // 초기 렌더링
        renderPapers(papers);
        renderSections();
        renderCharts();
        renderChanges();
    </script>
</body>
</html>'''


def generate_workspace_viewer(workspace_path: str, output_path: str = None) -> str:
    """워크스페이스 뷰어 생성 헬퍼 함수"""
    workspace = PaperWorkspace(workspace_path)
    viewer = WorkspaceViewer(workspace)

    if output_path is None:
        output_path = str(workspace.path / "viewer.html")

    return viewer.generate_html(output_path)
