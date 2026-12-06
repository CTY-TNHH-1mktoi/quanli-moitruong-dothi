"""Invalid relative humidity must not become evidence for model generation."""

from copy import deepcopy
import json
import unittest
from unittest.mock import patch

import chatbot
from location_catalog import get_location


class HumidityContextTests(unittest.TestCase):
    @staticmethod
    def snapshot(humidity):
        return {"DiaDiem": get_location("hanoi"), "DuLieu": {
            "DoAm": humidity, "NhietDo": -3,
            "ThoiGianNguonThoiTiet": "2026-12-05T10:00+07:00"}}

    def test_out_of_range_humidity_is_missing_in_dashboard_evidence_and_has_no_source_time(self):
        for value in (101, 999999, 10**400, -1, True, "75", float("nan"), float("inf")):
            with self.subTest(value=value):
                context = chatbot._dashboard_context(self.snapshot(value), ("DoAm",))
                self.assertIn("Độ ẩm: chưa có dữ liệu", context)
                self.assertNotIn("Thời gian dữ liệu thời tiết từ nguồn", context)

    def test_valid_temperature_keeps_its_source_time_when_humidity_is_invalid(self):
        context = chatbot._dashboard_context(self.snapshot(999999), ("NhietDo", "DoAm"))
        self.assertIn("Nhiệt độ: -3 °C", context)
        self.assertIn("Độ ẩm: chưa có dữ liệu", context)
        self.assertIn("2026-12-05T10:00+07:00", context)
        self.assertNotIn("999999", context)

    def test_zero_and_one_hundred_percent_are_valid_in_direct_and_model_context(self):
        for value in (0, 100):
            with self.subTest(value=value):
                snapshot = self.snapshot(value)
                self.assertIn(f"Độ ẩm: {value} %",
                              chatbot._dashboard_context(snapshot, ("DoAm",)))
                self.assertIn(f"hiện là {value}%", chatbot.generate_reply("Độ ẩm hiện tại bao nhiêu?", [], snapshot)["reply"])

    def test_direct_reply_does_not_report_invalid_humidity_or_drop_valid_temperature(self):
        snapshot = self.snapshot(999999)
        with patch.object(chatbot, "_load_runtime", side_effect=AssertionError("No model")):
            reply = chatbot.generate_reply("Độ ẩm hiện tại bao nhiêu?", [], snapshot)["reply"]
            weather = chatbot.generate_reply("Thời tiết hiện tại thế nào?", [], snapshot)["reply"]
        self.assertIn("chưa có số đo độ ẩm", reply)
        self.assertIn("-3 °C", weather)
        self.assertNotIn("999999", weather)

    def test_all_runtime_prompt_profiles_filter_humidity_without_mutating_source(self):
        for profile in ("default", "grounded-v15", "grounded-v16"):
            with self.subTest(profile=profile):
                snapshot = self.snapshot(999999)
                original = deepcopy(snapshot)
                with patch.object(chatbot, "MODEL_PROMPT_PROFILE", profile), \
                        patch.object(chatbot, "_model_reply", return_value={"reply": "Phản hồi giả lập.", "truncated": False}) as model:
                    chatbot.generate_reply("Giải thích chi tiết độ ẩm hiện tại bao nhiêu?", [], snapshot)
                model.assert_called_once()
                messages = model.call_args.args[0]
                self.assertNotIn("999999", json.dumps(messages, ensure_ascii=False))
                self.assertEqual(snapshot, original)


if __name__ == "__main__":
    unittest.main()
