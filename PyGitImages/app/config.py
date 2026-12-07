import re
from dataclasses import dataclass
from pathlib import Path

import yaml


@dataclass(frozen=True)
class ServerConfig:
    host: str
    port: int
    endpoint: str
    web_dir: Path
    secure_cookies: bool


@dataclass(frozen=True)
class SecurityConfig:
    access_token_sha256: str
    session_ttl_hours: int
    remember_ttl_days: int
    sessions_file: Path
    max_upload_mb: int
    auth_attempts_per_minute: int
    max_pending_jobs: int


@dataclass(frozen=True)
class GitHubConfig:
    token: str
    owner: str
    repo: str
    branch: str
    folder: str
    filename_mode: str

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


@dataclass(frozen=True)
class UiAsset:
    source: str    # url | file | none
    value: str


@dataclass(frozen=True)
class UiConfig:
    title: str
    icon: UiAsset
    favicon: UiAsset


class Config:
    """Загружает и валидирует YAML-конфиг один раз при старте."""

    FILENAME_MODES = ("original", "random")

    def __init__(self, server: ServerConfig, security: SecurityConfig,
                 github: GitHubConfig, ui: UiConfig):
        self.server = server
        self.security = security
        self.github = github
        self.ui = ui

    @classmethod
    def from_yaml(cls, path: str | Path) -> "Config":
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
        s, sec, gh = raw["server"], raw["security"], raw["github"]
        ui_raw = raw.get("ui") or {}

        def parse_asset(block, name: str) -> UiAsset:
            block = block or {}
            source = block.get("source", "none")
            if source not in ("url", "file", "none"):
                raise ValueError(f"ui.{name}.source должен быть url | file | none")
            value = str(block.get("value", ""))
            if source == "url" and not value.startswith(("https://", "http://")):
                raise ValueError(f"ui.{name}.value должен быть http(s)-ссылкой")
            return UiAsset(source=source, value=value)

        ui = UiConfig(
            title=str(ui_raw.get("title", "Image server")),
            icon=parse_asset(ui_raw.get("icon"), "icon"),
            favicon=parse_asset(ui_raw.get("favicon"), "favicon"),
        )

        endpoint = "/" + s.get("endpoint", "/").strip("/")
        endpoint = endpoint.rstrip("/") or "/"

        if not sec.get("access_token_sha256") or len(sec["access_token_sha256"]) != 64:
            raise ValueError("Укажите access_token_sha256 (python main.py --hash-token)")

        repo = gh.get("repo", "")
        if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
            raise ValueError("github.repo должен быть в формате 'владелец/репозиторий'")
        owner, repo_name = repo.split("/")

        token = gh.get("token", "")
        if not token or token.startswith("ВСТАВЬТЕ"):
            raise ValueError("Укажите github.token (GitHub PAT с правом Contents: write)")

        filename_mode = gh.get("filename_mode", "original")
        if filename_mode not in cls.FILENAME_MODES:
            raise ValueError(f"github.filename_mode должен быть одним из {cls.FILENAME_MODES}")

        folder = gh.get("folder", "").strip("/")
        if folder and not re.fullmatch(r"[A-Za-z0-9_./-]+", folder):
            raise ValueError("github.folder содержит недопустимые символы")
        if ".." in folder:
            raise ValueError("github.folder не должен содержать '..'")

        branch = gh.get("branch", "main")
        if not re.fullmatch(r"[A-Za-z0-9_./-]+", branch) or ".." in branch:
            raise ValueError("Некорректное имя ветки github.branch")

        return cls(
            server=ServerConfig(
                host=s.get("host", "127.0.0.1"),
                port=int(s.get("port", 8080)),
                endpoint=endpoint,
                web_dir=Path(s.get("web_dir", "./web")).resolve(),
                secure_cookies=bool(s.get("secure_cookies", False)),
            ),
            security=SecurityConfig(
                access_token_sha256=sec["access_token_sha256"].lower(),
                session_ttl_hours=int(sec.get("session_ttl_hours", 12)),
                remember_ttl_days=int(sec.get("remember_ttl_days", 30)),
                sessions_file=Path(sec.get("sessions_file", "./data/sessions.json")).resolve(),
                max_upload_mb=int(sec.get("max_upload_mb", 10)),
                auth_attempts_per_minute=int(sec.get("auth_attempts_per_minute", 5)),
                max_pending_jobs=int(sec.get("max_pending_jobs", 20)),
            ),
            github=GitHubConfig(
                token=token,
                owner=owner,
                repo=repo_name,
                branch=branch,
                folder=folder,
                filename_mode=filename_mode,
            ),
            ui=ui,
        )
