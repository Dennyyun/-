import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock


class CommonDateTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.run_mock = Mock()
        xbot_visual = types.ModuleType("xbot_visual")
        xbot_visual.process = types.SimpleNamespace(run=cls.run_mock)
        sys.modules["xbot_visual"] = xbot_visual

        path = Path(__file__).resolve().parents[1] / "common_date.py"
        spec = importlib.util.spec_from_file_location("common_date", path)
        assert spec is not None
        assert spec.loader is not None
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def setUp(self) -> None:
        self.run_mock.reset_mock()
        self.run_mock.side_effect = None
        self.run_mock.return_value = None

    def test_passes_date_format_parameter_and_returns_result(self) -> None:
        self.run_mock.return_value = "2026/07/13"
        args = {
            "humanized_string": "今日日期",
            "formatting_string": "YYYY/MM/DD",
            "without_zeros": False,
        }

        self.module.main(args)

        self.assertEqual(args["formatted_string"], "2026/07/13")
        self.run_mock.assert_called_once()
        call_inputs = self.run_mock.call_args.kwargs["inputs"]
        self.assertEqual(call_inputs["formatting_string"], "YYYY/MM/DD")

    def test_uses_defaults_when_optional_parameters_are_missing(self) -> None:
        self.run_mock.return_value = "2026-07-13"
        args = {}

        self.module.main(args)

        call_inputs = self.run_mock.call_args.kwargs["inputs"]
        self.assertEqual(call_inputs["humanized_string"], "今日日期")
        self.assertEqual(call_inputs["formatting_string"], "YYYY-MM-DD")
        self.assertFalse(call_inputs["without_zeros"])

    def test_rejects_empty_date_format(self) -> None:
        with self.assertRaisesRegex(ValueError, "formatting_string"):
            self.module.main({"formatting_string": ""})

        self.run_mock.assert_not_called()

    def test_does_not_swallow_runtime_exception(self) -> None:
        self.run_mock.side_effect = RuntimeError("影刀调用失败")

        with self.assertLogs(self.module.logger, level="ERROR"):
            with self.assertRaisesRegex(RuntimeError, "影刀调用失败"):
                self.module.main({})


if __name__ == "__main__":
    unittest.main()
