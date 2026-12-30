"""Application-facing generation and asset history interface."""

from __future__ import annotations

from typing import Any, Dict, List, Optional

from .config import Settings, load_settings
from .models import AssetRecord, GenerationRequest, ProviderCapabilities, ProviderError
from .providers import DemoProvider, ImageProvider, OpenAIImageProvider, SeedreamProvider
from .repository import AssetRepository


class StudioService:
    def __init__(self, settings: Optional[Settings] = None) -> None:
        self.settings = settings or load_settings()
        self.repository = AssetRepository(self.settings.data_dir)
        self.providers: Dict[str, ImageProvider] = {}
        self.register_provider(DemoProvider())
        self.register_provider(SeedreamProvider(self.settings.ark_api_key))
        self.register_provider(
            OpenAIImageProvider(
                api_key=self.settings.openai_api_key,
                model=self.settings.openai_image_model,
                base_url=self.settings.openai_base_url,
                timeout_seconds=self.settings.openai_timeout_seconds,
            )
        )

    def register_provider(self, provider: ImageProvider) -> None:
        """Install an image provider adapter under its capability name."""
        self.providers[provider.capabilities.name] = provider

    def available_providers(self) -> Dict[str, ProviderCapabilities]:
        return {name: provider.capabilities for name, provider in self.providers.items()}

    def is_provider_ready(self, name: str) -> bool:
        provider = self.providers.get(name)
        return bool(
            provider and provider.capabilities.configured and provider.capabilities.available
        )

    def generate(
        self,
        provider_name: str,
        prompt: str,
        kind: str,
        *,
        size: str = "1024x1024",
        transparent: bool = False,
        seed: Optional[int] = None,
        reference_bytes: Optional[bytes] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AssetRecord:
        provider = self.providers.get(provider_name)
        if provider is None:
            raise ValueError("未知图片模型：{}".format(provider_name))
        capability = provider.capabilities
        if not capability.available:
            raise ProviderError(capability.unavailable_reason or "该模型目前不可用。")
        if not capability.configured:
            raise ProviderError("该图片模型尚未配置 API Key。")
        if not isinstance(prompt, str) or not prompt.strip():
            raise ValueError("Prompt 不能为空。")
        if len(prompt) > 32000:
            raise ValueError("Prompt 超过 32000 字符。")
        if not isinstance(kind, str) or not kind.strip():
            raise ValueError("素材类型不能为空。")
        if size not in capability.sizes:
            raise ValueError("该模型不支持图片尺寸：{}".format(size))
        if transparent and not capability.supports_transparency:
            raise ValueError("该模型不支持透明背景。")
        if seed is not None and not capability.supports_seed:
            raise ValueError("该模型不支持 Seed。")
        if reference_bytes is not None and not capability.supports_reference:
            raise ValueError("该模型不支持参考图。")
        if seed is not None and (type(seed) is not int or seed < 0):
            raise ValueError("Seed 必须是非负整数。")
        if reference_bytes is not None and not isinstance(reference_bytes, bytes):
            raise ValueError("参考图必须是图片字节。")

        request = GenerationRequest(
            prompt=prompt.strip(),
            size=size,
            transparent=transparent,
            seed=seed,
            reference_bytes=reference_bytes,
        )
        generated = provider.generate(request)
        saved_metadata = dict(metadata or {})
        saved_metadata.update(
            {
                "size_requested": size,
                "transparent_requested": transparent,
                "seed": seed,
                "reference_used": reference_bytes is not None,
                "model": generated.model,
                "is_demo": provider_name == "demo",
            }
        )
        return self.repository.save(
            kind=kind.strip(),
            provider=provider_name,
            prompt=request.prompt,
            image_bytes=generated.image_bytes,
            metadata=saved_metadata,
        )

    def list_assets(
        self, limit: int = 50, kind: Optional[str] = None, offset: int = 0
    ) -> List[AssetRecord]:
        return self.repository.list_assets(limit=limit, kind=kind, offset=offset)

    def get_asset(self, asset_id: str) -> Optional[AssetRecord]:
        return self.repository.get_asset(asset_id)

    def count_assets(self, kind: Optional[str] = None) -> int:
        return self.repository.count_assets(kind=kind)
