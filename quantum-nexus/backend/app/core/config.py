"""Configuration centralisée (variables d'environnement, jamais de secret en dur)."""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str | None = None) -> str | None:
    v = os.environ.get(name)
    return v if v not in (None, "") else default


_ROOT = Path(__file__).resolve().parents[3]


@dataclass
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("QN_DATA_DIR", str(Path.home() / ".quantum-nexus"))))
    host: str = field(default_factory=lambda: _env("QN_HOST", "127.0.0.1"))
    port: int = field(default_factory=lambda: int(_env("QN_PORT", "8000")))
    database_url: str | None = field(default_factory=lambda: _env("QN_DATABASE_URL"))
    # Sandbox
    sandbox_timeout_s: float = field(default_factory=lambda: float(_env("QN_SANDBOX_TIMEOUT", "20")))
    sandbox_memory_mb: int = field(default_factory=lambda: int(_env("QN_SANDBOX_MEMORY_MB", "1024")))
    sandbox_max_output: int = field(default_factory=lambda: int(_env("QN_SANDBOX_MAX_OUTPUT", "200000")))
    # Assistant (optionnel)
    llm_provider: str = field(default_factory=lambda: _env("QN_LLM_PROVIDER", "none"))  # none|ollama|openai|anthropic
    llm_model: str | None = field(default_factory=lambda: _env("QN_LLM_MODEL"))
    ollama_url: str = field(default_factory=lambda: _env("QN_OLLAMA_URL", "http://127.0.0.1:11434"))
    openai_base_url: str = field(default_factory=lambda: _env("QN_OPENAI_BASE_URL", "https://api.openai.com/v1"))
    # Recherche académique (API publiques)
    research_offline: bool = field(default_factory=lambda: _env("QN_RESEARCH_OFFLINE", "0") == "1")
    contact_mailto: str | None = field(default_factory=lambda: _env("QN_CONTACT_MAILTO"))
    max_upload_mb: int = field(default_factory=lambda: int(_env("QN_MAX_UPLOAD_MB", "50")))
    frontend_dist: Path = field(default_factory=lambda: Path(_env("QN_FRONTEND_DIST", str(_ROOT / "frontend" / "dist"))))

    @property
    def db_url(self) -> str:
        return self.database_url or f"sqlite:///{self.data_dir / 'quantum_nexus.db'}"

    @property
    def files_dir(self) -> Path:
        return self.data_dir / "files"

    def ensure_dirs(self) -> None:
        for d in (self.data_dir, self.files_dir, self.files_dir / "papers",
                  self.files_dir / "figures", self.files_dir / "reports"):
            d.mkdir(parents=True, exist_ok=True)


settings = Settings()
