"""Interchangeable image providers.

New providers only need to expose ``capabilities`` and implement ``generate``.
"""

from __future__ import annotations

import base64
import binascii
import hashlib
import io
import random
import secrets
from abc import ABC, abstractmethod
from typing import Callable, Optional
from urllib.parse import urlsplit

import httpx
from PIL import Image, ImageDraw, ImageFont, ImageOps, UnidentifiedImageError

from .models import GeneratedImage, GenerationRequest, ProviderCapabilities, ProviderError


STANDARD_SIZES = ("1024x1024", "1024x1536", "1536x1024")
CURRENT_IMAGE_MODELS = frozenset(
    {
        "gpt-image-2",
        "gpt-image-2-2026-04-21",
        "gpt-image-2.5-flare",
        "gpt-image-2.5-flare-2026-09-08",
        "gpt-image-2.5-sunburst",
        "gpt-image-2.5-sunburst-2026-09-08",
        "gpt-image-2.6-flare",
        "gpt-image-2.6-sunburst",
    }
)
RETIRED_IMAGE_MODELS = frozenset(
    {
        "gpt-image-1",
        "gpt-image-1.5",
        "gpt-image-1.5-2025-12-16",
        "gpt-image-1-mini",
        "chatgpt-image-latest",
    }
)


class ImageProvider(ABC):
    @property
    @abstractmethod
    def capabilities(self) -> ProviderCapabilities:
        raise NotImplementedError

    @abstractmethod
    def generate(self, request: GenerationRequest) -> GeneratedImage:
        raise NotImplementedError


def _font(size: int) -> ImageFont.ImageFont:
    for name in (
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ):
        try:
            return ImageFont.truetype(name, size=size)
        except OSError:
            continue
    return ImageFont.load_default()


class DemoProvider(ImageProvider):
    """An offline placeholder for checking the workflow, not AI generation."""

    @property
    def capabilities(self) -> ProviderCapabilities:
        return ProviderCapabilities(
            name="demo",
            label="演示占位图（无需 API Key）",
            configured=True,
            supports_transparency=True,
            supports_seed=True,
            supports_reference=False,
            sizes=STANDARD_SIZES,
            model="local-placeholder",
        )

    def generate(self, request: GenerationRequest) -> GeneratedImage:
        width, height = (int(part) for part in request.size.split("x"))
        nonce = request.seed if request.seed is not None else secrets.randbits(32)
        digest = hashlib.sha256(request.prompt.encode("utf-8")).digest()
        rng = random.Random(nonce ^ int.from_bytes(digest[:8], "big"))

        background = (255, 248, 244, 0) if request.transparent else (255, 248, 244, 255)
        image = Image.new("RGBA" if request.transparent else "RGB", (width, height), background)
        draw = ImageDraw.Draw(image, "RGBA")
        margin = int(min(width, height) * 0.08)
        panel = (margin, margin, width - margin, height - margin)
        draw.rounded_rectangle(panel, radius=48, fill=(255, 150, 120, 215))

        colors = [(255, 202, 159, 180), (254, 219, 198, 200), (216, 115, 91, 130)]
        for color in colors:
            radius = rng.randint(int(width * 0.13), int(width * 0.31))
            x = rng.randint(margin, width - margin)
            y = rng.randint(margin, height - margin)
            draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)

        heading = "DEMO PREVIEW"
        subheading = "PLACEHOLDER - NOT AI GENERATED"
        heading_font = _font(max(26, int(width * 0.052)))
        subheading_font = _font(max(15, int(width * 0.025)))
        text_x = margin + int(width * 0.06)
        text_y = height - margin - int(height * 0.18)
        draw.text((text_x, text_y), heading, font=heading_font, fill=(75, 48, 46, 255))
        draw.text(
            (text_x, text_y + int(width * 0.073)),
            subheading,
            font=subheading_font,
            fill=(75, 48, 46, 255),
        )
        output = io.BytesIO()
        image.save(output, format="PNG")
        return GeneratedImage(image_bytes=output.getvalue(), model="local-placeholder")


class SeedreamProvider(ImageProvider):
    model = "doubao-seedream-5-5-261028"
    endpoint = "https://ark.cn-beijing.volces.com/api/v3/images/generations"

    def __init__(self, key: str):
        self.key = key

    @property
    def capabilities(self):
        return ProviderCapabilities(
            name="ark", label="豆包 Seedream 5.5", configured=bool(self.key),
            supports_transparency=True, supports_seed=False, supports_reference=True,
            sizes=(*STANDARD_SIZES, "2048x2048", "1664x2496", "2496x1664", "2K"),
            model=self.model,
        )

    def generate(self, request: GenerationRequest) -> GeneratedImage:
        if not self.key:
            raise ProviderError("请配置火山方舟 API Key。")
        payload = {
            "model": self.model, "prompt": request.prompt, "size": request.size,
            "response_format": "b64_json", "output_format": "png",
            "background": "transparent" if request.transparent else "opaque",
            "stream": False, "watermark": True,
        }
        if request.reference_bytes is not None:
            payload["image"] = _reference_data_url(request.reference_bytes)
        try:
            with httpx.Client(timeout=180) as client:
                response = client.post(self.endpoint, json=payload,
                                       headers={"Authorization": "Bearer " + self.key})
                response.raise_for_status()
            item = response.json()["data"][0]
            if item.get("error"):
                raise ProviderError("火山方舟未生成图片，请检查提示词和模型权限。")
            data = base64.b64decode(item["b64_json"], validate=True)
            return GeneratedImage(data, self.model)
        except httpx.HTTPStatusError as exc:
            msg = _error_message(exc.response, self.key)
            raise ProviderError(f"火山方舟 HTTP {exc.response.status_code}：{msg}") from exc
        except httpx.RequestError as exc:
            raise ProviderError("火山方舟连接失败，请检查网络或代理设置。") from exc
        except (TypeError, ValueError, KeyError, IndexError, AttributeError) as exc:
            raise ProviderError("火山方舟没有返回有效的 PNG 图片数据。") from exc


class OpenAIImageProvider(ImageProvider):
    """OpenAI Images API adapter using a GPT Image model."""

    def __init__(
        self,
        api_key: str,
        model: str = "gpt-image-2.6-flare",
        base_url: str = "https://api.openai.com/v1",
        timeout_seconds: float = 180,
        client_factory: Optional[Callable[..., httpx.Client]] = None,
    ) -> None:
        parsed = urlsplit(base_url)
        if parsed.scheme != "https" and not (
            parsed.scheme == "http" and parsed.hostname in {"localhost", "127.0.0.1", "::1"}
        ):
            raise ValueError("OPENAI_BASE_URL 必须使用 HTTPS；本机测试可使用 HTTP。")
        if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("OPENAI_BASE_URL 格式无效。")
        self.api_key = api_key
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.client_factory = client_factory or httpx.Client

    @property
    def capabilities(self) -> ProviderCapabilities:
        # Current Image API models support edits and transparent PNG. GPT Image 2
        # transparency is in preview; retired 1/1.5 models are shown as unavailable.
        available = self.model in CURRENT_IMAGE_MODELS
        retired = self.model in RETIRED_IMAGE_MODELS
        reason = ""
        if retired:
            reason = "所选 OpenAI 图片模型已下线，请在 .env 中改用 gpt-image-2.6-flare。"
        elif not available:
            reason = "所选 OPENAI_IMAGE_MODEL 不是本工具已验证的 Image API 模型。"
        return ProviderCapabilities(
            name="openai",
            label="OpenAI · " + self.model,
            configured=bool(self.api_key),
            supports_transparency=available,
            supports_seed=False,
            supports_reference=available,
            sizes=STANDARD_SIZES,
            model=self.model,
            available=available,
            unavailable_reason=reason,
        )

    def generate(self, request: GenerationRequest) -> GeneratedImage:
        capability = self.capabilities
        if not capability.available:
            raise ProviderError(capability.unavailable_reason)
        if not self.api_key:
            raise ProviderError("请先在 .env 中配置 OPENAI_API_KEY。")
        if request.size not in capability.sizes:
            raise ProviderError("该模型不支持所选图片尺寸。")
        if request.seed is not None:
            raise ProviderError("OpenAI 图片接口当前不支持 Seed。")
        if request.transparent and not capability.supports_transparency:
            raise ProviderError("该模型不支持透明背景。")
        if request.reference_bytes is not None and not capability.supports_reference:
            raise ProviderError("该模型不支持参考图。")

        payload = {
            "model": self.model,
            "prompt": request.prompt,
            "size": request.size,
            "n": 1,
            "output_format": "png",
        }
        endpoint = "/images/generations"
        if request.transparent:
            payload["background"] = "transparent"
        if request.reference_bytes is not None:
            endpoint = "/images/edits"
            payload["images"] = [{"image_url": _reference_data_url(request.reference_bytes)}]

        try:
            with self.client_factory(timeout=self.timeout_seconds) as client:
                response = client.post(
                    self.base_url + endpoint,
                    headers={"Authorization": "Bearer " + self.api_key},
                    json=payload,
                )
                response.raise_for_status()
        except httpx.TimeoutException as exc:
            raise ProviderError("生图请求超时，请稍后重试或增大 OPENAI_TIMEOUT_SECONDS。") from exc
        except httpx.HTTPStatusError as exc:
            message = _error_message(exc.response, self.api_key)
            raise ProviderError("OpenAI 生图失败（HTTP {}）：{}".format(exc.response.status_code, message)) from exc
        except httpx.RequestError as exc:
            raise ProviderError("无法连接 OpenAI 图片接口，请检查网络和接口地址。") from exc

        try:
            if len(response.content) > 70_000_000:
                raise ValueError("response too large")
            result = response.json()
            image_b64 = result["data"][0]["b64_json"]
            image_bytes = base64.b64decode(image_b64, validate=True)
            if not image_bytes:
                raise ValueError("empty image")
        except (ValueError, KeyError, IndexError, TypeError, binascii.Error) as exc:
            raise ProviderError("OpenAI 返回了无法解析的图片结果。") from exc
        return GeneratedImage(image_bytes=image_bytes, model=result.get("model") or self.model)


def _reference_data_url(raw_bytes: bytes) -> str:
    if len(raw_bytes) > 12_000_000:
        raise ProviderError("参考图超过 12 MB，请上传较小的图片。")
    try:
        with Image.open(io.BytesIO(raw_bytes)) as source:
            if source.width * source.height > 20_000_000:
                raise ProviderError("参考图像素过大，请先缩小图片。")
            source.load()
            image = ImageOps.exif_transpose(source)
            has_alpha = "A" in image.getbands() or "transparency" in image.info
            image = image.convert("RGBA" if has_alpha else "RGB")
            output = io.BytesIO()
            image.save(output, format="PNG", optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError) as exc:
        raise ProviderError("参考图不是有效的图片文件。") from exc
    encoded = base64.b64encode(output.getvalue()).decode("ascii")
    data_url = "data:image/png;base64," + encoded
    if len(data_url) > 20_971_520:
        raise ProviderError("参考图编码后过大，请先缩小图片。")
    return data_url


def _error_message(response: httpx.Response, secret: str) -> str:
    try:
        data = response.json()
        message = data.get("error", {}).get("message", "")
        if isinstance(message, str) and message.strip():
            safe = message.replace(secret, "[redacted]") if secret else message
            return safe[:500]
    except (ValueError, TypeError, AttributeError):
        pass
    return response.reason_phrase or "未知错误"
