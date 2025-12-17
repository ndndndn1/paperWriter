"""설정 관리 모듈"""

import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional


@dataclass
class ZoteroConfig:
    """Zotero 설정"""
    library_id: str = ""
    library_type: str = "user"
    api_key: str = ""


@dataclass
class APIConfig:
    """API 설정"""
    semantic_scholar_key: Optional[str] = None
    scite_api_key: Optional[str] = None
    email: Optional[str] = None  # CrossRef/OpenAlex polite pool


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
            }
        }


def get_config_path() -> Path:
    """설정 파일 경로 반환"""
    # 우선순위: 환경변수 > 현재 디렉토리 > 홈 디렉토리
    if env_path := os.environ.get("PAPER_WRITER_CONFIG"):
        return Path(env_path)

    local_config = Path("./paper_writer.json")
    if local_config.exists():
        return local_config

    home_config = Path.home() / ".config" / "paper_writer" / "config.json"
    return home_config


def load_config(config_path: Optional[Path] = None) -> Config:
    """
    설정 파일 로드

    Args:
        config_path: 설정 파일 경로 (선택)

    Returns:
        설정 객체
    """
    path = config_path or get_config_path()

    if path.exists():
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
            return Config.from_dict(data)
        except (json.JSONDecodeError, KeyError) as e:
            print(f"설정 파일 로드 오류: {e}")

    return Config()


def save_config(config: Config, config_path: Optional[Path] = None):
    """
    설정 파일 저장

    Args:
        config: 설정 객체
        config_path: 저장 경로 (선택)
    """
    path = config_path or get_config_path()

    # 디렉토리 생성
    path.parent.mkdir(parents=True, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(config.to_dict(), f, indent=2, ensure_ascii=False)


def create_sample_config(output_path: Optional[Path] = None) -> Path:
    """
    샘플 설정 파일 생성

    Args:
        output_path: 출력 경로 (선택)

    Returns:
        생성된 파일 경로
    """
    path = output_path or Path("./paper_writer.json")

    sample = Config(
        zotero=ZoteroConfig(
            library_id="YOUR_LIBRARY_ID",
            library_type="user",
            api_key="YOUR_ZOTERO_API_KEY"
        ),
        api=APIConfig(
            semantic_scholar_key="YOUR_S2_API_KEY",
            scite_api_key="YOUR_SCITE_API_KEY",
            email="your.email@example.com"
        ),
        export=ExportConfig(
            default_citation_style="apa7",
            output_dir="./output",
            bibtex_file="references.bib"
        )
    )

    save_config(sample, path)
    return path
