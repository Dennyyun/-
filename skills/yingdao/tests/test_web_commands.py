import ast
import inspect
import types
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import MagicMock, patch

from skills.yingdao import db_browser, db_cookie, db_element, db_file, db_network


class CommandCoverageTest(unittest.TestCase):
    def test_every_xml_command_has_an_implementation(self):
        xml_path = Path(__file__).parents[1] / "code.activities_web.xml"
        root = ET.parse(xml_path).getroot()
        missing = []
        globals_map = {
            "get_cookies": db_cookie,
            "get_cookies_v2": db_cookie,
            "get_cookie": db_cookie,
            "set_cookie": db_cookie,
            "remove_cookie": db_cookie,
            "handle_save_dialog": db_file,
            "handle_upload_dialog": db_file,
        }
        for item in root.iter("item"):
            name = item.get("name", "")
            if item.get("kind") != "function" or not name.startswith("xbot.web"):
                continue
            command = name.rsplit(".", 1)[-1]
            if ".WebElement." in name:
                module = db_element
            elif ".WebBrowser." in name:
                module = db_browser
            else:
                module = globals_map.get(command, db_browser)
            if not callable(getattr(module, command, None)):
                missing.append(name)
        self.assertEqual(missing, [])

    def test_xml_parameter_names_and_order_are_preserved(self):
        xml_path = Path(__file__).parents[1] / "code.activities_web.xml"
        root = ET.parse(xml_path).getroot()
        globals_map = {
            "get_cookies": db_cookie,
            "get_cookies_v2": db_cookie,
            "get_cookie": db_cookie,
            "set_cookie": db_cookie,
            "remove_cookie": db_cookie,
            "handle_save_dialog": db_file,
            "handle_upload_dialog": db_file,
        }
        for item in root.iter("item"):
            name = item.get("name", "")
            method = item.findtext("item.method") or ""
            if item.get("kind") != "function" or not name.startswith("xbot.web"):
                continue
            command = name.rsplit(".", 1)[-1]
            if ".WebElement." in name:
                module, prefix = db_element, ["page", "element"]
            elif ".WebBrowser." in name:
                module, prefix = db_browser, ["page"]
            else:
                module, prefix = globals_map.get(command, db_browser), []
            definition = method.split("->", 1)[0].strip()
            node = ast.parse(f"def {definition}:\n    pass").body[0]
            expected = prefix + [
                argument.arg
                for argument in node.args.args + node.args.kwonlyargs
                if argument.arg != "self"
            ]
            actual = list(inspect.signature(getattr(module, command)).parameters)
            with self.subTest(command=name):
                self.assertEqual(actual, expected)

    def test_public_functions_use_only_simple_annotations(self):
        allowed_annotations = {inspect.Signature.empty, "str", "int", "float", "bool"}
        for module in (db_browser, db_cookie, db_element, db_file, db_network):
            for name, function in inspect.getmembers(module, inspect.isfunction):
                if name.startswith("_") or function.__module__ != module.__name__:
                    continue
                with self.subTest(module=module.__name__, function=name):
                    signature = inspect.signature(function)
                    self.assertIs(signature.return_annotation, inspect.Signature.empty)
                    for parameter in signature.parameters.values():
                        self.assertIn(parameter.annotation, allowed_annotations)
                        self.assertIs(parameter.default, inspect.Parameter.empty)
                    if signature.parameters:
                        self.assertIn("@params", function.__doc__ or "")


class BrowserCommandTest(unittest.TestCase):
    class ShadowBrowser:
        def get_url(self):
            return "https://example.com/orders"

        def get_title(self):
            return "订单中心"

    @patch.object(db_browser, "_process_debug_addresses", return_value=[])
    @patch.object(db_browser, "_probe_address", return_value=True)
    @patch.object(db_browser, "Chromium")
    @patch.object(db_browser, "ChromiumOptions")
    def test_takeover_maps_shadowbot_object_without_returning_page(
        self, options_class, chromium_class, probe, process_addresses
    ):
        shadowbot_browser = self.ShadowBrowser()
        page = MagicMock()
        page.url = "https://example.com/orders"
        page.title = "订单中心"
        chromium_class.return_value.get_tabs.return_value = [page]

        result = db_browser.takeover_shadowbot_browser(
            shadowbot_browser, 9333, 5, True
        )

        self.assertIsNone(result)
        options_class.assert_called_once_with(read_file=False)
        options_class.return_value.set_address.assert_called_once_with(
            "127.0.0.1:9333"
        )
        options_class.return_value.existing_only.assert_called_once_with(True)
        self.assertEqual(db_browser.get_title(shadowbot_browser), "订单中心")
        page.run_cdp.assert_called_once()
        db_browser.release_shadowbot_browser(shadowbot_browser)

    @patch.object(db_browser, "_process_debug_addresses", return_value=[])
    @patch.object(db_browser, "_probe_address", return_value=False)
    @patch.object(db_browser, "Chromium")
    def test_takeover_failure_never_starts_another_browser(
        self, chromium_class, probe, process_addresses
    ):
        shadowbot_browser = self.ShadowBrowser()

        with self.assertRaisesRegex(ConnectionError, "CDP 不可访问"):
            db_browser.takeover_shadowbot_browser(
                shadowbot_browser, 9333, 5, False
            )

        chromium_class.assert_not_called()

    def test_build_shadowbot_chrome_arguments_uses_isolated_profile(self):
        with TemporaryDirectory() as folder:
            arguments = db_browser.build_shadowbot_chrome_arguments(
                9333, folder, ["--window-size=1280,900"]
            )

        self.assertIn("--remote-debugging-port=9333", arguments)
        self.assertTrue(
            any(argument.startswith("--user-data-dir=") for argument in arguments)
        )
        self.assertIn(
            "--disable-blink-features=AutomationControlled", arguments
        )

    @patch.object(db_browser, "Chromium")
    def test_open_page_uses_drissionpage_4114_api(self, chromium):
        page = MagicMock()
        chromium.return_value.latest_tab = page

        result = db_browser.open_page("example.com")

        self.assertIs(result, page)
        page.get.assert_called_once_with(
            "https://example.com", timeout=20.0, show_errmsg=True
        )

    @patch.object(db_browser, "Chromium")
    def test_get_supports_wildcard_and_returns_latest_match(self, chromium):
        older = types.SimpleNamespace(title="首页", url="https://example.com/old")
        latest = types.SimpleNamespace(title="订单中心", url="https://example.com/orders")
        chromium.return_value.get_tabs.return_value = [latest, older]

        result = db_browser.get(
            "*订单*", "*/orders", "chrome", 20, True, False, False, "", False
        )

        self.assertIs(result, latest)

    def test_javascript_dialog_maps_cancel(self):
        page = MagicMock()
        page.handle_alert.return_value = "提示"

        result = db_browser.handle_javascript_dialog(page, "cancel", "", 8)

        self.assertEqual(result, "提示")
        page.handle_alert.assert_called_once_with(accept=False, send=None, timeout=8.0)

    @patch.object(db_browser, "Chromium")
    @patch.object(db_browser, "ChromiumOptions")
    def test_attach_tab_requires_existing_browser(self, options_class, chromium):
        page = object()
        options = options_class.return_value
        chromium.return_value.get_tab.return_value = page

        result = db_browser.attach_tab(9333, "tab-1")

        self.assertIs(result, page)
        options.set_local_port.assert_called_once_with(9333)
        options.existing_only.assert_called_once_with()
        chromium.assert_called_once_with(options)
        chromium.return_value.get_tab.assert_called_once_with(id_or_num="tab-1")

    @patch.object(db_browser, "Chromium")
    @patch.object(db_browser, "ChromiumOptions")
    def test_get_page_uses_strict_existing_connection(self, options_class, chromium):
        options = options_class.return_value
        tab = types.SimpleNamespace(title="订单", url="https://example.com/order")
        chromium.return_value.get_tabs.return_value = [tab]

        result = db_browser.get_page("订单", "", 9333)

        self.assertIs(result, tab)
        options.set_local_port.assert_called_once_with(9333)
        options.existing_only.assert_called_once_with()


class ElementCommandTest(unittest.TestCase):
    def test_find_in_element_and_child_index(self):
        page = MagicMock()
        owner = MagicMock()
        found = MagicMock()
        owner.ele.return_value = found

        result = db_element.find(page, owner, ".item", 5)
        child = db_element.child_at(page, owner, 0)

        self.assertIs(result, found)
        owner.ele.assert_called_once_with(".item", timeout=5.0)
        owner.child.assert_called_once_with(index=1)
        self.assertIs(child, owner.child.return_value)

    def test_element_operations_use_native_drissionpage_units(self):
        page = MagicMock()
        element = MagicMock()

        db_element.click(page, element, "left", False, "none", 0, False, None)
        db_element.set_value(page, element, "新值")
        db_element.set_attribute(page, element, "data-id", "42")

        element.click.left.assert_called_once_with(by_js=True)
        element.set.value.assert_called_once_with("新值")
        element.set.attr.assert_called_once_with("data-id", "42")

    def test_table_extraction(self):
        page = MagicMock()
        table = MagicMock()
        row = MagicMock()
        row.parent.return_value = None
        row.eles.return_value = [types.SimpleNamespace(text="A"), types.SimpleNamespace(text="B")]
        table.eles.return_value = [row]

        self.assertEqual(db_element.extract_table(page, table), [["A", "B"]])

    def test_input_check_retries_until_value_matches(self):
        page = MagicMock()
        element = MagicMock()
        element.value = "错误"
        element.input.side_effect = lambda *args, **kwargs: setattr(
            element, "value", "正确"
        )

        db_element.input(
            page, element, "正确", True, False, False, False, False, False,
            50, 1000, 0, False, None, True, 3, "正确"
        )

        element.input.assert_called_once_with("正确", clear=True, by_js=False)


class CookieFileNetworkTest(unittest.TestCase):
    @patch.object(db_cookie, "Chromium")
    def test_global_cookie_command_filters_current_browser(self, chromium):
        page = chromium.return_value.latest_tab
        page.cookies.return_value = [
            {"name": "sid", "domain": ".example.com", "path": "/", "secure": True}
        ]

        result = db_cookie.get_cookies(
            "https://www.example.com/a", "chrome", "sid", "", "", True, None
        )

        self.assertEqual(len(result), 1)

    def test_download_waits_for_mission(self):
        page = MagicMock()
        mission = MagicMock()
        mission.wait.return_value = "/tmp/report.xlsx"
        page.download.by_browser.return_value = mission
        with TemporaryDirectory() as folder:
            result = db_file.download_url(
                page, "https://example.com/a", folder, "report.xlsx", True, True, 30
            )
        self.assertEqual(result, "/tmp/report.xlsx")

    def test_network_listener_supports_drissionpage_4114(self):
        listener = MagicMock()
        page = MagicMock()
        page.listen = listener

        db_network.start_monitor_network(page, "/api/", False, "XHR|Fetch")

        listener.set_targets.assert_called_once_with(
            "/api/", False, method=("GET", "POST"), res_type=["XHR", "Fetch"]
        )
        listener.start.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
