"""Behavior checks for the editable prompt templates."""

import unittest

from studio.prompts import (
    ASSET_TYPES,
    COMMON_OPTIONS,
    FEATURE_COMPOSITION_OPTIONS,
    FEATURE_DEFAULT_COMPOSITION,
    FEATURE_OPTIONS,
    FEATURE_VALUES,
    FEATURE_VIEW_OPTIONS,
    OUTFIT_OPTIONS,
    build_prompt,
    translate_feature_value,
)


class PromptTests(unittest.TestCase):
    def test_every_asset_type_has_a_prompt(self) -> None:
        values = {
            "name": "Mira",
            "age": 24,
            "feature_type": "发型素材",
            "feature_value": "短发",
            "subject": "a companion avatar",
        }
        for asset_type in ASSET_TYPES:
            with self.subTest(asset_type=asset_type):
                prompt = build_prompt(asset_type, values)
                self.assertTrue(prompt.startswith("Create an original") or prompt.startswith("Create one original"))
                self.assertGreater(len(prompt), 100)

    def test_character_includes_selected_attributes(self) -> None:
        prompt = build_prompt(
            "角色生成",
            {
                "name": "Mira",
                "gender": "女性",
                "age": 24,
                "art_style": "半写实动漫",
                "hairstyle": "马尾",
                "hair_color": "银色",
                "eye_color": "绿色",
                "face_shape": "鹅蛋脸",
                "body_type": "匀称",
                "outfit_style": "休闲",
                "personality": ["温柔", "自信"],
                "composition": "全身立绘",
                "background_type": "透明背景",
                "custom_description": "A small star-shaped pin on the jacket",
            },
        )
        for fragment in (
            "Mira", "age 24", "ponytail", "silver hair", "green eyes",
            "oval face", "balanced build", "casual", "gentle, confident",
            "full-body", "transparent background", "star-shaped pin",
        ):
            with self.subTest(fragment=fragment):
                self.assertIn(fragment, prompt)

    def test_character_age_rejects_non_adult_or_out_of_range(self) -> None:
        for age in (17, 81, "unknown"):
            with self.subTest(age=age):
                with self.assertRaises(ValueError):
                    build_prompt("character", {"age": age})

    def test_feature_options_and_template(self) -> None:
        self.assertEqual(FEATURE_OPTIONS["feature_type"], tuple(FEATURE_VALUES))
        self.assertEqual(translate_feature_value("发型素材", "短发"), "short hair")
        template = build_prompt(
            "feature",
            {
                "feature_type": "发型素材",
                "feature_value": "{feature_value}",
                "background_color": "米色",
                "view": "侧面",
                "lighting": "自然日光",
                "image_size": "1024x1536",
                "seed": 123,
                "reference_image": "/some/file.png",
            },
        )
        self.assertIn("{feature_value}", template)
        self.assertIn("beige", template)
        self.assertIn("profile view", template)
        self.assertIn("natural daylight", template)
        self.assertIn("same character identity", template)
        self.assertNotIn("123", template)
        self.assertNotIn("/some/file.png", template)

    def test_feature_framing_keeps_each_option_visible(self) -> None:
        eyes = build_prompt(
            "feature",
            {"feature_type": "眼睛素材", "feature_value": "绿色", "composition": "全身立绘", "view": "背面"},
        )
        body = build_prompt(
            "feature",
            {"feature_type": "体型素材", "feature_value": "健壮", "composition": "特写"},
        )
        face = build_prompt("feature", {"feature_type": "脸型素材", "feature_value": "圆脸"})
        self.assertIn("close-up crop", eyes)
        self.assertIn("front view", eyes)
        self.assertIn("iris and eyelids", eyes)
        self.assertNotIn("full-body character illustration", eyes)
        self.assertIn("full-body character illustration", body)
        self.assertIn("head to toe", body)
        self.assertIn("forehead to chin", face)
        self.assertEqual(FEATURE_DEFAULT_COMPOSITION["眼睛素材"], "特写")
        self.assertEqual(FEATURE_COMPOSITION_OPTIONS["体型素材"], ("全身立绘",))
        self.assertNotIn("背面", FEATURE_VIEW_OPTIONS["眼睛素材"])

    def test_reference_guidance_has_no_path_and_uses_identity_for_features(self) -> None:
        prompt = build_prompt(
            "feature",
            {"feature_type": "发型素材", "feature_value": "短发", "reference_image": "/tmp/reference.png"},
        )
        self.assertIn("supplied reference image", prompt)
        self.assertIn("retain character identity", prompt)
        self.assertIn("Change only the selected feature", prompt)
        self.assertNotIn("/tmp/reference.png", prompt)

    def test_outfit_presentation_modes(self) -> None:
        self.assertIn("人台展示", OUTFIT_OPTIONS["composition"])
        self.assertIn("中性", OUTFIT_OPTIONS["gender"])
        flat_lay = build_prompt("outfit", {"composition": "服装平铺", "gender": "女性"})
        mannequin = build_prompt("outfit", {"composition": "人台展示"})
        model = build_prompt("outfit", {"composition": "全身立绘", "gender": "中性"})
        self.assertIn("without a person", flat_lay)
        self.assertNotIn("worn by", flat_lay)
        self.assertIn("mannequin without a human model", mannequin)
        self.assertIn("adult gender-neutral model", model)

    def test_general_assets_do_not_assume_portraits_or_fixed_aspect_ratio(self) -> None:
        self.assertNotIn("横向构图", COMMON_OPTIONS["composition"])
        self.assertNotIn("纵向构图", COMMON_OPTIONS["composition"])
        background = build_prompt("background", {"scene": "an abstract gradient texture"})
        custom = build_prompt("custom", {"subject": "a ceramic vase", "composition": "居中展示"})
        self.assertIn("background image featuring an abstract gradient texture", background)
        self.assertNotIn("No people", background)
        self.assertIn("a ceramic vase", custom)
        self.assertIn("centered composition", custom)
        self.assertNotIn("portrait", custom)

    def test_outfit_background_and_custom_details(self) -> None:
        outfit = build_prompt("outfit", {"outfit_style": "复古", "outfit_description": "A plaid coat"})
        background = build_prompt("background", {"scene": "海边", "palette": "暖橙"})
        custom = build_prompt("custom", {"subject": "a floating lantern", "custom_description": "soft haze"})
        self.assertIn("vintage outfit", outfit)
        self.assertIn("plaid coat", outfit)
        self.assertIn("seaside", background)
        self.assertIn("warm orange", background)
        self.assertIn("floating lantern", custom)
        self.assertIn("soft haze", custom)

    def test_unknown_type_rejected(self) -> None:
        with self.assertRaises(ValueError):
            build_prompt("未知", {})


if __name__ == "__main__":
    unittest.main()
