"""Local configuration loaded from the project .env file."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import dotenv_values


PROJECT_DIR = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Settings:
    data_dir: Path
    openai_api_key: str = field(repr=False)
    openai_image_model: str
    openai_base_url: str
    openai_timeout_seconds: float
    ark_api_key: str = field(default="", repr=False)


def load_settings() -> Settings:
    # Read the file on each service creation without mutating os.environ. This lets
    # Streamlit pick up edits to .env on a later rerun.
    file_values = dotenv_values(PROJECT_DIR / ".env")

    def value(name: str, default: str = "") -> str:
        raw = os.environ.get(name)
        if raw is None:
            raw = file_values.get(name)
        return (default if raw is None else raw).strip()

    raw_dir = value("AI_ASSET_STUDIO_DATA_DIR")
    data_dir = Path(raw_dir).expanduser() if raw_dir else PROJECT_DIR / "data"
    if not data_dir.is_absolute():
        data_dir = PROJECT_DIR / data_dir
    timeout_text = value("OPENAI_TIMEOUT_SECONDS", "180")
    try:
        timeout = float(timeout_text)
    except ValueError as exc:
        raise ValueError("OPENAI_TIMEOUT_SECONDS must be a number") from exc
    if timeout <= 0:
        raise ValueError("OPENAI_TIMEOUT_SECONDS must be positive")
    return Settings(
        ark_api_key=value("ARK_API_KEY"),
        data_dir=data_dir,
        openai_api_key=value("OPENAI_API_KEY"),
        openai_image_model=value("OPENAI_IMAGE_MODEL", "gpt-image-2.6-flare"),
        openai_base_url=value("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        openai_timeout_seconds=timeout,
    )
