"""Core services for AI Asset Studio."""

from .models import AssetRecord, ProviderCapabilities, ProviderError

__all__ = ["AssetRecord", "ProviderCapabilities", "ProviderError", "StudioService"]


def __getattr__(name: str):
    if name == "StudioService":
        from .service import StudioService

        return StudioService
    raise AttributeError(name)
