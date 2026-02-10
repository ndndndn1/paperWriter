"""설정 관리 모듈

YAML 설정 파일을 지원합니다.
우선순위: 환경변수 > config.yaml > config.json > 기본값
"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

# PyYAML이 없으면 JSON만 사용
try:
    import yaml
    HAS_YAML = True
except ImportError:
    HAS_YAML = False


@dataclass
class ZoteroConfig:
    """Zotero 설정"""
    library_id: str = ""
    library_type: str = "user"  # "user" or "group"
    api_key: str = ""


@dataclass
class APIConfig:
    """API 설정"""
    semantic_scholar_key: Optional[str] = None
    scite_api_key: Optional[str] = None
    email: Optional[str] = None  # CrossRef/OpenAlex polite pool


@dataclass
class KAISTConfig:
    """KAIST 도서관 프록시 설정"""
    username: str = ""
    password: str = ""
    cookie_path: str = ""  # default: ~/.config/paper_writer/kaist_cookies.json
    session_max_age_hours: int = 12
    ieee_api_key: Optional[str] = None


@dataclass
class ExportConfig:
    """내보내기 설정"""
    default_citation_style: str = "apa7"
    output_dir: str = "./output"
    bibtex_file: str = "references.bib"


@dataclass
class Config:
    """전체 설정"""
    zotero: ZoteroConfig = field(default_factory=ZoteroConfig)
    api: APIConfig = field(default_factory=APIConfig)
    export: ExportConfig = field(default_factory=ExportConfig)
    kaist: KAISTConfig = field(default_factory=KAISTConfig)

    @classmethod
    def from_dict(cls, data: dict) -> "Config":
        """딕셔너리에서 설정 생성"""
        config = cls()

        if "zotero" in data:
            config.zotero = ZoteroConfig(**data["zotero"])
        if "api" in data:
            config.api = APIConfig(**data["api"])
        if "export" in data:
            config.export = ExportConfig(**data["export"])
        if "kaist" in data:
            config.kaist = KAISTConfig(**data["kaist"])

        return config

    @classmethod
    def from_env(cls) -> "Config":
        """환경변수에서 설정 로드"""
        config = cls()

        # Zotero
        if val := os.environ.get("ZOTERO_LIBRARY_ID"):
            config.zotero.library_id = val
        if val := os.environ.get("ZOTERO_API_KEY"):
            config.zotero.api_key = val
        if val := os.environ.get("ZOTERO_LIBRARY_TYPE"):
            config.zotero.library_type = val

        # API
        if val := os.environ.get("SEMANTIC_SCHOLAR_API_KEY"):
            config.api.semantic_scholar_key = val
        if val := os.environ.get("SCITE_API_KEY"):
            config.api.scite_api_key = val
        if val := os.environ.get("PAPER_WRITER_EMAIL"):
            config.api.email = val

        # Export
        if val := os.environ.get("PAPER_WRITER_CITATION_STYLE"):
            config.export.default_citation_style = val

        # KAIST
        if val := os.environ.get("KAIST_USERNAME"):
            config.kaist.username = val
        if val := os.environ.get("KAIST_PASSWORD"):
            config.kaist.password = val
        if val := os.environ.get("KAIST_COOKIE_PATH"):
            config.kaist.cookie_path = val
        if val := os.environ.get("KAIST_SESSION_MAX_AGE"):
            config.kaist.session_max_age_hours = int(val)
        if val := os.environ.get("IEEE_API_KEY"):
            config.kaist.ieee_api_key = val

        return config

    def to_dict(self) -> dict:
        """딕셔너리로 변환"""
        return {
            "zotero": {
                "library_id": self.zotero.library_id,
                "library_type": self.zotero.library_type,
                "api_key": self.zotero.api_key,
            },
            "api": {
                "semantic_scholar_key": self.api.semantic_scholar_key,
                "scite_api_key": self.api.scite_api_key,
                "email": self.api.email,
            },
            "export": {
                "default_citation_style": self.export.default_citation_style,
                "output_dir": self.export.output_dir,
                "bibtex_file": self.export.bibtex_file,
            },
            "kaist": {
                "username": self.kaist.username,
                "password": "***" if self.kaist.password else "",
                "cookie_path": self.kaist.cookie_path,
                "session_max_age_hours": self.kaist.session_max_age_hours,
                "ieee_api_key": self.kaist.ieee_api_key,
            },
        }

    def merge(self, other: "Config") -> "Config":
        """다른 설정과 병합 (other가 우선)"""
        merged = Config()

        # Zotero
        merged.zotero.library_id = other.zotero.library_id or self.zotero.library_id
        merged.zotero.library_type = other.zotero.library_type or self.zotero.library_type
        merged.zotero.api_key = other.zotero.api_key or self.zotero.api_key

        # API
        merged.api.semantic_scholar_key = other.api.semantic_scholar_key or self.api.semantic_scholar_key
        merged.api.scite_api_key = other.api.scite_api_key or self.api.scite_api_key
        merged.api.email = other.api.email or self.api.email

        # Export
        merged.export.default_citation_style = other.export.default_citation_style or self.export.default_citation_style
        merged.export.output_dir = other.export.output_dir or self.export.output_dir
        merged.export.bibtex_file = other.export.bibtex_file or self.export.bibtex_file

        # KAIST
        merged.kaist.username = other.kaist.username or self.kaist.username
        merged.kaist.password = other.kaist.password or self.kaist.password
        merged.kaist.cookie_path = other.kaist.cookie_path or self.kaist.cookie_path
        merged.kaist.session_max_age_hours = other.kaist.session_max_age_hours or self.kaist.session_max_age_hours
        merged.kaist.ieee_api_key = other.kaist.ieee_api_key or self.kaist.ieee_api_key

        return merged


def get_config_paths() -> list[Path]:
    """설정 파일 경로 목록 반환 (우선순위 순)"""
    paths = []

    # 1. 환경변수로 지정된 경로
    if env_path := os.environ.get("PAPER_WRITER_CONFIG"):
        paths.append(Path(env_path))

    # 2. 현재 디렉토리
    paths.extend([
        Path("./config.yaml"),
        Path("./config.yml"),
        Path("./paper_writer.yaml"),
        Path("./paper_writer.yml"),
        Path("./paper_writer.json"),
    ])

    # 3. 홈 디렉토리
    home_config_dir = Path.home() / ".config" / "paper_writer"
    paths.extend([
        home_config_dir / "config.yaml",
        home_config_dir / "config.yml",
        home_config_dir / "config.json",
    ])

    return paths


def load_config(config_path: Optional[Path] = None) -> Config:
    """
    설정 파일 로드

    우선순위:
    1. 환경변수 (가장 높음)
    2. 지정된 설정 파일
    3. 자동 탐색된 설정 파일
    4. 기본값

    Args:
        config_path: 설정 파일 경로 (선택)

    Returns:
        설정 객체
    """
    # 기본 설정
    config = Config()

    # 파일에서 로드
    if config_path:
        paths = [config_path]
    else:
        paths = get_config_paths()

    for path in paths:
        if path.exists():
            try:
                file_config = _load_config_file(path)
                config = config.merge(file_config)
                break
            except Exception as e:
                print(f"설정 파일 로드 오류 ({path}): {e}")

    # 환경변수 오버라이드 (가장 높은 우선순위)
    env_config = Config.from_env()
    config = config.merge(env_config)

    return config


def _load_config_file(path: Path) -> Config:
    """파일에서 설정 로드"""
    content = path.read_text(encoding="utf-8")

    if path.suffix in (".yaml", ".yml"):
        if not HAS_YAML:
            raise ImportError("PyYAML이 필요합니다: pip install pyyaml")
        data = yaml.safe_load(content)
    else:
        data = json.loads(content)

    return Config.from_dict(data or {})


def save_config(config: Config, config_path: Optional[Path] = None, format: str = "yaml"):
    """
    설정 파일 저장

    Args:
        config: 설정 객체
        config_path: 저장 경로 (선택)
        format: 저장 형식 ("yaml" 또는 "json")
    """
    if config_path is None:
        if format == "yaml":
            config_path = Path("./config.yaml")
        else:
            config_path = Path("./paper_writer.json")

    # 디렉토리 생성
    config_path.parent.mkdir(parents=True, exist_ok=True)

    data = config.to_dict()

    if format == "yaml" and HAS_YAML:
        content = yaml.dump(data, allow_unicode=True, default_flow_style=False, sort_keys=False)
    else:
        content = json.dumps(data, indent=2, ensure_ascii=False)

    config_path.write_text(content, encoding="utf-8")


def create_sample_config(output_path: Optional[Path] = None, format: str = "yaml") -> Path:
    """
    샘플 설정 파일 생성

    Args:
        output_path: 출력 경로 (선택)
        format: 파일 형식 ("yaml" 또는 "json")

    Returns:
        생성된 파일 경로
    """
    if output_path is None:
        output_path = Path(f"./config.example.{format}")

    sample_content = """# Paper Writer 설정 파일
# 이 파일을 config.yaml로 복사하여 사용하세요.
# 주의: config.yaml은 git에 포함되지 않습니다 (API 키 보호)

# Zotero 연동 설정
# API 키 발급: https://www.zotero.org/settings/keys
# Library ID 확인: Zotero 웹 라이브러리 URL에서 확인
#   - 개인 라이브러리: https://www.zotero.org/users/YOUR_ID/library
#   - 그룹 라이브러리: https://www.zotero.org/groups/YOUR_GROUP_ID/library
zotero:
  library_id: ""           # Zotero 라이브러리 ID (필수)
  library_type: "user"     # "user" (개인) 또는 "group" (그룹)
  api_key: ""              # Zotero API 키 (필수)

# 외부 API 설정
api:
  # Semantic Scholar API (선택)
  # 발급: https://www.semanticscholar.org/product/api
  # 미설정 시 rate limit 적용 (100 requests/5min)
  semantic_scholar_key: null

  # Scite.ai API (선택)
  # 발급: https://scite.ai/api
  scite_api_key: null

  # 이메일 (권장)
  # CrossRef/OpenAlex의 polite pool 사용을 위해 권장
  email: null

# 내보내기 설정
export:
  # 기본 인용 스타일
  # 옵션: apa7, apa6, mla9, chicago, ieee, harvard, vancouver, acs
  default_citation_style: "apa7"

  # 출력 디렉토리
  output_dir: "./output"

  # BibTeX 파일명
  bibtex_file: "references.bib"
"""

    output_path.write_text(sample_content, encoding="utf-8")
    return output_path
