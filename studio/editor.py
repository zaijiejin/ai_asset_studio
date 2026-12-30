"""Streamlit input controls. Keep a draft per module when switching views."""

from __future__ import annotations

from typing import Any

import streamlit as st
from PIL import Image

from .models import AssetRecord, ProviderCapabilities
from .prompts import (
    BACKGROUND_OPTIONS, CHARACTER_OPTIONS, COMMON_OPTIONS, FEATURE_COMPOSITION_OPTIONS,
    FEATURE_OPTIONS, FEATURE_VALUES, FEATURE_VIEW_OPTIONS, OUTFIT_OPTIONS, build_prompt,
)

KINDS = {
    "character": ("角色生成", "person"),
    "feature": ("外貌特征", "face_retouching_natural"),
    "outfit": ("穿搭素材", "checkroom"),
    "background": ("背景图片", "landscape"),
    "custom": ("自定义素材", "auto_awesome"),
}

SIZE_LABELS = {
    "2K": "2K · 自动比例",
    "1024x1024": "1:1　1024 × 1024",
    "1024x1536": "2:3　1024 × 1536",
    "1536x1024": "3:2　1536 × 1024",
}
SAMPLE = {
    "name": "林夏", "gender": "女性", "age": 24, "art_style": "半写实动漫",
    "hair_color": "棕色", "hairstyle": "卷发", "eye_color": "棕色",
    "face_shape": "鹅蛋脸", "body_type": "匀称", "outfit_style": "休闲",
    "personality": ["温柔", "自信"], "composition": "半身像",
    "background_type": "场景背景",
    "custom_description": "奶油白针织衫，橙色花朵耳环，窗边绿植与暖阳。",
}


def reset(kind: str, params: dict | None = None) -> None:
    # Deleting Python state alone leaves old values in the browser. Remount the
    # entire form when loading a recipe, including radio buttons and uploads.
    for key in list(st.session_state):
        if key.startswith(f"field_{kind}_"):
            del st.session_state[key]
    st.session_state[f"draft_{kind}"] = dict(params or {})
    st.session_state.pop(f"prompt_{kind}", None)
    st.session_state.pop(f"restore_{kind}", None)
    revision = f"revision_{kind}"
    st.session_state[revision] = st.session_state.get(revision, 0) + 1


def reuse(asset: AssetRecord) -> None:
    kind = asset.kind
    params = dict(asset.metadata.get("params", {}))
    if kind == "feature":
        params["selection"] = [params.get("feature_value", "")]
    reset(kind, params)
    st.session_state["page"] = kind
    st.session_state[f"restore_{kind}"] = asset.prompt
    st.session_state[f"active_{kind}"] = asset.id
    st.session_state["notice"] = (
        "已载入设置和 Prompt。原参考图未保存在素材库，请重新上传。"
        if asset.metadata.get("reference_used") else "已载入参数和 Prompt，可编辑后再生成。"
    )


def section(title: str) -> None:
    st.html(f'<div class="section-title">{title}</div>')


class Editor:
    def __init__(self, kind: str, caps: ProviderCapabilities):
        self.kind, self.caps = kind, caps
        initial = SAMPLE.copy() if kind == "character" else {}
        self.draft = st.session_state.setdefault(f"draft_{kind}", initial)
        self.params: dict[str, Any] = {}
        self.items: list[str] = []
        self.reference: bytes | None = None

    def key(self, field: str) -> str:
        revision = st.session_state.get(f"revision_{self.kind}", 0)
        suffix = f"_{revision}" if revision else ""
        return f"field_{self.kind}_{field}{suffix}"

    def select(self, field, label, choices, *, default=None, custom=False, fmt=str, variant=""):
        options = list(choices)
        value = self.draft.get(field, default)
        if custom and value and value not in options:
            options.insert(0, value)
        key = self.key(field + variant)
        if not custom and key in st.session_state and st.session_state[key] not in options:
            del st.session_state[key]
        index = options.index(value) if value in options else 0
        self.params[field] = st.selectbox(
            label, options, index=index, key=key, format_func=fmt, accept_new_options=custom,
        )
        return self.params[field]

    def text(self, field: str, label: str, hint: str):
        self.params[field] = st.text_input(
            label, value=self.draft.get(field, ""), placeholder=hint, key=self.key(field),
        )

    def character(self) -> None:
        section("基本信息")
        a, b, c = st.columns(3)
        with a:
            self.text("name", "角色姓名", "输入角色姓名")
        with b:
            genders = CHARACTER_OPTIONS["gender"]
            self.params["gender"] = st.radio(
                "性别", genders, index=genders.index(self.draft.get("gender", genders[0])),
                key=self.key("gender"), horizontal=True,
            )
        with c:
            self.params["age"] = st.number_input(
                "年龄", 18, 80, self.draft.get("age", 24), key=self.key("age"),
            )
        section("外貌与风格")
        for row in (
            (("art_style", "艺术风格"), ("hairstyle", "发型"), ("hair_color", "发色")),
            (("eye_color", "瞳色"), ("face_shape", "脸型"), ("body_type", "体型")),
        ):
            for col, (field, label) in zip(st.columns(3), row):
                with col:
                    self.select(field, label, CHARACTER_OPTIONS[field])
        left, right = st.columns([1, 2.1])
        with left:
            self.select("outfit_style", "穿搭风格", CHARACTER_OPTIONS["outfit_style"])
        with right:
            self.params["personality"] = st.multiselect(
                "性格特征", CHARACTER_OPTIONS["personality"],
                default=self.draft.get("personality", []), placeholder="可选择多项",
                key=self.key("personality"),
            )

    def feature(self) -> None:
        section("选项卡片")
        feature = self.select("feature_type", "特征类型", FEATURE_OPTIONS["feature_type"])
        values = FEATURE_VALUES[feature]
        same = self.draft.get("feature_type") == feature
        if not same:
            self.draft.pop("composition", None)
            self.draft.pop("view", None)
        selection = self.draft.get("selection", values[:1]) if same else values[:1]
        self.items = st.multiselect(
            "生成选项 · 每项一张", values, default=[v for v in selection if v in values],
            key=self.key(f"selection_{feature}"), placeholder="选择一个或多个选项",
        )
        self.params["feature_value"] = self.items[0] if len(self.items) == 1 else "{feature_value}"
        section("统一画面")
        a, b = st.columns(2)
        with a:
            self.select("art_style", "艺术风格", FEATURE_OPTIONS["art_style"])
        with b:
            self.select("lighting", "光影", FEATURE_OPTIONS["lighting"])
        a, b, c = st.columns(3)
        with a:
            self.select("view", "人物视角", FEATURE_VIEW_OPTIONS[feature], variant=f"_{feature}")
        with b:
            self.select("composition", "构图", FEATURE_COMPOSITION_OPTIONS[feature], variant=f"_{feature}")
        with c:
            self.params["background_color"] = st.color_picker(
                "背景颜色", self.draft.get("background_color", "#F8EFE8"),
                key=self.key("background_color"),
            )

    def outfit(self) -> None:
        section("服装设定")
        for col, (field, label) in zip(st.columns(3), [
            ("outfit_style", "穿搭风格"), ("gender", "服饰类型"), ("art_style", "艺术风格"),
        ]):
            with col:
                self.select(field, label, OUTFIT_OPTIONS[field])
        self.text("outfit_description", "单品与搭配", "例如，米色针织衫、阔腿牛仔裤和帆布鞋")

    def background(self) -> None:
        section("场景与色彩")
        for row in ((("scene", "场景"), ("mood", "氛围")), (("palette", "配色"), ("lighting", "光影"))):
            for col, (field, label) in zip(st.columns(2), row):
                with col:
                    self.select(field, label, BACKGROUND_OPTIONS[field], custom=True)
        st.caption("场景、氛围、配色和光影都可直接输入自定义内容。")

    def custom(self) -> None:
        section("素材设定")
        self.text("subject", "素材主题", "例如，一只趴在月亮上的小狐狸")
        self.select("art_style", "艺术风格", COMMON_OPTIONS["art_style"], custom=True)

    def output(self) -> None:
        kind = self.kind
        if kind in ("character", "outfit", "custom"):
            section("构图与输出")
            opts = {"character": CHARACTER_OPTIONS, "outfit": OUTFIT_OPTIONS, "custom": COMMON_OPTIONS}[kind]
            a, b, c = st.columns([1, 1, 1.4])
            with a:
                self.select("composition", "构图方式", opts["composition"])
            with b:
                backgrounds = [v for v in opts["background_type"] if self.caps.supports_transparency or v != "透明背景"]
                self.select("background_type", "背景类型", backgrounds)
        elif kind == "background":
            a, c = st.columns(2)
            with a:
                self.select("art_style", "艺术风格", BACKGROUND_OPTIONS["art_style"], custom=True)
        else:
            c = st.container()
        with c:
            default = {"character": "1024x1536", "outfit": "1024x1536", "background": "1536x1024"}
            size = self.select("image_size", "图片尺寸", self.caps.sizes,
                               default=default.get(kind), fmt=lambda s: SIZE_LABELS.get(s, s))
            if kind == "background":
                w, h = map(int, size.split("x")) if "x" in size else (0, 0)
                self.params["composition"] = "横向场景" if w > h else "纵向场景" if w < h else "方形场景"
                if not w:
                    self.params["composition"] = "automatic framing"

        self.text("custom_description", "补充描述", "可选，补充细节或需要避开的元素")
        if self.caps.supports_seed or self.caps.supports_reference:
            with st.sidebar.expander("高级设置", icon=":material/tune:"):
                if self.caps.supports_seed:
                    use = st.toggle("固定 Seed", value=self.draft.get("seed") is not None, key=self.key("fixed"))
                    if use:
                        self.params["seed"] = st.number_input(
                            "Seed", 0, 2147483647, self.draft.get("seed", 42), step=1, key=self.key("seed"),
                        )
                if self.caps.supports_reference:
                    upload = st.file_uploader(
                        "固定参考图", type=["png", "jpg", "jpeg", "webp"],
                        key=self.key("reference"), max_upload_size=12,
                        help="本组图片共用同一张参考图。原图不会写入素材库。",
                    )
                    if upload is not None:
                        try:
                            upload.seek(0)
                            with Image.open(upload) as im:
                                if im.width * im.height > 20_000_000:
                                    raise ValueError("参考图像素过大")
                                im.thumbnail((144, 144))
                                st.image(im, width=114)
                            self.reference = upload.getvalue()
                            self.params["reference_image"] = True
                        except (OSError, ValueError, Image.DecompressionBombError):
                            st.error("请更换为有效的图片，最多 2000 万像素。")
                            st.stop()

    def render(self) -> str:
        getattr(self, self.kind)()
        self.output()
        self.draft.clear()
        self.draft.update(self.params)
        if self.kind == "feature":
            self.draft["selection"] = self.items
        return self.prompt_editor()

    def prompt_editor(self) -> str:
        auto = build_prompt(self.kind, self.params)
        key = self.key("prompt")
        cache = f"prompt_{self.kind}"
        previous, manual = st.session_state.get(cache, (auto, auto))
        restored = st.session_state.pop(f"restore_{self.kind}", None)
        if restored is not None:
            st.session_state[key] = restored
        elif previous != auto:
            st.session_state[key] = auto
            if previous != manual:
                st.session_state[self.key("undo")] = manual
        elif key not in st.session_state:
            st.session_state[key] = manual

        def set_prompt(text: str) -> None:
            st.session_state[key] = text
            st.session_state.pop(self.key("undo"), None)

        with st.container(horizontal=True, vertical_alignment="center"):
            section("Prompt 编辑")
            if self.key("undo") in st.session_state:
                st.button("找回上次编辑", type="tertiary", key=self.key("recover"),
                          on_click=set_prompt, args=(st.session_state[self.key("undo")],))
            st.button("恢复自动", type="tertiary", icon=":material/refresh:", key=self.key("restore"),
                      on_click=set_prompt, args=(auto,))
        if len(self.items) > 1:
            st.caption("批量生成时，{feature_value} 会依次替换为每个选项。")
        prompt = st.text_area("生图 Prompt", key=key, height=94, label_visibility="collapsed")
        st.session_state[cache] = (auto, prompt)
        return prompt.strip()
