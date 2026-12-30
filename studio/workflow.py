"""Expand the edited template before making any model requests."""

from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256

from .models import AssetRecord
from .prompts import translate_feature_value
from .service import StudioService


def describe(kind, params):
    if kind == "character":
        return f"{params['name'].strip() or '未命名角色'} · {params['composition']}"
    if kind == "feature":
        return f"{params['feature_type'].removesuffix('素材')} · {params['feature_value']}"
    if kind == "outfit":
        return f"{params['outfit_style']} · {params['composition']}"
    if kind == "background":
        return f"{params['scene']} · {params['mood']}"
    return params["subject"].strip() or "自定义素材"


@dataclass(frozen=True)
class Job:
    kind: str
    params: dict
    prompt: str
    reference: bytes | None = None

    def run(self, service: StudioService, provider: str) -> AssetRecord:
        return service.generate(
            provider, self.prompt, self.kind,
            size=self.params["image_size"],
            transparent=self.params.get("background_type") == "透明背景",
            seed=self.params.get("seed"),
            reference_bytes=self.reference,
            metadata={
                "params": self.params,
                "label": describe(self.kind, self.params)[:70],
                "reference_digest": sha256(self.reference).hexdigest() if self.reference else None,
            },
        )

    @classmethod
    def repeat(cls, record: AssetRecord, reference: bytes | None):
        if record.metadata.get("reference_used"):
            if not reference or record.metadata.get("reference_digest") != sha256(reference).hexdigest():
                raise ValueError("请在高级设置中重新上传原参考图，或载入参数后使用新参考图。")
        else:
            reference = None
        return cls(record.kind, record.metadata["params"], record.prompt, reference)


def plan(kind, params, items, prompt, reference=None) -> list[Job]:
    if not prompt.strip():
        raise ValueError("请填写生图 Prompt。")
    if kind != "feature":
        jobs = [Job(kind, params, prompt, reference)]
    else:
        if not items:
            raise ValueError("请至少选择一项外貌特征。")
        if len(items) > 1 and "{feature_value}" not in prompt:
            raise ValueError("请在批量 Prompt 中保留 {feature_value}，或点击「恢复自动」。")
        jobs = []
        for item in items:
            value = translate_feature_value(params["feature_type"], item)
            text = prompt.replace("{feature_value}", value)
            jobs.append(Job(kind, {**params, "feature_value": item}, text, reference))
    if any(len(job.prompt) > 32000 for job in jobs):
        raise ValueError("请将每张图的 Prompt 缩短到 32000 个字符以内。")
    return jobs
