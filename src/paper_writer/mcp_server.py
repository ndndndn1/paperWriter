"""MCP (Model Context Protocol) 서버

Claude Code 및 다른 MCP 호환 에이전트와 통합하기 위한 서버입니다.
"""

import json
import logging
from pathlib import Path
from typing import Any

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import (
    Tool,
    TextContent,
    CallToolResult,
)

from paper_writer.models import (
    Paper,
    Author,
    Bibliography,
    RelationType,
    CitationStyle,
)
from paper_writer.citation.formatter import CitationFormatter
from paper_writer.citation.bibtex import BibTeXGenerator
from paper_writer.search.paper_search import PaperSearcher
from paper_writer.storage.workspace import PaperWorkspace
from paper_writer.utils.config import load_config

# 기본 워크스페이스 경로
DEFAULT_WORKSPACE = Path.cwd() / ".paper_workspace"

# 로깅 설정
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("paper-writer-mcp")

# MCP 서버 인스턴스
server = Server("paper-writer")


def paper_to_dict(paper: Paper) -> dict:
    """Paper 객체를 직렬화 가능한 딕셔너리로 변환"""
    return {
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
        "ieee_article_number": paper.ieee_article_number,
    }


def dict_to_paper(data: dict) -> Paper:
    """딕셔너리를 Paper 객체로 변환"""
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
    )


def _create_searcher(config) -> PaperSearcher:
    """설정에서 PaperSearcher 인스턴스를 생성합니다."""
    return PaperSearcher(
        semantic_scholar_api_key=config.api.semantic_scholar_key,
        email=config.api.email,
        kaist_username=config.kaist.username,
        kaist_password=config.kaist.password,
        ieee_api_key=config.kaist.ieee_api_key,
        kaist_cookie_path=config.kaist.cookie_path or None,
    )


@server.list_tools()
async def list_tools() -> list[Tool]:
    """사용 가능한 도구 목록 반환"""
    return [
        Tool(
            name="search_papers",
            description="Search for academic papers across multiple databases (Semantic Scholar, CrossRef, OpenAlex, and IEEE Xplore via KAIST proxy if configured). Returns paper metadata including title, authors, year, DOI, abstract, and citation count.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query (title, keywords, author name, etc.)",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 10, max: 50)",
                        "default": 10,
                    },
                    "year_from": {
                        "type": "integer",
                        "description": "Filter papers from this year onwards",
                    },
                    "year_to": {
                        "type": "integer",
                        "description": "Filter papers up to this year",
                    },
                    "source": {
                        "type": "string",
                        "enum": ["semantic_scholar", "crossref", "openalex", "ieee_xplore"],
                        "description": "Specific database to search (searches all if not specified)",
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="get_paper_by_doi",
            description="Retrieve detailed paper information using its DOI (Digital Object Identifier). Returns full metadata including abstract and citation information.",
            inputSchema={
                "type": "object",
                "properties": {
                    "doi": {
                        "type": "string",
                        "description": "DOI of the paper (e.g., '10.1038/nature12373')",
                    },
                },
                "required": ["doi"],
            },
        ),
        Tool(
            name="format_citation",
            description="Format a paper citation in various academic styles. Supports APA7, APA6, MLA9, Chicago, IEEE, Harvard, Vancouver, and ACS styles.",
            inputSchema={
                "type": "object",
                "properties": {
                    "paper": {
                        "type": "object",
                        "description": "Paper data with title, authors, year, etc.",
                        "properties": {
                            "title": {"type": "string"},
                            "authors": {
                                "type": "array",
                                "items": {
                                    "type": "object",
                                    "properties": {
                                        "family_name": {"type": "string"},
                                        "given_name": {"type": "string"},
                                    },
                                },
                            },
                            "year": {"type": "integer"},
                            "doi": {"type": "string"},
                            "journal": {"type": "string"},
                            "volume": {"type": "string"},
                            "issue": {"type": "string"},
                            "pages": {"type": "string"},
                        },
                        "required": ["title", "authors", "year"],
                    },
                    "style": {
                        "type": "string",
                        "enum": ["apa7", "apa6", "mla9", "chicago", "ieee", "harvard", "vancouver", "acs"],
                        "description": "Citation style (default: apa7)",
                        "default": "apa7",
                    },
                    "format": {
                        "type": "string",
                        "enum": ["bibliography", "in_text", "bibtex", "all"],
                        "description": "Output format: bibliography entry, in-text citation, BibTeX, or all formats",
                        "default": "all",
                    },
                },
                "required": ["paper"],
            },
        ),
        Tool(
            name="generate_bibtex",
            description="Generate BibTeX entries for one or more papers. Useful for LaTeX documents and reference managers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "papers": {
                        "type": "array",
                        "description": "List of papers to convert to BibTeX",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "authors": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "family_name": {"type": "string"},
                                            "given_name": {"type": "string"},
                                        },
                                    },
                                },
                                "year": {"type": "integer"},
                                "doi": {"type": "string"},
                                "journal": {"type": "string"},
                                "volume": {"type": "string"},
                                "issue": {"type": "string"},
                                "pages": {"type": "string"},
                            },
                            "required": ["title", "authors", "year"],
                        },
                    },
                },
                "required": ["papers"],
            },
        ),
        Tool(
            name="create_bibliography",
            description="Create a formatted bibliography from multiple papers. Supports various citation styles and can include relationship annotations.",
            inputSchema={
                "type": "object",
                "properties": {
                    "papers": {
                        "type": "array",
                        "description": "List of papers with optional relation types",
                        "items": {
                            "type": "object",
                            "properties": {
                                "title": {"type": "string"},
                                "authors": {
                                    "type": "array",
                                    "items": {
                                        "type": "object",
                                        "properties": {
                                            "family_name": {"type": "string"},
                                            "given_name": {"type": "string"},
                                        },
                                    },
                                },
                                "year": {"type": "integer"},
                                "doi": {"type": "string"},
                                "journal": {"type": "string"},
                                "relation": {
                                    "type": "string",
                                    "enum": ["supports", "contradicts", "extends", "cites", "related"],
                                    "description": "Relationship to the main paper",
                                },
                                "context": {
                                    "type": "string",
                                    "description": "Context or note about why this paper is cited",
                                },
                            },
                            "required": ["title", "authors", "year"],
                        },
                    },
                    "style": {
                        "type": "string",
                        "enum": ["apa7", "apa6", "mla9", "chicago", "ieee", "harvard", "vancouver", "acs"],
                        "description": "Citation style (default: apa7)",
                        "default": "apa7",
                    },
                    "include_annotations": {
                        "type": "boolean",
                        "description": "Include relationship annotations in output",
                        "default": False,
                    },
                },
                "required": ["papers"],
            },
        ),
        Tool(
            name="search_and_cite",
            description="Search for papers and automatically generate formatted citations. Combines search and citation formatting in one step.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query for papers",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 5)",
                        "default": 5,
                    },
                    "style": {
                        "type": "string",
                        "enum": ["apa7", "apa6", "mla9", "chicago", "ieee", "harvard", "vancouver", "acs"],
                        "description": "Citation style (default: apa7)",
                        "default": "apa7",
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="get_related_papers",
            description="Find papers related to a given DOI. Returns citing papers, references, and semantically similar papers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "doi": {
                        "type": "string",
                        "description": "DOI of the source paper",
                    },
                    "relation_type": {
                        "type": "string",
                        "enum": ["citations", "references", "similar"],
                        "description": "Type of related papers to find",
                        "default": "citations",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 10)",
                        "default": 10,
                    },
                },
                "required": ["doi"],
            },
        ),
        Tool(
            name="export_references",
            description="Export references to various formats (BibTeX, JSON, RIS). Useful for importing into reference managers.",
            inputSchema={
                "type": "object",
                "properties": {
                    "papers": {
                        "type": "array",
                        "description": "List of papers to export",
                        "items": {
                            "type": "object",
                        },
                    },
                    "format": {
                        "type": "string",
                        "enum": ["bibtex", "json", "ris"],
                        "description": "Export format",
                        "default": "bibtex",
                    },
                    "output_path": {
                        "type": "string",
                        "description": "Optional file path to save the export (returns content if not specified)",
                    },
                },
                "required": ["papers"],
            },
        ),
        # === IEEE Xplore 전용 검색 도구 ===
        Tool(
            name="search_ieee",
            description="Search IEEE Xplore via KAIST library proxy. Requires KAIST credentials in config. Returns papers from IEEE journals and conferences with full metadata.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {
                        "type": "string",
                        "description": "Search query for IEEE Xplore",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum number of results (default: 10, max: 100)",
                        "default": 10,
                    },
                    "year_from": {
                        "type": "integer",
                        "description": "Filter papers from this year onwards",
                    },
                    "year_to": {
                        "type": "integer",
                        "description": "Filter papers up to this year",
                    },
                },
                "required": ["query"],
            },
        ),
        # === 워크스페이스 관리 도구 ===
        Tool(
            name="workspace_init",
            description="Initialize a paper workspace for storing and managing papers locally. Creates directory structure with papers.jsonl, index.json, sections/, and exports/.",
            inputSchema={
                "type": "object",
                "properties": {
                    "path": {
                        "type": "string",
                        "description": "Workspace directory path (default: .paper_workspace in current directory)",
                    },
                    "name": {
                        "type": "string",
                        "description": "Workspace name",
                    },
                    "description": {
                        "type": "string",
                        "description": "Workspace description",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_add_paper",
            description="Add a paper to the local workspace. Automatically deduplicates by DOI/title. Can also add notes about the paper's relation to your research.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path (default: .paper_workspace)",
                    },
                    "paper": {
                        "type": "object",
                        "description": "Paper data to add",
                        "properties": {
                            "title": {"type": "string"},
                            "authors": {"type": "array"},
                            "year": {"type": "integer"},
                            "doi": {"type": "string"},
                            "abstract": {"type": "string"},
                            "journal": {"type": "string"},
                        },
                        "required": ["title", "authors", "year"],
                    },
                    "relation": {
                        "type": "string",
                        "enum": ["supports", "contradicts", "extends", "cites", "related"],
                        "description": "How this paper relates to your research",
                        "default": "cites",
                    },
                    "context": {
                        "type": "string",
                        "description": "Notes about why/how you're citing this paper",
                    },
                },
                "required": ["paper"],
            },
        ),
        Tool(
            name="workspace_search_and_save",
            description="Search for papers online and save results to local workspace. Combines search_papers and workspace_add_paper.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "query": {
                        "type": "string",
                        "description": "Search query",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum results to save (default: 10)",
                        "default": 10,
                    },
                    "year_from": {
                        "type": "integer",
                        "description": "Filter from year",
                    },
                    "year_to": {
                        "type": "integer",
                        "description": "Filter to year",
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="workspace_list_papers",
            description="List papers in the local workspace. Can filter by year or author.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "year": {
                        "type": "integer",
                        "description": "Filter by year",
                    },
                    "author": {
                        "type": "string",
                        "description": "Filter by author family name",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum results (default: 100)",
                        "default": 100,
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_search_local",
            description="Search papers stored in local workspace by title or abstract keywords.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "query": {
                        "type": "string",
                        "description": "Search keywords",
                    },
                },
                "required": ["query"],
            },
        ),
        Tool(
            name="workspace_get_paper",
            description="Get detailed information about a specific paper by DOI or ID.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "paper_id": {
                        "type": "string",
                        "description": "Paper DOI or ID",
                    },
                },
                "required": ["paper_id"],
            },
        ),
        Tool(
            name="workspace_add_note",
            description="Add or update notes for a paper in the workspace. Includes summary, key findings, quotes, and tags.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "paper_id": {
                        "type": "string",
                        "description": "Paper DOI or ID",
                    },
                    "relation": {
                        "type": "string",
                        "enum": ["supports", "contradicts", "extends", "cites", "related"],
                        "description": "Relation type",
                    },
                    "context": {
                        "type": "string",
                        "description": "Citation context",
                    },
                    "summary": {
                        "type": "string",
                        "description": "Paper summary",
                    },
                    "key_findings": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "List of key findings",
                    },
                    "quotes": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Important quotes from the paper",
                    },
                    "tags": {
                        "type": "array",
                        "items": {"type": "string"},
                        "description": "Tags for categorization",
                    },
                },
                "required": ["paper_id"],
            },
        ),
        Tool(
            name="workspace_write_section",
            description="Write or update a section of your paper (e.g., introduction, methods, results). Content is saved as Markdown.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "section": {
                        "type": "string",
                        "description": "Section name (e.g., 'introduction', 'methods', 'results', 'discussion')",
                    },
                    "content": {
                        "type": "string",
                        "description": "Section content in Markdown format",
                    },
                    "append": {
                        "type": "boolean",
                        "description": "Append to existing content instead of replacing",
                        "default": False,
                    },
                },
                "required": ["section", "content"],
            },
        ),
        Tool(
            name="workspace_read_section",
            description="Read a section of your paper.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "section": {
                        "type": "string",
                        "description": "Section name to read",
                    },
                },
                "required": ["section"],
            },
        ),
        Tool(
            name="workspace_list_sections",
            description="List all sections in the workspace.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_export",
            description="Export workspace papers to BibTeX or formatted bibliography.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "format": {
                        "type": "string",
                        "enum": ["bibtex", "bibliography"],
                        "description": "Export format",
                        "default": "bibtex",
                    },
                    "style": {
                        "type": "string",
                        "enum": ["apa7", "apa6", "mla9", "chicago", "ieee", "harvard", "vancouver", "acs"],
                        "description": "Citation style (for bibliography format)",
                        "default": "apa7",
                    },
                    "filename": {
                        "type": "string",
                        "description": "Output filename",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_summary",
            description="Get a summary of the workspace including paper count, sections, relations distribution, and year distribution.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_generate_viewer",
            description="Generate an interactive HTML viewer for the workspace. Shows papers, notes, sections, and statistics in a web interface.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "output": {
                        "type": "string",
                        "description": "Output HTML file path (default: viewer.html in workspace)",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_update_paper",
            description="Update a paper's metadata in the workspace. Automatically triggers Zotero sync and viewer regeneration.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "paper_id": {
                        "type": "string",
                        "description": "Paper DOI or ID to update",
                    },
                    "updates": {
                        "type": "object",
                        "description": "Fields to update (title, authors, year, doi, abstract, journal, etc.)",
                        "properties": {
                            "title": {"type": "string"},
                            "authors": {"type": "array"},
                            "year": {"type": "integer"},
                            "doi": {"type": "string"},
                            "abstract": {"type": "string"},
                            "journal": {"type": "string"},
                            "volume": {"type": "string"},
                            "pages": {"type": "string"},
                        },
                    },
                },
                "required": ["paper_id", "updates"],
            },
        ),
        Tool(
            name="workspace_delete_paper",
            description="Delete a paper from the workspace. Also removes associated notes. Triggers Zotero sync and viewer regeneration.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "paper_id": {
                        "type": "string",
                        "description": "Paper DOI or ID to delete",
                    },
                },
                "required": ["paper_id"],
            },
        ),
        Tool(
            name="workspace_apply_changes",
            description="Apply changes exported from the interactive HTML viewer. Processes add/update/delete operations and syncs to Zotero.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "changes": {
                        "type": "array",
                        "description": "Array of changes from viewer export",
                        "items": {
                            "type": "object",
                            "properties": {
                                "action": {
                                    "type": "string",
                                    "enum": ["add", "update", "delete"],
                                },
                                "paper_id": {"type": "string"},
                                "data": {"type": "object"},
                            },
                            "required": ["action", "paper_id"],
                        },
                    },
                    "changes_file": {
                        "type": "string",
                        "description": "Path to changes JSON file (alternative to changes array)",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_sync_zotero",
            description="Synchronize workspace with Zotero. Can import from Zotero, export to Zotero, or do bidirectional sync.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "direction": {
                        "type": "string",
                        "enum": ["import", "export", "bidirectional"],
                        "description": "Sync direction (default: bidirectional)",
                        "default": "bidirectional",
                    },
                    "collection": {
                        "type": "string",
                        "description": "Zotero collection name",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="workspace_integrated_search",
            description="Complete integrated workflow: search papers, save to workspace, sync to Zotero, and generate viewer. One command for full setup.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path (created if not exists)",
                    },
                    "query": {
                        "type": "string",
                        "description": "Search query for papers",
                    },
                    "limit": {
                        "type": "integer",
                        "description": "Maximum papers to add (default: 10)",
                        "default": 10,
                    },
                    "year_from": {
                        "type": "integer",
                        "description": "Filter from year",
                    },
                    "year_to": {
                        "type": "integer",
                        "description": "Filter to year",
                    },
                    "workspace_name": {
                        "type": "string",
                        "description": "Name for the workspace",
                    },
                },
                "required": ["query"],
            },
        ),
        # === KAIST 세션 관리 도구 ===
        Tool(
            name="kaist_import_cookies",
            description="Manually import browser cookies for KAIST library authentication. Use when automatic login fails (CAPTCHA, MFA, page structure changes). Provide either a cookie header string or a JSON cookie file path.",
            inputSchema={
                "type": "object",
                "properties": {
                    "cookie_string": {
                        "type": "string",
                        "description": "Cookie header string from browser DevTools (format: 'name1=val1; name2=val2')",
                    },
                    "cookie_file": {
                        "type": "string",
                        "description": "Path to JSON cookie file (EditThisCookie export or similar)",
                    },
                },
                "required": [],
            },
        ),
        # === 논문 작성 워크플로우 도구 ===
        Tool(
            name="paper_set_topic",
            description="Set the research topic and initialize paper writing workflow. Returns suggested sections based on paper type.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path (default: .paper_workspace)",
                    },
                    "topic": {
                        "type": "string",
                        "description": "Research topic (e.g., 'Physics-Informed Neural Networks')",
                    },
                    "title": {
                        "type": "string",
                        "description": "Paper title (auto-generated if not specified)",
                    },
                    "paper_type": {
                        "type": "string",
                        "enum": ["review", "research", "survey"],
                        "description": "Type of paper (default: review)",
                        "default": "review",
                    },
                },
                "required": ["topic"],
            },
        ),
        Tool(
            name="paper_get_sections",
            description="Get suggested sections for the paper based on paper type. Returns section names, descriptions, and writing prompts.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "paper_type": {
                        "type": "string",
                        "enum": ["review", "research", "survey"],
                        "description": "Paper type",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="paper_get_status",
            description="Get current paper writing progress including completed/pending sections and overall status.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="paper_merge_sections",
            description="Merge all written sections into a single Markdown file in proper order.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "output_filename": {
                        "type": "string",
                        "description": "Output filename (default: full_paper.md)",
                        "default": "full_paper.md",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="paper_to_latex",
            description="Convert all sections to a properly formatted LaTeX document for academic publication.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "title": {
                        "type": "string",
                        "description": "Paper title",
                    },
                    "author": {
                        "type": "string",
                        "description": "Author name (default: Paper Writer Generated)",
                    },
                    "output_filename": {
                        "type": "string",
                        "description": "Output filename (default: paper.tex)",
                        "default": "paper.tex",
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="paper_compile_pdf",
            description="Compile LaTeX document to PDF. Requires pdflatex installation.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "tex_filename": {
                        "type": "string",
                        "description": "LaTeX filename (default: paper.tex)",
                        "default": "paper.tex",
                    },
                    "clean": {
                        "type": "boolean",
                        "description": "Clean auxiliary files after compilation (default: true)",
                        "default": True,
                    },
                },
                "required": [],
            },
        ),
        Tool(
            name="paper_full_workflow",
            description="Complete paper generation workflow: search papers, configure workspace, and optionally compile to PDF. One-stop solution from topic to paper.",
            inputSchema={
                "type": "object",
                "properties": {
                    "topic": {
                        "type": "string",
                        "description": "Research topic for the paper",
                    },
                    "title": {
                        "type": "string",
                        "description": "Paper title (auto-generated if not specified)",
                    },
                    "paper_type": {
                        "type": "string",
                        "enum": ["review", "research", "survey"],
                        "description": "Type of paper",
                        "default": "review",
                    },
                    "search_limit": {
                        "type": "integer",
                        "description": "Number of papers to search (default: 40)",
                        "default": 40,
                    },
                    "year_from": {
                        "type": "integer",
                        "description": "Search papers from this year",
                    },
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                },
                "required": ["topic"],
            },
        ),
        Tool(
            name="paper_export_all",
            description="Export complete paper with BibTeX references. Generates Markdown, LaTeX, and optionally PDF.",
            inputSchema={
                "type": "object",
                "properties": {
                    "workspace": {
                        "type": "string",
                        "description": "Workspace path",
                    },
                    "title": {
                        "type": "string",
                        "description": "Paper title",
                    },
                    "author": {
                        "type": "string",
                        "description": "Author name",
                    },
                    "compile_pdf": {
                        "type": "boolean",
                        "description": "Also compile to PDF (default: true)",
                        "default": True,
                    },
                },
                "required": [],
            },
        ),
    ]


@server.call_tool()
async def call_tool(name: str, arguments: dict[str, Any]) -> list[TextContent]:
    """도구 호출 처리"""
    try:
        result = await _handle_tool(name, arguments)
        return [TextContent(type="text", text=json.dumps(result, ensure_ascii=False, indent=2))]
    except Exception as e:
        logger.exception(f"Tool error: {name}")
        error_result = {
            "success": False,
            "error": str(e),
            "error_type": type(e).__name__,
        }
        return [TextContent(type="text", text=json.dumps(error_result, ensure_ascii=False))]


async def _handle_tool(name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    """개별 도구 처리 로직"""
    config = load_config()

    if name == "search_papers":
        return await _search_papers(arguments, config)
    elif name == "get_paper_by_doi":
        return await _get_paper_by_doi(arguments, config)
    elif name == "format_citation":
        return await _format_citation(arguments)
    elif name == "generate_bibtex":
        return await _generate_bibtex(arguments)
    elif name == "create_bibliography":
        return await _create_bibliography(arguments)
    elif name == "search_and_cite":
        return await _search_and_cite(arguments, config)
    elif name == "get_related_papers":
        return await _get_related_papers(arguments, config)
    elif name == "export_references":
        return await _export_references(arguments)
    elif name == "search_ieee":
        return await _search_ieee(arguments, config)
    # 워크스페이스 관련 도구
    elif name == "workspace_init":
        return await _workspace_init(arguments)
    elif name == "workspace_add_paper":
        return await _workspace_add_paper(arguments)
    elif name == "workspace_search_and_save":
        return await _workspace_search_and_save(arguments, config)
    elif name == "workspace_list_papers":
        return await _workspace_list_papers(arguments)
    elif name == "workspace_search_local":
        return await _workspace_search_local(arguments)
    elif name == "workspace_get_paper":
        return await _workspace_get_paper(arguments)
    elif name == "workspace_add_note":
        return await _workspace_add_note(arguments)
    elif name == "workspace_write_section":
        return await _workspace_write_section(arguments)
    elif name == "workspace_read_section":
        return await _workspace_read_section(arguments)
    elif name == "workspace_list_sections":
        return await _workspace_list_sections(arguments)
    elif name == "workspace_export":
        return await _workspace_export(arguments)
    elif name == "workspace_summary":
        return await _workspace_summary(arguments)
    elif name == "workspace_generate_viewer":
        return await _workspace_generate_viewer(arguments)
    elif name == "workspace_update_paper":
        return await _workspace_update_paper(arguments)
    elif name == "workspace_delete_paper":
        return await _workspace_delete_paper(arguments)
    elif name == "workspace_apply_changes":
        return await _workspace_apply_changes(arguments)
    elif name == "workspace_sync_zotero":
        return await _workspace_sync_zotero(arguments)
    elif name == "workspace_integrated_search":
        return await _workspace_integrated_search(arguments, config)
    # KAIST 세션 관리 도구
    elif name == "kaist_import_cookies":
        return await _kaist_import_cookies(arguments, config)
    # 논문 작성 워크플로우 도구
    elif name == "paper_set_topic":
        return await _paper_set_topic(arguments)
    elif name == "paper_get_sections":
        return await _paper_get_sections(arguments)
    elif name == "paper_get_status":
        return await _paper_get_status(arguments)
    elif name == "paper_merge_sections":
        return await _paper_merge_sections(arguments)
    elif name == "paper_to_latex":
        return await _paper_to_latex(arguments)
    elif name == "paper_compile_pdf":
        return await _paper_compile_pdf(arguments)
    elif name == "paper_full_workflow":
        return await _paper_full_workflow(arguments, config)
    elif name == "paper_export_all":
        return await _paper_export_all(arguments)
    else:
        return {"success": False, "error": f"Unknown tool: {name}"}


async def _search_papers(arguments: dict, config) -> dict:
    """논문 검색"""
    query = arguments["query"]
    limit = min(arguments.get("limit", 10), 50)
    year_from = arguments.get("year_from")
    year_to = arguments.get("year_to")
    source = arguments.get("source")

    searcher = _create_searcher(config)

    year_range = None
    if year_from or year_to:
        year_range = (year_from or 1900, year_to or 2030)

    sources = [source] if source else None
    papers = searcher.search(query, limit, year_range, sources)

    return {
        "success": True,
        "query": query,
        "total_results": len(papers),
        "papers": [paper_to_dict(p) for p in papers],
    }


async def _get_paper_by_doi(arguments: dict, config) -> dict:
    """DOI로 논문 조회"""
    doi = arguments["doi"]

    searcher = _create_searcher(config)
    paper = searcher.get_by_doi(doi)

    if not paper:
        return {
            "success": False,
            "error": f"Paper not found for DOI: {doi}",
        }

    return {
        "success": True,
        "paper": paper_to_dict(paper),
    }


async def _format_citation(arguments: dict) -> dict:
    """인용 포맷팅"""
    paper_data = arguments["paper"]
    style_name = arguments.get("style", "apa7").upper()
    output_format = arguments.get("format", "all")

    paper = dict_to_paper(paper_data)
    style = CitationStyle[style_name]
    formatter = CitationFormatter(style)

    result = {"success": True, "style": style_name.lower()}

    if output_format in ("bibliography", "all"):
        result["bibliography"] = formatter.format_bibliography_entry(paper)

    if output_format in ("in_text", "all"):
        result["in_text"] = formatter.format_in_text(paper)

    if output_format in ("bibtex", "all"):
        bib_gen = BibTeXGenerator()
        result["bibtex"] = bib_gen.generate_entry(paper)

    return result


async def _generate_bibtex(arguments: dict) -> dict:
    """BibTeX 생성"""
    papers_data = arguments["papers"]
    papers = [dict_to_paper(p) for p in papers_data]

    bib_gen = BibTeXGenerator()
    bibtex = bib_gen.generate_from_papers(papers)

    return {
        "success": True,
        "bibtex": bibtex,
        "entry_count": len(papers),
    }


async def _create_bibliography(arguments: dict) -> dict:
    """참고문헌 목록 생성"""
    papers_data = arguments["papers"]
    style_name = arguments.get("style", "apa7").upper()
    include_annotations = arguments.get("include_annotations", False)

    style = CitationStyle[style_name]
    bibliography = Bibliography(style=style)
    formatter = CitationFormatter(style)

    for paper_data in papers_data:
        paper = dict_to_paper(paper_data)
        relation_str = paper_data.get("relation", "cites").upper()
        relation = RelationType[relation_str] if relation_str in RelationType.__members__ else RelationType.CITES
        context = paper_data.get("context")
        bibliography.add_citation(paper, relation, context)

    formatted = formatter.format_bibliography(bibliography)

    result = {
        "success": True,
        "style": style_name.lower(),
        "bibliography": formatted,
        "citation_count": len(bibliography.citations),
    }

    if include_annotations:
        annotations = []
        for cit in bibliography.citations:
            annotations.append({
                "reference_number": cit.reference_number,
                "relation": cit.relation_type.value,
                "context": cit.context,
            })
        result["annotations"] = annotations

    return result


async def _search_and_cite(arguments: dict, config) -> dict:
    """검색 및 인용 포맷팅"""
    query = arguments["query"]
    limit = arguments.get("limit", 5)
    style_name = arguments.get("style", "apa7").upper()

    # 검색
    searcher = _create_searcher(config)
    papers = searcher.search(query, limit)

    if not papers:
        return {
            "success": True,
            "query": query,
            "message": "No papers found",
            "results": [],
        }

    # 인용 포맷팅
    style = CitationStyle[style_name]
    formatter = CitationFormatter(style)
    bib_gen = BibTeXGenerator()

    results = []
    for paper in papers:
        results.append({
            "paper": paper_to_dict(paper),
            "citations": {
                "in_text": formatter.format_in_text(paper),
                "bibliography": formatter.format_bibliography_entry(paper),
                "bibtex": bib_gen.generate_entry(paper),
            },
        })

    return {
        "success": True,
        "query": query,
        "style": style_name.lower(),
        "total_results": len(results),
        "results": results,
    }


async def _get_related_papers(arguments: dict, config) -> dict:
    """관련 논문 조회"""
    doi = arguments["doi"]
    relation_type = arguments.get("relation_type", "citations")
    limit = arguments.get("limit", 10)

    searcher = _create_searcher(config)

    # 원본 논문 조회
    source_paper = searcher.get_by_doi(doi)
    if not source_paper:
        return {
            "success": False,
            "error": f"Source paper not found: {doi}",
        }

    # 관련 논문은 Semantic Scholar API로 조회 가능
    # 현재는 제목 기반 검색으로 대체
    related_query = source_paper.title.split(":")[0]  # 첫 부분으로 검색
    related = searcher.search(related_query, limit + 1)  # 자기 자신 제외하기 위해 +1

    # 자기 자신 제외
    related_papers = [p for p in related if p.doi != doi][:limit]

    return {
        "success": True,
        "source_doi": doi,
        "source_title": source_paper.title,
        "relation_type": relation_type,
        "total_results": len(related_papers),
        "related_papers": [paper_to_dict(p) for p in related_papers],
    }


async def _export_references(arguments: dict) -> dict:
    """참고문헌 내보내기"""
    papers_data = arguments["papers"]
    export_format = arguments.get("format", "bibtex")
    output_path = arguments.get("output_path")

    papers = [dict_to_paper(p) for p in papers_data]

    if export_format == "bibtex":
        bib_gen = BibTeXGenerator()
        content = bib_gen.generate_from_papers(papers)
    elif export_format == "json":
        content = json.dumps(
            {"papers": [paper_to_dict(p) for p in papers]},
            ensure_ascii=False,
            indent=2,
        )
    elif export_format == "ris":
        # RIS 형식 생성
        ris_entries = []
        for paper in papers:
            entry = [
                "TY  - JOUR",
                f"TI  - {paper.title}",
            ]
            for author in paper.authors:
                entry.append(f"AU  - {author.family_name}, {author.given_name}")
            entry.append(f"PY  - {paper.year}")
            if paper.journal:
                entry.append(f"JO  - {paper.journal}")
            if paper.volume:
                entry.append(f"VL  - {paper.volume}")
            if paper.issue:
                entry.append(f"IS  - {paper.issue}")
            if paper.pages:
                entry.append(f"SP  - {paper.pages}")
            if paper.doi:
                entry.append(f"DO  - {paper.doi}")
            if paper.abstract:
                entry.append(f"AB  - {paper.abstract}")
            entry.append("ER  - ")
            ris_entries.append("\n".join(entry))
        content = "\n\n".join(ris_entries)
    else:
        return {"success": False, "error": f"Unknown format: {export_format}"}

    if output_path:
        Path(output_path).write_text(content, encoding="utf-8")
        return {
            "success": True,
            "format": export_format,
            "output_path": output_path,
            "entry_count": len(papers),
        }

    return {
        "success": True,
        "format": export_format,
        "content": content,
        "entry_count": len(papers),
    }


async def _search_ieee(arguments: dict, config) -> dict:
    """IEEE Xplore 전용 검색"""
    if not config.kaist.username or not config.kaist.password:
        return {
            "success": False,
            "error": "KAIST 자격증명이 설정되지 않았습니다. "
                     "config.yaml에 kaist.username/password를 설정하거나 "
                     "환경변수 KAIST_USERNAME/KAIST_PASSWORD를 설정하세요.",
        }

    query = arguments["query"]
    limit = min(arguments.get("limit", 10), 100)
    year_from = arguments.get("year_from")
    year_to = arguments.get("year_to")

    try:
        from paper_writer.search.kaist_session import KAISTSessionManager
        from paper_writer.search.ieee_xplore import IEEEXploreClient

        session_mgr = KAISTSessionManager(
            username=config.kaist.username,
            password=config.kaist.password,
            cookie_path=config.kaist.cookie_path or None,
            session_max_age_hours=config.kaist.session_max_age_hours,
        )
        ieee_client = IEEEXploreClient(
            session_manager=session_mgr,
            api_key=config.kaist.ieee_api_key,
        )

        year_range = None
        if year_from or year_to:
            year_range = (year_from or 1900, year_to or 2030)

        papers = ieee_client.search(query, limit, year_range)

        return {
            "success": True,
            "source": "ieee_xplore",
            "query": query,
            "total_results": len(papers),
            "papers": [paper_to_dict(p) for p in papers],
        }
    except Exception as e:
        return {
            "success": False,
            "error": f"IEEE Xplore 검색 오류: {str(e)}",
        }


# === KAIST 세션 관리 도구 구현 ===

async def _kaist_import_cookies(arguments: dict, config) -> dict:
    """KAIST 쿠키 수동 임포트"""
    if not config.kaist.username or not config.kaist.password:
        return {
            "success": False,
            "error": "KAIST 자격증명이 설정되지 않았습니다. "
                     "config.yaml에 kaist.username/password를 설정하세요.",
        }

    cookie_string = arguments.get("cookie_string")
    cookie_file = arguments.get("cookie_file")

    if not cookie_string and not cookie_file:
        return {
            "success": False,
            "error": "cookie_string 또는 cookie_file 중 하나를 지정해야 합니다.",
        }

    from paper_writer.search.kaist_session import KAISTSessionManager

    session_mgr = KAISTSessionManager(
        username=config.kaist.username,
        password=config.kaist.password,
        cookie_path=config.kaist.cookie_path or None,
        session_max_age_hours=config.kaist.session_max_age_hours,
    )

    success = session_mgr.import_cookies_from_browser(
        cookie_string=cookie_string,
        cookie_file=cookie_file,
    )

    if success:
        return {
            "success": True,
            "message": "쿠키 임포트 완료. IEEE Xplore 검색을 시도해보세요.",
        }
    else:
        return {
            "success": False,
            "error": "쿠키 임포트 실패. 쿠키 형식을 확인하세요.",
        }


# === 워크스페이스 도구 구현 ===

def _get_workspace(arguments: dict) -> PaperWorkspace:
    """워크스페이스 인스턴스 가져오기"""
    path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)
    return PaperWorkspace(path)


async def _workspace_init(arguments: dict) -> dict:
    """워크스페이스 초기화"""
    path = arguments.get("path") or str(DEFAULT_WORKSPACE)
    name = arguments.get("name") or Path(path).name
    description = arguments.get("description", "")

    workspace = PaperWorkspace(path)
    workspace.update_metadata(name=name, description=description)

    return {
        "success": True,
        "path": str(workspace.path),
        "structure": {
            "papers_file": str(workspace.papers_file),
            "index_file": str(workspace.index_file),
            "sections_dir": str(workspace.sections_dir),
            "exports_dir": str(workspace.exports_dir),
        },
        "metadata": workspace.get_metadata(),
    }


async def _workspace_add_paper(arguments: dict) -> dict:
    """워크스페이스에 논문 추가"""
    workspace = _get_workspace(arguments)
    paper_data = arguments["paper"]
    relation = arguments.get("relation", "cites")
    context = arguments.get("context", "")

    paper = dict_to_paper(paper_data)
    result = workspace.add_paper(paper, relation, context)

    return {
        "success": True,
        **result,
    }


async def _workspace_search_and_save(arguments: dict, config) -> dict:
    """검색 후 워크스페이스에 저장"""
    workspace = _get_workspace(arguments)
    query = arguments["query"]
    limit = min(arguments.get("limit", 10), 50)
    year_from = arguments.get("year_from")
    year_to = arguments.get("year_to")

    searcher = _create_searcher(config)

    year_range = None
    if year_from or year_to:
        year_range = (year_from or 1900, year_to or 2030)

    papers = searcher.search(query, limit, year_range)

    # 검색 기록 저장
    workspace.add_search_history(query, len(papers))

    # 논문 저장
    results = workspace.add_papers(papers)

    return {
        "success": True,
        "query": query,
        "searched": len(papers),
        "added": results["added"],
        "skipped": results["skipped"],
        "workspace": str(workspace.path),
    }


async def _workspace_list_papers(arguments: dict) -> dict:
    """워크스페이스 논문 목록"""
    workspace = _get_workspace(arguments)
    year = arguments.get("year")
    author = arguments.get("author")
    limit = arguments.get("limit", 100)

    papers = workspace.list_papers(year=year, author=author, limit=limit)

    return {
        "success": True,
        "total": len(papers),
        "papers": papers,
    }


async def _workspace_search_local(arguments: dict) -> dict:
    """로컬 논문 검색"""
    workspace = _get_workspace(arguments)
    query = arguments["query"]

    papers = workspace.search_papers(query)

    return {
        "success": True,
        "query": query,
        "total": len(papers),
        "papers": papers,
    }


async def _workspace_get_paper(arguments: dict) -> dict:
    """논문 상세 조회"""
    workspace = _get_workspace(arguments)
    paper_id = arguments["paper_id"]

    paper = workspace.get_paper(paper_id)
    note = workspace.get_note(paper_id)

    if not paper:
        return {
            "success": False,
            "error": f"Paper not found: {paper_id}",
        }

    return {
        "success": True,
        "paper": paper,
        "note": note,
    }


async def _workspace_add_note(arguments: dict) -> dict:
    """논문 노트 추가"""
    workspace = _get_workspace(arguments)
    paper_id = arguments["paper_id"]

    note_args = {}
    for key in ["relation", "context", "summary", "key_findings", "quotes", "tags"]:
        if key in arguments:
            note_args[key] = arguments[key]

    result = workspace.add_note(paper_id, **note_args)

    return {
        "success": True,
        **result,
    }


async def _workspace_write_section(arguments: dict) -> dict:
    """섹션 작성"""
    workspace = _get_workspace(arguments)
    section = arguments["section"]
    content = arguments["content"]
    append = arguments.get("append", False)

    if append:
        result = workspace.append_to_section(section, content)
    else:
        result = workspace.write_section(section, content)

    return {
        "success": True,
        **result,
    }


async def _workspace_read_section(arguments: dict) -> dict:
    """섹션 읽기"""
    workspace = _get_workspace(arguments)
    section = arguments["section"]

    content = workspace.read_section(section)

    if content is None:
        return {
            "success": False,
            "error": f"Section not found: {section}",
        }

    return {
        "success": True,
        "section": section,
        "content": content,
    }


async def _workspace_list_sections(arguments: dict) -> dict:
    """섹션 목록"""
    workspace = _get_workspace(arguments)
    sections = workspace.list_sections()

    return {
        "success": True,
        "sections": sections,
    }


async def _workspace_export(arguments: dict) -> dict:
    """워크스페이스 내보내기"""
    workspace = _get_workspace(arguments)
    export_format = arguments.get("format", "bibtex")
    style = arguments.get("style", "apa7")
    filename = arguments.get("filename")

    if export_format == "bibtex":
        filename = filename or "references.bib"
        result = workspace.export_bibtex(filename)
    else:
        filename = filename or "bibliography.md"
        result = workspace.export_bibliography(style, filename)

    return {
        "success": True,
        **result,
    }


async def _workspace_summary(arguments: dict) -> dict:
    """워크스페이스 요약"""
    workspace = _get_workspace(arguments)
    summary = workspace.get_summary()

    return {
        "success": True,
        **summary,
    }


async def _workspace_generate_viewer(arguments: dict) -> dict:
    """워크스페이스 뷰어 생성"""
    from paper_writer.storage.viewer import WorkspaceViewer

    workspace = _get_workspace(arguments)
    output = arguments.get("output") or str(workspace.path / "viewer.html")

    viewer = WorkspaceViewer(workspace)
    viewer.generate_html(output)

    return {
        "success": True,
        "output": output,
        "message": f"Viewer generated at {output}",
    }


async def _workspace_update_paper(arguments: dict) -> dict:
    """논문 정보 업데이트"""
    workspace = _get_workspace(arguments)
    paper_id = arguments["paper_id"]
    updates = arguments["updates"]

    result = workspace.update_paper(paper_id, updates)

    return {
        "success": True,
        **result,
    }


async def _workspace_delete_paper(arguments: dict) -> dict:
    """논문 삭제"""
    workspace = _get_workspace(arguments)
    paper_id = arguments["paper_id"]

    result = workspace.delete_paper(paper_id)

    return {
        "success": True,
        **result,
    }


async def _workspace_apply_changes(arguments: dict) -> dict:
    """Viewer에서 내보낸 변경사항 적용"""
    workspace = _get_workspace(arguments)

    # 변경사항 로드 (배열 또는 파일)
    changes = arguments.get("changes")
    changes_file = arguments.get("changes_file")

    if changes_file:
        import json
        with open(changes_file, 'r', encoding='utf-8') as f:
            data = json.load(f)
            changes = data.get("changes", [])

    if not changes:
        return {
            "success": False,
            "error": "No changes provided. Provide 'changes' array or 'changes_file' path.",
        }

    results = {
        "added": 0,
        "updated": 0,
        "deleted": 0,
        "errors": [],
    }

    for change in changes:
        action = change.get("action")
        paper_id = change.get("paper_id")
        data = change.get("data", {})

        try:
            if action == "add":
                paper_data = data.get("paper", {})
                note_data = data.get("note", {})

                # Paper 객체 생성 및 추가
                paper = dict_to_paper(paper_data)
                add_result = workspace.add_paper(
                    paper,
                    relation=note_data.get("relation", "cites"),
                    context=note_data.get("context", "")
                )
                if add_result.get("added"):
                    results["added"] += 1

            elif action == "update":
                paper_data = data.get("paper", {})
                note_data = data.get("note", {})

                # 논문 업데이트
                if paper_data:
                    workspace.update_paper(paper_id, paper_data)

                # 노트 업데이트
                if note_data:
                    workspace.add_note(paper_id, **note_data)

                results["updated"] += 1

            elif action == "delete":
                delete_result = workspace.delete_paper(paper_id)
                if delete_result.get("deleted"):
                    results["deleted"] += 1

        except Exception as e:
            results["errors"].append({
                "paper_id": paper_id,
                "action": action,
                "error": str(e),
            })

    return {
        "success": True,
        "applied": results["added"] + results["updated"] + results["deleted"],
        **results,
    }


async def _workspace_sync_zotero(arguments: dict) -> dict:
    """Zotero 동기화"""
    workspace = _get_workspace(arguments)
    direction = arguments.get("direction", "bidirectional")
    collection = arguments.get("collection")

    if collection:
        workspace.update_settings(zotero_collection=collection)

    if direction == "import":
        result = workspace.sync_from_zotero(collection)
    elif direction == "export":
        result = workspace._sync_to_zotero()
    else:  # bidirectional
        result = workspace.sync_zotero_bidirectional()

    return {
        "success": True,
        "direction": direction,
        **result,
    }


async def _workspace_integrated_search(arguments: dict, config) -> dict:
    """통합 워크플로우: 검색 + 저장 + Zotero + Viewer"""
    workspace_path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)
    query = arguments["query"]
    limit = min(arguments.get("limit", 10), 50)
    year_from = arguments.get("year_from")
    year_to = arguments.get("year_to")
    workspace_name = arguments.get("workspace_name")

    # 워크스페이스 초기화
    workspace = PaperWorkspace(
        workspace_path,
        auto_sync_zotero=True,
        auto_generate_viewer=True
    )

    if workspace_name:
        workspace.update_metadata(name=workspace_name)

    # 통합 검색 및 저장
    result = workspace.search_and_save(
        query=query,
        limit=limit,
        year_from=year_from,
        year_to=year_to,
    )

    return {
        "success": True,
        "workflow": "integrated_search",
        **result,
        "message": f"Searched '{query}', added {result['added']} papers. Viewer available at {result.get('viewer_path')}",
    }


# === 논문 작성 워크플로우 도구 구현 ===

def _get_paper_generator(arguments: dict):
    """PaperGenerator 인스턴스 가져오기"""
    from paper_writer.workflow.paper_generator import PaperGenerator
    path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)
    return PaperGenerator(path)


def _get_latex_converter(arguments: dict):
    """LatexConverter 인스턴스 가져오기"""
    from paper_writer.workflow.latex_converter import LatexConverter
    path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)
    return LatexConverter(path)


async def _paper_set_topic(arguments: dict) -> dict:
    """논문 주제 설정"""
    generator = _get_paper_generator(arguments)
    topic = arguments["topic"]
    title = arguments.get("title", "")
    paper_type = arguments.get("paper_type", "review")

    result = generator.set_topic(topic, title, paper_type)
    sections = generator.get_suggested_sections(paper_type)

    return {
        "success": True,
        **result,
        "suggested_sections": sections,
        "message": f"Topic set to '{topic}'. {len(sections)} sections suggested for {paper_type} paper.",
    }


async def _paper_get_sections(arguments: dict) -> dict:
    """섹션 제안 가져오기"""
    generator = _get_paper_generator(arguments)
    paper_type = arguments.get("paper_type")

    sections = generator.get_suggested_sections(paper_type)

    return {
        "success": True,
        "paper_type": paper_type or generator.config.get("paper_type", "review"),
        "sections": sections,
        "total": len(sections),
        "required_count": len([s for s in sections if s["required"]]),
    }


async def _paper_get_status(arguments: dict) -> dict:
    """논문 작성 현황"""
    generator = _get_paper_generator(arguments)
    status = generator.get_paper_status()

    return {
        "success": True,
        **status,
    }


async def _paper_merge_sections(arguments: dict) -> dict:
    """섹션 병합"""
    generator = _get_paper_generator(arguments)
    output_filename = arguments.get("output_filename", "full_paper.md")

    result = generator.merge_sections(output_filename)

    return {
        "success": True,
        **result,
        "message": f"Merged {result['total_sections']} sections into {result['output']}",
    }


async def _paper_to_latex(arguments: dict) -> dict:
    """LaTeX 변환"""
    converter = _get_latex_converter(arguments)
    generator = _get_paper_generator(arguments)

    title = arguments.get("title") or generator.config.get("title", "Paper Title")
    author = arguments.get("author", "Paper Writer Generated")
    output_filename = arguments.get("output_filename", "paper.tex")

    result = converter.convert_sections_to_latex(
        title=title,
        author=author,
        output_filename=output_filename,
    )

    return {
        "success": True,
        **result,
        "message": f"LaTeX document created at {result['output']}",
    }


async def _paper_compile_pdf(arguments: dict) -> dict:
    """PDF 컴파일"""
    converter = _get_latex_converter(arguments)
    tex_filename = arguments.get("tex_filename", "paper.tex")
    clean = arguments.get("clean", True)

    result = converter.compile_pdf(tex_filename, clean)

    if result.get("success"):
        return {
            **result,
            "message": f"PDF compiled successfully: {result['pdf_path']}",
        }
    else:
        return result


async def _paper_full_workflow(arguments: dict, config) -> dict:
    """전체 논문 작성 워크플로우"""
    topic = arguments["topic"]
    title = arguments.get("title", "")
    paper_type = arguments.get("paper_type", "review")
    search_limit = arguments.get("search_limit", 40)
    year_from = arguments.get("year_from")
    workspace_path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)

    results = {
        "topic": topic,
        "steps_completed": [],
    }

    # 1. 워크스페이스 초기화 및 논문 검색
    workspace = PaperWorkspace(
        workspace_path,
        auto_sync_zotero=True,
        auto_generate_viewer=True
    )

    # 2. 주제 설정
    generator = _get_paper_generator({"workspace": workspace_path})
    topic_result = generator.set_topic(topic, title, paper_type)
    results["title"] = topic_result["title"]
    results["paper_type"] = paper_type
    results["steps_completed"].append("topic_set")

    # 3. 논문 검색 및 저장
    searcher = _create_searcher(config)

    year_range = None
    if year_from:
        year_range = (year_from, 2030)

    papers = searcher.search(topic, search_limit, year_range)
    add_result = workspace.add_papers(papers)

    results["papers_searched"] = len(papers)
    results["papers_added"] = add_result["added"]
    results["steps_completed"].append("papers_searched")

    # 4. Zotero 동기화
    try:
        sync_result = workspace._sync_to_zotero()
        results["zotero_synced"] = sync_result.get("exported", 0)
        results["steps_completed"].append("zotero_synced")
    except Exception as e:
        results["zotero_error"] = str(e)

    # 5. 뷰어 생성
    try:
        from paper_writer.storage.viewer import WorkspaceViewer
        viewer = WorkspaceViewer(workspace)
        viewer_path = str(workspace.path / "viewer.html")
        viewer.generate_html(viewer_path)
        results["viewer_path"] = viewer_path
        results["steps_completed"].append("viewer_generated")
    except Exception as e:
        results["viewer_error"] = str(e)

    # 6. BibTeX 내보내기
    try:
        bib_result = workspace.export_bibtex("references.bib")
        results["bibtex_path"] = bib_result.get("path")
        results["steps_completed"].append("bibtex_exported")
    except Exception as e:
        results["bibtex_error"] = str(e)

    # 7. 섹션 제안
    sections = generator.get_suggested_sections(paper_type)
    results["suggested_sections"] = [s["name"] for s in sections if s["required"]]

    return {
        "success": True,
        "workflow": "full_paper_workflow",
        **results,
        "next_steps": [
            "Write each section using workspace_write_section tool",
            "Use paper_merge_sections to combine all sections",
            "Use paper_to_latex to convert to LaTeX",
            "Use paper_compile_pdf to generate PDF",
        ],
        "message": f"Workflow initialized for '{topic}'. Found {len(papers)} papers. Ready to write sections: {', '.join(results['suggested_sections'])}",
    }


async def _paper_export_all(arguments: dict) -> dict:
    """전체 논문 내보내기 (Markdown + LaTeX + PDF)"""
    workspace_path = arguments.get("workspace") or str(DEFAULT_WORKSPACE)
    generator = _get_paper_generator({"workspace": workspace_path})
    converter = _get_latex_converter({"workspace": workspace_path})

    title = arguments.get("title") or generator.config.get("title", "Paper Title")
    author = arguments.get("author", "Paper Writer Generated")
    compile_pdf = arguments.get("compile_pdf", True)

    results = {
        "exports": [],
    }

    # 1. BibTeX 내보내기
    workspace = _get_workspace({"workspace": workspace_path})
    try:
        bib_result = workspace.export_bibtex("references.bib")
        results["bibtex"] = bib_result
        results["exports"].append("bibtex")
    except Exception as e:
        results["bibtex_error"] = str(e)

    # 2. Markdown 병합
    try:
        md_result = generator.merge_sections("full_paper.md")
        results["markdown"] = md_result
        results["exports"].append("markdown")
    except Exception as e:
        results["markdown_error"] = str(e)

    # 3. LaTeX 변환
    try:
        latex_result = converter.convert_sections_to_latex(
            title=title,
            author=author,
            output_filename="paper.tex",
        )
        results["latex"] = latex_result
        results["exports"].append("latex")
    except Exception as e:
        results["latex_error"] = str(e)

    # 4. PDF 컴파일
    if compile_pdf:
        try:
            pdf_result = converter.compile_pdf("paper.tex")
            results["pdf"] = pdf_result
            if pdf_result.get("success"):
                results["exports"].append("pdf")
        except Exception as e:
            results["pdf_error"] = str(e)

    return {
        "success": True,
        "title": title,
        "author": author,
        **results,
        "message": f"Exported {len(results['exports'])} formats: {', '.join(results['exports'])}",
    }


async def main():
    """MCP 서버 실행"""
    logger.info("Starting Paper Writer MCP Server...")
    async with stdio_server() as (read_stream, write_stream):
        await server.run(read_stream, write_stream, server.create_initialization_options())


def run_server():
    """동기 엔트리포인트"""
    import asyncio
    asyncio.run(main())


if __name__ == "__main__":
    run_server()
