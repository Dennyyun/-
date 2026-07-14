import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch


class OpenBaiduTest(unittest.TestCase):
    def test_main_uses_shadowbot_chrome_then_drissionpage_searches(self) -> None:
        shadow_browser = object()
        create = Mock(return_value=shadow_browser)
        xbot_module = types.ModuleType("xbot")
        xbot_module.web = types.SimpleNamespace(create=create)
        sys.modules["xbot"] = xbot_module

        keyword_element = MagicMock()
        submit_element = MagicMock()
        tab = MagicMock()
        tab.ele.side_effect = [keyword_element, submit_element]
        drission_browser = types.SimpleNamespace(latest_tab=tab)
        chromium = Mock(return_value=drission_browser)
        drission_module = types.ModuleType("DrissionPage")
        drission_module.Chromium = chromium
        sys.modules["DrissionPage"] = drission_module

        module_path = Path(__file__).with_name("test.py")
        spec = importlib.util.spec_from_file_location("yingdao_open_baidu", module_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        module.wait_for_cdp = Mock()

        browser = module.main("影刀 Playwright")

        create.assert_called_once_with(
            "https://www.baidu.com",
            mode="chrome",
            arguments=(
                "--remote-debugging-port=9222 "
                "--user-data-dir=H:\\shadowj\\skills\\yingdao\\chrome-cdp-profile"
            ),
        )
        chromium.assert_called_once_with("127.0.0.1:9222")
        module.wait_for_cdp.assert_called_once_with()
        tab.ele.assert_any_call("#kw")
        tab.ele.assert_any_call("#su")
        keyword_element.input.assert_called_once_with("影刀 Playwright")
        submit_element.click.assert_called_once_with()
        self.assertIs(browser, shadow_browser)

    @patch("urllib.request.urlopen")
    def test_wait_for_cdp_retries_until_endpoint_is_ready(self, urlopen: Mock) -> None:
        urlopen.side_effect = [OSError("尚未监听"), MagicMock()]
        module_path = Path(__file__).with_name("test.py")
        spec = importlib.util.spec_from_file_location("yingdao_wait_cdp", module_path)
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)

        with patch.object(module.time, "sleep"):
            module.wait_for_cdp(timeout=1.0)

        self.assertEqual(urlopen.call_count, 2)


if __name__ == "__main__":
    unittest.main()
