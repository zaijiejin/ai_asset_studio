"""Offline tests for providers, persistence, and service validation."""

from __future__ import annotations

import base64
import io
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
from PIL import Image

from studio import config
from studio.config import Settings
from studio.models import GeneratedImage, GenerationRequest, ProviderCapabilities, ProviderError
from studio.providers import DemoProvider, ImageProvider, OpenAIImageProvider
from studio.service import StudioService


def png_bytes(size=(24, 18), mode="RGB") -> bytes:
    color = (255, 150, 120, 255) if mode == "RGBA" else (255, 150, 120)
    image = Image.new(mode, size, color)
    output = io.BytesIO()
    image.save(output, format="PNG")
    return output.getvalue()


def test_settings(data_dir: Path, model="gpt-image-2.6-flare", key="") -> Settings:
    return Settings(
        data_dir=data_dir,
        openai_api_key=key,
        openai_image_model=model,
        openai_base_url="https://api.openai.com/v1",
        openai_timeout_seconds=5,
    )


class TinyProvider(ImageProvider):
    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="tiny",
            label="Tiny test provider",
            configured=True,
            supports_transparency=False,
            supports_seed=False,
            supports_reference=False,
            sizes=("24x18",),
        )

    def generate(self, request: GenerationRequest) -> GeneratedImage:
        return GeneratedImage(png_bytes(), "test-model")


class ServiceTests(unittest.TestCase):
    def test_save_reopen_filter_and_paginate(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = StudioService(test_settings(Path(directory)))
            service.register_provider(TinyProvider())
            first = service.generate("tiny", "first", "character", size="24x18")
            second = service.generate("tiny", "second", "outfit", size="24x18")
            third = service.generate("tiny", "third", "character", size="24x18")
            self.assertTrue(Path(first.file_path).is_file())
            with Image.open(third.file_path) as image:
                self.assertEqual(image.size, (24, 18))
            reopened = StudioService(test_settings(Path(directory)))
            self.assertEqual(reopened.count_assets(), 3)
            self.assertEqual(reopened.count_assets("character"), 2)
            self.assertEqual(reopened.get_asset(second.id).prompt, "second")
            self.assertEqual(
                [asset.id for asset in reopened.list_assets(limit=2, offset=0)],
                [third.id, second.id],
            )
            self.assertEqual(
                [asset.id for asset in reopened.list_assets(limit=2, offset=2)], [first.id]
            )
            self.assertEqual(
                [asset.id for asset in reopened.list_assets(kind="character")],
                [third.id, first.id],
            )
            self.assertEqual(reopened.list_assets(kind="character' OR 1=1 --"), [])
            with self.assertRaises(ValueError):
                reopened.list_assets(offset=-1)

    def test_seed_and_transparency_capabilities(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            service = StudioService(test_settings(Path(directory), key="sk-test"))
            with self.assertRaisesRegex(ValueError, "Seed"):
                service.generate("openai", "portrait", "character", seed=7)
            with self.assertRaisesRegex(ValueError, "参考图"):
                service.generate("demo", "portrait", "character", reference_bytes=png_bytes())
            demo = DemoProvider()
            request = GenerationRequest("portrait", "1024x1024", transparent=True, seed=7)
            first = demo.generate(request)
            second = demo.generate(request)
            self.assertEqual(first.image_bytes, second.image_bytes)
            with Image.open(io.BytesIO(first.image_bytes)) as image:
                self.assertEqual(image.getpixel((0, 0))[3], 0)

    def test_model_capabilities_and_retirement(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            for model in ("gpt-image-1", "gpt-image-1.5", "gpt-image-1-mini"):
                with self.subTest(model=model):
                    service = StudioService(test_settings(Path(directory), model, "sk-test"))
                    capability = service.available_providers()["openai"]
                    self.assertFalse(capability.available)
                    self.assertFalse(service.is_provider_ready("openai"))
                    with self.assertRaisesRegex(ProviderError, "已下线"):
                        service.generate("openai", "portrait", "character")
            for model in ("gpt-image-2", "gpt-image-2.5-flare", "gpt-image-2.6-flare"):
                with self.subTest(model=model):
                    service = StudioService(test_settings(Path(directory), model, "sk-test"))
                    capability = service.available_providers()["openai"]
                    self.assertTrue(capability.available)
                    self.assertTrue(capability.supports_transparency)
                    self.assertTrue(capability.supports_reference)
                    self.assertFalse(capability.supports_seed)
                    self.assertTrue(service.is_provider_ready("openai"))

    def test_dotenv_reloads_without_mutating_environment(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            project = Path(directory)
            env_path = project / ".env"
            env_path.write_text("OPENAI_API_KEY=first\n", encoding="utf-8")
            with patch.object(config, "PROJECT_DIR", project):
                with patch.dict(os.environ, {}, clear=True):
                    first = StudioService().settings
                    env_path.write_text("OPENAI_API_KEY=second\n", encoding="utf-8")
                    second = StudioService().settings
                    self.assertNotIn("OPENAI_API_KEY", os.environ)
            self.assertEqual(first.openai_api_key, "first")
            self.assertEqual(second.openai_api_key, "second")
            self.assertNotIn("openai_api_key", repr(second))


class OpenAIProviderTests(unittest.TestCase):
    def provider_with_transport(self, handler) -> OpenAIImageProvider:
        transport = httpx.MockTransport(handler)
        return OpenAIImageProvider(
            "sk-secret-test",
            client_factory=lambda **kwargs: httpx.Client(transport=transport, **kwargs),
        )

    def test_generation_payload_and_base64_result(self) -> None:
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append((request.url.path, dict(request.headers), json.loads(request.content)))
            return httpx.Response(
                200,
                json={"data": [{"b64_json": base64.b64encode(png_bytes()).decode("ascii")}],
                      "model": "gpt-image-2.6-flare"},
            )

        provider = self.provider_with_transport(handler)
        result = provider.generate(GenerationRequest("original avatar", "1024x1024", transparent=True))
        self.assertEqual(result.image_bytes, png_bytes())
        path, headers, body = seen[0]
        self.assertEqual(path, "/v1/images/generations")
        self.assertEqual(headers["authorization"], "Bearer sk-secret-test")
        self.assertEqual(body["background"], "transparent")
        self.assertEqual(body["output_format"], "png")
        self.assertNotIn("seed", body)
        self.assertNotIn("images", body)

    def test_reference_image_uses_edit_endpoint(self) -> None:
        seen = []

        def handler(request: httpx.Request) -> httpx.Response:
            seen.append((request.url.path, json.loads(request.content)))
            return httpx.Response(
                200,
                json={"data": [{"b64_json": base64.b64encode(png_bytes()).decode("ascii")}]},
            )

        provider = self.provider_with_transport(handler)
        provider.generate(
            GenerationRequest("match this style", "1024x1536", reference_bytes=png_bytes())
        )
        path, body = seen[0]
        self.assertEqual(path, "/v1/images/edits")
        self.assertEqual(body["size"], "1024x1536")
        self.assertTrue(body["images"][0]["image_url"].startswith("data:image/png;base64,"))

    def test_http_error_redacts_key_and_timeout_is_friendly(self) -> None:
        def rejected(request: httpx.Request) -> httpx.Response:
            return httpx.Response(401, json={"error": {"message": "bad sk-secret-test"}})

        provider = self.provider_with_transport(rejected)
        with self.assertRaises(ProviderError) as caught:
            provider.generate(GenerationRequest("portrait", "1024x1024"))
        self.assertIn("[redacted]", str(caught.exception))
        self.assertNotIn("sk-secret-test", str(caught.exception))

        def timeout(request: httpx.Request) -> httpx.Response:
            raise httpx.ReadTimeout("timed out", request=request)

        provider = self.provider_with_transport(timeout)
        with self.assertRaisesRegex(ProviderError, "超时"):
            provider.generate(GenerationRequest("portrait", "1024x1024"))

    def test_invalid_result_and_reference(self) -> None:
        provider = self.provider_with_transport(
            lambda request: httpx.Response(200, json={"data": [{"b64_json": "invalid!"}]})
        )
        with self.assertRaisesRegex(ProviderError, "无法解析"):
            provider.generate(GenerationRequest("portrait", "1024x1024"))
        with self.assertRaisesRegex(ProviderError, "参考图不是有效"):
            provider.generate(
                GenerationRequest("portrait", "1024x1024", reference_bytes=b"not an image")
            )


if __name__ == "__main__":
    unittest.main()
