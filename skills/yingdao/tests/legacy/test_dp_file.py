import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock


class DrissionPageFileTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        package = types.ModuleType("dp_file_modules")
        package.__path__ = []
        sys.modules["dp_file_modules"] = package

        cls.common = cls.load("dp_common")
        sys.modules["dp_file_modules.dp_common"] = cls.common
        package.dp_common = cls.common
        cls.file = cls.load("dp_file")

    @classmethod
    def load(cls, name: str) -> types.ModuleType:
        path = Path(__file__).resolve().parents[1] / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"dp_file_modules.{name}", path)
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def test_upload_uses_click_to_upload(self) -> None:
        page = MagicMock()
        element = MagicMock()

        self.file.upload(
            page,
            [r"C:\data\a.txt", r"C:\data\b.txt"],
            dp_ele=element,
            by_js=True,
        )

        element.click.to_upload.assert_called_once_with(
            [r"C:\data\a.txt", r"C:\data\b.txt"], by_js=True
        )

    def test_download_url_waits_and_returns_completed_path(self) -> None:
        page = MagicMock()
        mission = MagicMock()
        mission.wait.return_value = r"C:\downloads\report.xlsx"
        page.download.by_browser.return_value = mission

        result = self.file.download_url(
            page,
            "https://example.com/report.xlsx",
            r"C:\downloads",
            file_name="report.xlsx",
            wait_complete=True,
            wait_complete_timeout=30,
        )

        self.assertEqual(result, r"C:\downloads\report.xlsx")
        page.download.by_browser.assert_called_once_with(
            "https://example.com/report.xlsx",
            save_path=r"C:\downloads",
            rename="report.xlsx",
            timeout=30,
            file_exists="overwrite",
        )
        mission.wait.assert_called_once_with(
            show=False, timeout=30, cancel_if_timeout=True
        )

    def test_element_download_can_return_running_target_path(self) -> None:
        page = MagicMock()
        element = MagicMock()
        mission = MagicMock()
        mission.final_path = None
        mission.folder = r"C:\downloads"
        mission.name = "data.csv"
        element.click.to_download.return_value = mission

        result = self.file.download(
            page,
            r"C:\downloads",
            dp_ele=element,
            wait_complete=False,
            overwrite=False,
        )

        self.assertEqual(result, str(Path(r"C:\downloads") / "data.csv"))
        element.click.to_download.assert_called_once_with(
            save_path=r"C:\downloads",
            rename=None,
            by_js=False,
            timeout=300,
            file_exists="rename",
        )
        mission.wait.assert_not_called()

    def test_download_timeout_is_not_silently_ignored(self) -> None:
        page = MagicMock()
        page.download.by_browser.return_value = False

        with self.assertRaisesRegex(TimeoutError, "下载任务开始超时"):
            self.file.download_url(
                page,
                "https://example.com/a.zip",
                r"C:\downloads",
            )


if __name__ == "__main__":
    unittest.main()
