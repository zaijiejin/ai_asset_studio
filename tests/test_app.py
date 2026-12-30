"""End-to-end Streamlit flows with the local demo provider only."""

from __future__ import annotations

import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from PIL import Image
from streamlit.testing.v1 import AppTest

from studio.models import ProviderError
from studio.service import StudioService


APP = Path(__file__).resolve().parents[1] / "app.py"


class AppFlows(unittest.TestCase):
    def setUp(self) -> None:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        env = patch.dict(os.environ, {
            "AI_ASSET_STUDIO_DATA_DIR": temp.name,
            "OPENAI_API_KEY": "",
            "ARK_API_KEY": "",
        })
        env.start()
        self.addCleanup(env.stop)
        self.at = AppTest.from_file(str(APP), default_timeout=30).run()
        self.assert_no_ui_exception()
        self.assertEqual(self.at.selectbox(key="provider").value, "demo")

    def assert_no_ui_exception(self) -> None:
        self.assertEqual([exc.message for exc in self.at.exception], [])

    def service(self) -> StudioService:
        return StudioService()

    def navigate(self, kind: str) -> None:
        self.at.button(key=f"nav_{kind}").click().run()
        self.assert_no_ui_exception()
        self.assertEqual(self.at.session_state["page"], kind)

    def generate(self) -> None:
        self.assertFalse(self.at.button(key="generate").disabled)
        self.at.button(key="generate").click().run()
        self.assert_no_ui_exception()

    def test_five_modes_generate_and_save_local_pngs(self) -> None:
        for kind in ("character", "feature", "outfit", "background", "custom"):
            with self.subTest(kind=kind):
                if kind != "character":
                    self.navigate(kind)
                if kind == "custom":
                    self.at.text_input(key="field_custom_subject").set_value("a ceramic vase").run()
                self.generate()
                record = self.service().list_assets(kind=kind)[0]
                self.assertEqual(record.provider, "demo")
                self.assertEqual(record.metadata["is_demo"], True)
                path = Path(record.file_path)
                self.assertTrue(path.is_file())
                with Image.open(path) as image:
                    self.assertEqual((image.width, image.height), (record.width, record.height))
                    self.assertEqual(image.format, "PNG")
                self.assertFalse(self.at.button(key="reuse").disabled)
        self.assertEqual(self.service().count_assets(), 5)

    def test_feature_batch_expands_template_and_rejects_missing_placeholder(self) -> None:
        self.navigate("feature")
        self.at.multiselect(key="field_feature_selection_发型素材").set_value(["短发", "长发"]).run()
        self.assertIn("{feature_value}", self.at.text_area(key="field_feature_prompt").value)
        self.assertIn("2 张", self.at.button(key="generate").label)

        self.at.text_area(key="field_feature_prompt").set_value("No batch placeholder").run()
        self.generate()
        self.assertEqual(self.service().count_assets("feature"), 0)
        self.assertTrue(any("{feature_value}" in error.value for error in self.at.error))

        self.at.button(key="field_feature_restore").click().run()
        self.generate()
        records = self.service().list_assets(kind="feature")
        self.assertEqual(len(records), 2)
        self.assertEqual({record.metadata["params"]["feature_value"] for record in records}, {"短发", "长发"})
        self.assertTrue(any("short hair" in record.prompt for record in records))
        self.assertTrue(any("long hair" in record.prompt for record in records))
        self.assertTrue(all("{feature_value}" not in record.prompt for record in records))

    def test_partial_batch_failure_keeps_saved_images_and_shows_error(self) -> None:
        self.navigate("feature")
        self.at.multiselect(key="field_feature_selection_发型素材").set_value(["短发", "长发"]).run()
        original_generate = StudioService.generate
        calls = 0

        def fail_second(service, *args, **kwargs):
            nonlocal calls
            calls += 1
            if calls == 2:
                raise ProviderError("simulated second-image failure")
            return original_generate(service, *args, **kwargs)

        with patch.object(StudioService, "generate", fail_second):
            self.generate()
        records = self.service().list_assets(kind="feature")
        self.assertEqual(calls, 2)
        self.assertEqual(len(records), 1)
        self.assertTrue(Path(records[0].file_path).is_file())
        self.assertEqual(self.at.session_state["active_feature"], records[0].id)
        self.assertTrue(any("第 2 张生成失败" in error.value for error in self.at.error))

    def test_prompt_edit_restore_and_mode_switch_keep_each_draft(self) -> None:
        original = self.at.text_area(key="field_character_prompt").value
        self.at.text_area(key="field_character_prompt").set_value("A manually edited prompt").run()
        self.navigate("custom")
        self.at.text_input(key="field_custom_subject").set_value("a tiny orange fox icon").run()
        self.navigate("character")
        self.assertEqual(self.at.text_area(key="field_character_prompt").value, "A manually edited prompt")
        self.at.button(key="field_character_restore").click().run()
        self.assertEqual(self.at.text_area(key="field_character_prompt").value, original)
        self.navigate("custom")
        self.assertEqual(self.at.text_input(key="field_custom_subject").value, "a tiny orange fox icon")

    def test_provider_switch_and_repeat_use_original_prompt(self) -> None:
        self.generate()
        first = self.service().list_assets(kind="character")[0]
        self.at.selectbox(key="provider").set_value("openai").run()
        self.assert_no_ui_exception()
        self.assertTrue(self.at.button(key="generate").disabled)
        self.assertTrue(self.at.button(key="repeat").disabled)

        self.at.selectbox(key="provider").set_value("demo").run()
        self.at.text_area(key="field_character_prompt").set_value("An unrelated new prompt").run()
        self.at.button(key="repeat").click().run()
        self.assert_no_ui_exception()
        records = self.service().list_assets(kind="character")
        self.assertEqual(len(records), 2)
        self.assertNotEqual(records[0].id, first.id)
        self.assertEqual(records[0].prompt, first.prompt)
        self.assertEqual(records[0].metadata["params"], first.metadata["params"])
        self.assertTrue(Path(first.file_path).is_file())

    def test_preview_selection_and_reuse_restore_saved_parameters(self) -> None:
        self.generate()
        first = self.service().list_assets(kind="character")[0]
        self.at.text_input(key="field_character_name").set_value("Nova").run()
        self.assertIn("Nova", self.at.text_area(key="field_character_prompt").value)
        self.generate()
        second = self.service().list_assets(kind="character")[0]
        self.assertNotEqual(first.id, second.id)

        choice = next(box for box in self.at.selectbox if box.key and box.key.startswith("choice_character_"))
        choice.set_value(first.id).run()
        self.assert_no_ui_exception()
        self.assertEqual(self.at.session_state["active_character"], first.id)
        self.at.button(key="reuse").click().run()
        self.assert_no_ui_exception()
        self.assertEqual(next(box.value for box in self.at.text_input if box.label == "角色姓名"), "林夏")
        self.assertEqual(self.at.text_area[0].value, first.prompt)


if __name__ == "__main__":
    unittest.main()
