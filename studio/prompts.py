"""Prompt templates and UI options for AI Asset Studio.

The public ``build_prompt`` function accepts UI values in Chinese, keeps any
free-form description intact, and returns an editable English prompt.
Provider-specific controls such as seed and the reference image itself are
handled by the generation layer. If a reference is present, the prompt also
asks for visual consistency without embedding its file path or content.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any


ASSET_TYPES = (
    "角色生成",
    "外貌特征素材",
    "穿搭素材",
    "背景图片",
    "自定义素材",
)

COMMON_OPTIONS: dict[str, tuple[str, ...]] = {
    "art_style": ("半写实动漫", "二次元", "写实", "3D 卡通"),
    "background_type": ("纯色", "透明背景", "场景背景"),
    "composition": ("居中展示", "细节特写", "留白构图", "对称构图", "平铺展示", "自由构图"),
}

CHARACTER_OPTIONS: dict[str, tuple[str, ...]] = {
    "gender": ("女性", "男性"),
    "art_style": COMMON_OPTIONS["art_style"],
    "hairstyle": ("短发", "长发", "卷发", "直发", "马尾", "双马尾", "波波头", "寸头"),
    "hair_color": ("黑色", "棕色", "金色", "银色", "粉色", "红色", "蓝色"),
    "eye_color": ("黑色", "棕色", "蓝色", "绿色", "灰色", "紫色"),
    "face_shape": ("圆脸", "鹅蛋脸", "方脸", "心形脸", "长脸"),
    "body_type": ("纤细", "匀称", "健壮", "丰满"),
    "outfit_style": ("休闲", "运动", "商务", "校园", "街头", "复古", "正式", "奇幻"),
    "personality": ("温柔", "开朗", "成熟", "神秘", "自信", "幽默", "安静", "活泼"),
    "composition": ("头像", "半身像", "全身立绘"),
    "background_type": COMMON_OPTIONS["background_type"],
}

FEATURE_VALUES: dict[str, tuple[str, ...]] = {
    "发型素材": CHARACTER_OPTIONS["hairstyle"],
    "发色素材": CHARACTER_OPTIONS["hair_color"],
    "眼睛素材": CHARACTER_OPTIONS["eye_color"],
    "脸型素材": CHARACTER_OPTIONS["face_shape"],
    "体型素材": CHARACTER_OPTIONS["body_type"],
}

FEATURE_OPTIONS: dict[str, tuple[str, ...]] = {
    "feature_type": tuple(FEATURE_VALUES),
    "art_style": COMMON_OPTIONS["art_style"],
    "background_color": ("暖白", "米色", "浅灰", "浅粉", "浅蓝", "自定义"),
    "view": ("正面", "三分之二侧面", "侧面", "背面"),
    "composition": ("特写", "头像", "半身像", "全身立绘"),
    "lighting": ("柔和影棚光", "自然日光", "均匀漫射光", "电影感光影"),
    "image_size": ("1024x1024", "1024x1536", "1536x1024"),
}

FEATURE_COMPOSITION_OPTIONS: dict[str, tuple[str, ...]] = {
    "发型素材": ("头像", "半身像", "特写"),
    "发色素材": ("头像", "半身像", "特写"),
    "眼睛素材": ("特写", "头像"),
    "脸型素材": ("头像", "特写"),
    "体型素材": ("全身立绘",),
}

FEATURE_DEFAULT_COMPOSITION = {
    feature_type: options[0]
    for feature_type, options in FEATURE_COMPOSITION_OPTIONS.items()
}

FEATURE_VIEW_OPTIONS: dict[str, tuple[str, ...]] = {
    "发型素材": FEATURE_OPTIONS["view"],
    "发色素材": FEATURE_OPTIONS["view"],
    "眼睛素材": FEATURE_OPTIONS["view"][:3],
    "脸型素材": FEATURE_OPTIONS["view"][:3],
    "体型素材": FEATURE_OPTIONS["view"],
}

OUTFIT_OPTIONS: dict[str, tuple[str, ...]] = {
    "outfit_style": CHARACTER_OPTIONS["outfit_style"],
    "gender": (*CHARACTER_OPTIONS["gender"], "中性"),
    "art_style": COMMON_OPTIONS["art_style"],
    "composition": ("全身立绘", "半身像", "服装平铺", "人台展示"),
    "background_type": COMMON_OPTIONS["background_type"],
}

BACKGROUND_OPTIONS: dict[str, tuple[str, ...]] = {
    "scene": ("咖啡馆", "卧室", "城市街道", "公园", "海边", "校园", "幻想空间"),
    "mood": ("温暖", "浪漫", "宁静", "活泼", "神秘", "梦幻"),
    "palette": ("暖橙", "奶油色", "粉紫", "清新绿", "冷蓝", "中性色"),
    "art_style": COMMON_OPTIONS["art_style"],
    "lighting": FEATURE_OPTIONS["lighting"],
    "composition": ("横向场景", "纵向场景", "方形场景"),
}

_TERMS = {
    "女性": "woman", "男性": "man", "中性": "gender-neutral",
    "半写实动漫": "semi-realistic anime illustration", "二次元": "anime illustration",
    "写实": "photorealistic image", "3D 卡通": "stylized 3D cartoon render",
    "短发": "short hair", "长发": "long hair", "卷发": "curly hair",
    "直发": "straight hair", "马尾": "ponytail", "双马尾": "twin tails",
    "波波头": "bob haircut", "寸头": "buzz cut",
    "黑色": "black", "棕色": "brown", "金色": "blonde", "银色": "silver",
    "粉色": "pink", "红色": "red", "蓝色": "blue", "绿色": "green",
    "灰色": "gray", "紫色": "purple",
    "圆脸": "round face", "鹅蛋脸": "oval face", "方脸": "square face",
    "心形脸": "heart-shaped face", "长脸": "long face",
    "纤细": "slim build", "匀称": "balanced build", "健壮": "athletic build",
    "丰满": "full build",
    "休闲": "casual", "运动": "athleisure", "商务": "business",
    "校园": "campus-inspired", "街头": "streetwear", "复古": "vintage",
    "正式": "formal", "奇幻": "fantasy",
    "温柔": "gentle", "开朗": "cheerful", "成熟": "mature",
    "神秘": "mysterious", "自信": "confident", "幽默": "playful",
    "安静": "quiet", "活泼": "lively",
    "头像": "head-and-shoulders portrait", "半身像": "half-body portrait",
    "全身立绘": "full-body character illustration", "特写": "close-up crop",
    "服装平铺": "flat-lay garment presentation", "人台展示": "mannequin display",
    "居中展示": "centered composition", "细节特写": "close-up detail composition",
    "留白构图": "composition with generous negative space",
    "对称构图": "symmetrical composition", "平铺展示": "flat-lay composition",
    "自由构图": "balanced freeform composition",
    "纯色": "clean solid-color background", "透明背景": "transparent background with an alpha channel",
    "场景背景": "contextual scene background",
    "发型素材": "hairstyle", "发色素材": "hair color",
    "眼睛素材": "eye color and shape", "脸型素材": "face shape",
    "体型素材": "body shape",
    "暖白": "warm white", "米色": "beige", "浅灰": "light gray",
    "浅粉": "pale pink", "浅蓝": "pale blue",
    "正面": "front view", "三分之二侧面": "three-quarter view",
    "侧面": "profile view", "背面": "back view",
    "柔和影棚光": "soft studio lighting", "自然日光": "natural daylight",
    "均匀漫射光": "even diffused lighting", "电影感光影": "cinematic lighting",
    "咖啡馆": "cafe", "卧室": "bedroom", "城市街道": "city street",
    "公园": "park", "海边": "seaside", "幻想空间": "fantasy setting",
    "温暖": "warm", "浪漫": "romantic", "宁静": "calm",
    "活泼": "lively", "梦幻": "dreamlike",
    "暖橙": "warm orange", "奶油色": "cream", "粉紫": "pink and lavender",
    "清新绿": "fresh green", "冷蓝": "cool blue", "中性色": "neutral",
    "横向场景": "wide landscape composition", "纵向场景": "vertical composition",
    "方形场景": "square composition",
}

_ALIASES = {
    "character": "角色生成", "feature": "外貌特征素材",
    "outfit": "穿搭素材", "background": "背景图片", "custom": "自定义素材",
}


def _value(values: Mapping[str, Any], key: str, default: str = "") -> str:
    raw = values.get(key, default)
    return str(raw).strip() if raw is not None else ""


def _term(value: str) -> str:
    return _TERMS.get(value, value)


def translate_feature_value(feature_type: str, value: str) -> str:
    """Return the English feature label, preserving editable placeholders.

    ``feature_type`` is part of the public signature so callers can keep a
    single translation path for any feature category. Unknown custom values
    are kept as entered.
    """
    if feature_type not in FEATURE_VALUES:
        raise ValueError(f"Unsupported feature type: {feature_type}")
    return _term(value)


def _detail(values: Mapping[str, Any]) -> str:
    detail = _value(values, "custom_description")
    return f"Additional art direction: {detail}." if detail else ""


def _reference_guidance(
    values: Mapping[str, Any], *, preserve_identity: bool = False, feature_only: bool = False
) -> str:
    if not values.get("reference_image"):
        return ""
    if preserve_identity:
        guidance = (
            "Use the supplied reference image to retain character identity, "
            "rendering style, palette, and proportions."
        )
        if feature_only:
            return f"{guidance} Change only the selected feature."
        return guidance
    return (
        "Use the supplied reference image as a visual guide for rendering style "
        "and palette while creating an original composition."
    )


def _background(value: str) -> str:
    return f"Use a {_term(value)}." if value else ""


def _art_style(values: Mapping[str, Any]) -> str:
    return _term(_value(values, "art_style", "半写实动漫"))


def _character(values: Mapping[str, Any]) -> str:
    age_raw = values.get("age", 25)
    try:
        age = int(age_raw)
    except (TypeError, ValueError) as exc:
        raise ValueError("Character age must be an integer from 18 to 80.") from exc
    if not 18 <= age <= 80:
        raise ValueError("Character age must be from 18 to 80.")

    name = _value(values, "name")
    subject = f" named {name}" if name else ""
    gender = _term(_value(values, "gender", "女性"))
    identity = f"Create an original adult {gender} character{subject}, age {age}."
    appearance = [
        _term(_value(values, "hairstyle")),
        f"{_term(_value(values, 'hair_color'))} hair" if _value(values, "hair_color") else "",
        f"{_term(_value(values, 'eye_color'))} eyes" if _value(values, "eye_color") else "",
        _term(_value(values, "face_shape")),
        _term(_value(values, "body_type")),
    ]
    appearance = [part for part in appearance if part]
    outfit = _term(_value(values, "outfit_style"))
    personalities = values.get("personality") or ()
    if isinstance(personalities, str):
        personalities = [part.strip() for part in personalities.replace("，", ",").split(",")]
    personality_text = ", ".join(_term(str(part).strip()) for part in personalities if str(part).strip())
    parts = [
        identity,
        f"Art style: {_art_style(values)}.",
        f"Appearance: {', '.join(appearance)}." if appearance else "",
        f"Outfit: {outfit} clothing with a coherent, production-ready design." if outfit else "",
        f"Personality conveyed through expression and pose: {personality_text}." if personality_text else "",
        f"Composition: {_term(_value(values, 'composition', '全身立绘'))}.",
        _background(_value(values, "background_type", "纯色")),
        "One character only, consistent anatomy, clean silhouette, polished details, no text or watermark.",
        _reference_guidance(values, preserve_identity=True),
        _detail(values),
    ]
    return " ".join(part for part in parts if part)


def _feature(values: Mapping[str, Any]) -> str:
    feature_type = _value(values, "feature_type", "发型素材")
    if feature_type not in FEATURE_VALUES:
        raise ValueError(f"Unsupported feature type: {feature_type}")
    feature_value = _value(values, "feature_value")
    feature = _term(feature_type)
    requested_view = _value(values, "view", "正面")
    allowed_views = FEATURE_VIEW_OPTIONS[feature_type]
    view = _term(requested_view if requested_view in allowed_views else allowed_views[0])
    requested_composition = _value(values, "composition", FEATURE_DEFAULT_COMPOSITION[feature_type])
    allowed_compositions = FEATURE_COMPOSITION_OPTIONS[feature_type]
    composition = _term(
        requested_composition if requested_composition in allowed_compositions
        else FEATURE_DEFAULT_COMPOSITION[feature_type]
    )
    lighting = _term(_value(values, "lighting", "柔和影棚光"))
    background_color = _value(values, "background_color", "暖白")
    if background_color == "自定义":
        background_color = _value(values, "custom_background_color", "暖白")
    color = _term(background_color)
    size = _value(values, "image_size", "1024x1024")
    aspect = {
        "1024x1024": "square", "1024x1536": "vertical", "1536x1024": "horizontal"
    }.get(size, "balanced")
    translated = translate_feature_value(feature_type, feature_value)
    subject = f" showing {translated}" if translated else ""
    visibility_guidance = {
        "发型素材": "Show the complete hairstyle, including hairline, silhouette, and hair ends, with shoulders as scale reference.",
        "发色素材": "Show enough of the hair mass for the color to read clearly; keep hair texture and lighting consistent across cards.",
        "眼睛素材": "Frame the eye region tightly, with the iris and eyelids clearly visible; avoid a distant full-body view.",
        "脸型素材": "Show the full facial outline from forehead to chin, with hair kept clear of the jaw and cheeks.",
        "体型素材": "Show the whole adult figure from head to toe in a comparable neutral pose and fitted, non-distracting clothing.",
    }[feature_type]
    parts = [
        f"Create one original {feature} selection card{subject} for a character customization interface.",
        f"Art style: {_art_style(values)}. Keep the same character identity, rendering style, scale, camera, lighting, and margins across the series.",
        f"View: {view}. Composition: {composition}, {aspect} framing.",
        visibility_guidance,
        f"Lighting: {lighting}. Background: uniform {color}.",
        "Make the selected feature clearly visible and central. Clean edges, even spacing, no labels, no text, no watermark.",
        _reference_guidance(values, preserve_identity=True, feature_only=True),
        _detail(values),
    ]
    return " ".join(part for part in parts if part)


def _outfit(values: Mapping[str, Any]) -> str:
    style = _term(_value(values, "outfit_style", "休闲"))
    gender = _term(_value(values, "gender"))
    composition_value = _value(values, "composition", "全身立绘")
    composition = _term(composition_value)
    if composition_value == "服装平铺":
        presentation = "Arrange the garments and accessories as a neat flat lay without a person."
    elif composition_value == "人台展示":
        presentation = "Display the complete outfit on a mannequin without a human model."
    else:
        wearer = f"adult {gender} model" if gender else "adult model"
        presentation = f"Show the outfit worn by one {wearer} with a clear, natural pose."
    garment_focus = (
        "Show garment shapes, layering, materials, color coordination, and accessories clearly."
        if composition_value == "半身像"
        else "Show the complete garments, layering, textures, color coordination, and accessories clearly."
    )
    parts = [
        f"Create an original {style} outfit concept.",
        f"Design the clothing for an adult {gender}." if gender and composition_value in ("服装平铺", "人台展示") else "",
        f"Art style: {_art_style(values)}. Composition: {composition}.",
        presentation,
        garment_focus,
        f"Outfit details: {_value(values, 'outfit_description')}." if _value(values, "outfit_description") else "",
        _background(_value(values, "background_type", "纯色")),
        "Polished catalog-quality presentation, coherent proportions, no text or watermark.",
        _reference_guidance(values),
        _detail(values),
    ]
    return " ".join(part for part in parts if part)


def _background_image(values: Mapping[str, Any]) -> str:
    scene_value = _value(values, "scene")
    scene = "school campus" if scene_value == "校园" else (_term(scene_value) or "a versatile visual backdrop")
    mood = _term(_value(values, "mood", "温暖"))
    palette = _term(_value(values, "palette", "暖橙"))
    lighting = _term(_value(values, "lighting", "柔和影棚光"))
    composition = _term(_value(values, "composition", "横向场景"))
    parts = [
        f"Create an original background image featuring {scene}.",
        f"Art style: {_art_style(values)}. Mood: {mood}. Color palette: {palette}.",
        f"Lighting: {lighting}. Composition: {composition}.",
        "Use clear visual hierarchy and leave practical negative space where appropriate for product use. Avoid unintended text, logos, or watermarks.",
        _reference_guidance(values),
        _detail(values),
    ]
    return " ".join(part for part in parts if part)


def _custom(values: Mapping[str, Any]) -> str:
    subject = _value(values, "subject") or "a unique visual asset"
    parts = [
        f"Create an original image of {subject}.",
        f"Art style: {_art_style(values)}.",
        f"Composition: {_term(_value(values, 'composition'))}." if _value(values, "composition") else "",
        _background(_value(values, "background_type")),
        "Keep the chosen subject as the clear focal point, with polished details and framing suited to its intended use. Avoid unintended text or watermark.",
        _reference_guidance(values),
        _detail(values),
    ]
    return " ".join(part for part in parts if part)


def build_prompt(asset_type: str, values: Mapping[str, Any]) -> str:
    """Build an editable prompt for one asset.

    ``asset_type`` accepts the Chinese UI labels or their English aliases.
    Unrecognized asset types and invalid adult character ages raise ValueError.
    Seed and reference-image data are never embedded in prompts; providers must
    receive those parameters only when they support them. A supplied reference
    adds a short visual-consistency instruction.
    """
    normalized = _ALIASES.get(asset_type, asset_type)
    builders = {
        "角色生成": _character,
        "外貌特征素材": _feature,
        "穿搭素材": _outfit,
        "背景图片": _background_image,
        "自定义素材": _custom,
    }
    if normalized not in builders:
        raise ValueError(f"Unsupported asset type: {asset_type}")
    return builders[normalized](values)
