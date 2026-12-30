"""Shared data structures for provider adapters and saved assets."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, Optional, Tuple


class ProviderError(RuntimeError):
    """An image provider could not complete a request."""


@dataclass(frozen=True)
class ProviderCapabilities:
    name: str
    label: str
    configured: bool
    supports_transparency: bool
    supports_seed: bool
    supports_reference: bool
    sizes: Tuple[str, ...]
    model: str = ""
    available: bool = True
    unavailable_reason: str = ""


@dataclass(frozen=True)
class GenerationRequest:
    prompt: str
    size: str
    transparent: bool = False
    seed: Optional[int] = None
    reference_bytes: Optional[bytes] = None


@dataclass(frozen=True)
class GeneratedImage:
    image_bytes: bytes
    model: str


@dataclass(frozen=True)
class AssetRecord:
    id: str
    kind: str
    provider: str
    prompt: str
    file_path: str
    created_at: str
    width: int
    height: int
    metadata: Dict[str, Any] = field(default_factory=dict)

