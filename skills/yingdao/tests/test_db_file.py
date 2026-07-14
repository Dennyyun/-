import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock

from skills.yingdao import db_file


class FileTest(unittest.TestCase):
    def test_upload_uses_click_to_upload(self) -> None:
        page = MagicMock()
        element = MagicMock()

        db_file.upload(
            page,
            element,
            [r"C:\data\a.txt", r"C:\data\b.txt"],
            True,
        )

        element.click.to_upload.assert_called_once_with(
            [r"C:\data\a.txt", r"C:\data\b.txt"],
            by_js=True,
        )

    def test_download_url_waits_and_returns_path(self) -> None:
        page = MagicMock()
        mission = MagicMock()
        mission.wait.return_value = r"C:\downloads\report.xlsx"
        page.download.by_browser.return_value = mission

        result = db_file.download_url(
            page,
            "https://example.com/report.xlsx",
            r"C:\downloads",
            "report.xlsx",
            True,
            True,
            30,
        )

        self.assertEqual(result, r"C:\downloads\report.xlsx")
        page.download.by_browser.assert_called_once_with(
            "https://example.com/report.xlsx",
            save_path=r"C:\downloads",
            rename="report.xlsx",
            timeout=30.0,
            file_exists="overwrite",
        )
        mission.wait.assert_called_once_with(
            show=False,
            timeout=30.0,
            cancel_if_timeout=True,
        )

    def test_element_download_returns_running_path(self) -> None:
        page = MagicMock()
        element = MagicMock()
        mission = MagicMock()
        mission.final_path = None
        mission.folder = r"C:\downloads"
        mission.name = "data.csv"
        element.click.to_download.return_value = mission

        result = db_file.download(
            page,
            element,
            r"C:\downloads",
            "",
            False,
            False,
            300,
            False,
        )

        self.assertEqual(result, str(Path(r"C:\downloads") / "data.csv"))
        mission.wait.assert_not_called()

    def test_download_timeout_is_not_silently_ignored(self) -> None:
        page = MagicMock()
        page.download.by_browser.return_value = False

        with self.assertRaisesRegex(TimeoutError, "下载任务开始超时"):
            db_file.download_url(
                page,
                "https://example.com/a.zip",
                r"C:\downloads",
                "",
                True,
                False,
                60,
            )

    def test_page_and_element_screenshot_return_paths(self) -> None:
        page = MagicMock()
        element = MagicMock()
        page.get_screenshot.return_value = r"C:\screens\page.png"
        element.get_screenshot.return_value = r"C:\screens\element.png"

        with TemporaryDirectory() as folder:
            page_path = db_file.screenshot_page(page, folder, "page.png", True)
            element_path = db_file.screenshot_element(
                page,
                element,
                folder,
                "element.png",
            )
            resolved_folder = str(Path(folder).resolve())

        self.assertEqual(page_path, r"C:\screens\page.png")
        self.assertEqual(element_path, r"C:\screens\element.png")
        page.get_screenshot.assert_called_once_with(
            path=resolved_folder,
            name="page.png",
            full_page=True,
        )
        element.get_screenshot.assert_called_once_with(
            path=resolved_folder,
            name="element.png",
        )


if __name__ == "__main__":
    unittest.main()
