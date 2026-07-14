import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import Mock


class YingdaoMainTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.browser = types.ModuleType("yingdao_entry.dp_browser")
        cls.browser.open_page = Mock()
        cls.browser.get_page = Mock()
        cls.browser.navigate = Mock()
        for name in (
            "activate",
            "close",
            "execute_javascript",
            "get_html",
            "get_text",
            "get_title",
            "get_url",
            "go_back",
            "go_forward",
            "is_load_completed",
            "reload",
            "scroll_to",
            "stop_load",
            "wait_load_completed",
        ):
            setattr(cls.browser, name, Mock())

        cls.cookie = types.ModuleType("yingdao_entry.dp_cookie")
        cls.cookie.get_cookies = Mock()
        cls.cookie.get_cookie = Mock()
        cls.cookie.set_cookie = Mock()
        cls.cookie.remove_cookie = Mock()

        cls.element = types.ModuleType("yingdao_entry.dp_element")
        cls.element.input_text = Mock()
        cls.element.input_password = Mock()
        cls.element.click_element = Mock()
        cls.element.wait_element = Mock()
        for name in (
            "find_element",
            "find_elements",
            "find_by_css",
            "find_all_by_css",
            "find_by_xpath",
            "find_all_by_xpath",
            "wait_appear",
            "wait_disappear",
            "get_value",
            "get_attribute",
            "get_all_attributes",
            "is_checked",
            "is_enabled",
            "is_displayed",
        ):
            setattr(cls.element, name, Mock())

        cls.file = types.ModuleType("yingdao_entry.dp_file")
        cls.file.upload = Mock()
        cls.file.download = Mock()
        cls.file.download_url = Mock()

        cls.network = types.ModuleType("yingdao_entry.dp_network")
        cls.network.start_monitor_network = Mock()
        cls.network.stop_monitor_network = Mock()
        cls.network.get_responses = Mock()

        package = types.ModuleType("yingdao_entry")
        package.__path__ = []
        package.dp_browser = cls.browser
        package.dp_cookie = cls.cookie
        package.dp_element = cls.element
        package.dp_file = cls.file
        package.dp_network = cls.network
        sys.modules["yingdao_entry"] = package
        sys.modules["yingdao_entry.dp_browser"] = cls.browser
        sys.modules["yingdao_entry.dp_cookie"] = cls.cookie
        sys.modules["yingdao_entry.dp_element"] = cls.element
        sys.modules["yingdao_entry.dp_file"] = cls.file
        sys.modules["yingdao_entry.dp_network"] = cls.network

        path = Path(__file__).resolve().parents[1] / "main.py"
        spec = importlib.util.spec_from_file_location("yingdao_entry.main", path)
        assert spec is not None
        assert spec.loader is not None
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def setUp(self) -> None:
        for mock in (
            self.browser.open_page,
            self.browser.get_page,
            self.browser.navigate,
            self.element.input_text,
            self.element.input_password,
            self.element.click_element,
            self.element.wait_element,
            self.cookie.get_cookies,
            self.cookie.get_cookie,
            self.cookie.set_cookie,
            self.cookie.remove_cookie,
            self.file.upload,
            self.file.download,
            self.file.download_url,
            self.network.start_monitor_network,
            self.network.stop_monitor_network,
            self.network.get_responses,
        ):
            mock.reset_mock()
            mock.side_effect = None
            mock.return_value = None
        for name in (
            "find_element",
            "find_elements",
            "find_by_css",
            "find_all_by_css",
            "find_by_xpath",
            "find_all_by_xpath",
            "wait_appear",
            "wait_disappear",
            "get_value",
            "get_attribute",
            "get_all_attributes",
            "is_checked",
            "is_enabled",
            "is_displayed",
        ):
            mock = getattr(self.element, name)
            mock.reset_mock()
            mock.side_effect = None
            mock.return_value = None
        for name in (
            "activate",
            "close",
            "execute_javascript",
            "get_html",
            "get_text",
            "get_title",
            "get_url",
            "go_back",
            "go_forward",
            "is_load_completed",
            "reload",
            "scroll_to",
            "stop_load",
            "wait_load_completed",
        ):
            mock = getattr(self.browser, name)
            mock.reset_mock()
            mock.side_effect = None
            mock.return_value = None

    def test_open_page_writes_page_to_args(self) -> None:
        page = object()
        self.browser.open_page.return_value = page
        args = {"operation": "open_page", "url": "https://www.baidu.com"}

        self.module.main(args)

        self.assertIs(args["page"], page)
        self.browser.open_page.assert_called_once_with(
            url="https://www.baidu.com",
            address="127.0.0.1:9222",
            load_timeout=20.0,
        )

    def test_get_page_writes_page_to_args(self) -> None:
        page = object()
        self.browser.get_page.return_value = page
        args = {
            "operation": "get_page",
            "title": "百度",
            "url": "baidu.com",
            "address": "127.0.0.1:9333",
        }

        self.module.main(args)

        self.assertIs(args["page"], page)
        self.browser.get_page.assert_called_once_with(
            title="百度", url="baidu.com", address="127.0.0.1:9333"
        )

    def test_input_text_uses_locator_and_writes_success(self) -> None:
        page = object()
        args = {
            "operation": "input_text",
            "page": page,
            "locator": "#kw",
            "text": "影刀 DrissionPage",
            "timeout": 5,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.element.input_text.assert_called_once_with(
            page,
            "影刀 DrissionPage",
            xpath="#kw",
            web_ele=None,
            dp_ele=None,
            timeout=5.0,
        )

    def test_wait_element_writes_element_to_args(self) -> None:
        page = object()
        element = object()
        self.element.wait_element.return_value = element
        args = {"operation": "wait_element", "page": page, "xpath": "#result"}

        self.module.main(args)

        self.assertIs(args["element"], element)

    def test_click_element_writes_success_to_args(self) -> None:
        page = object()
        element = object()
        args = {"operation": "click_element", "page": page, "dp_ele": element}

        self.module.main(args)

        self.assertTrue(args["success"])
        self.element.click_element.assert_called_once_with(
            page,
            xpath="",
            web_ele=None,
            dp_ele=element,
            timeout=10.0,
        )

    def test_navigate_writes_success_to_args(self) -> None:
        page = object()
        args = {
            "operation": "navigate",
            "page": page,
            "url": "https://map.baidu.com",
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.browser.navigate.assert_called_once_with(
            page, "https://map.baidu.com", 20.0
        )

    def test_page_information_operations_write_named_outputs(self) -> None:
        page = object()
        cases = (
            ("get_url", "url", "https://www.baidu.com"),
            ("get_title", "title", "百度一下"),
            ("get_text", "text", "网页正文"),
            ("get_html", "html", "<html></html>"),
            ("is_load_completed", "loaded", True),
        )

        for operation, output_name, expected in cases:
            with self.subTest(operation=operation):
                function = getattr(self.browser, operation)
                function.return_value = expected
                args = {"operation": operation, "page": page}

                self.module.main(args)

                self.assertEqual(args[output_name], expected)
                function.assert_called_once_with(page)
                function.reset_mock()

    def test_reload_passes_yingdao_style_options(self) -> None:
        page = object()
        args = {
            "operation": "reload",
            "page": page,
            "ignore_cache": True,
            "load_timeout": 15,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.browser.reload.assert_called_once_with(
            page, ignore_cache=True, load_timeout=15.0
        )

    def test_execute_javascript_writes_result(self) -> None:
        page = object()
        self.browser.execute_javascript.return_value = {"ok": True}
        args = {
            "operation": "execute_javascript",
            "page": page,
            "code": "function (element, args) { return args; }",
            "argument": "value",
            "execution_world": "MAIN",
        }

        self.module.main(args)

        self.assertEqual(args["result"], {"ok": True})
        self.browser.execute_javascript.assert_called_once_with(
            page,
            code="function (element, args) { return args; }",
            argument="value",
            execution_world="MAIN",
        )

    def test_scroll_to_writes_success(self) -> None:
        page = object()
        args = {
            "operation": "scroll_to",
            "page": page,
            "location": "point",
            "behavior": "instant",
            "top": 100,
            "left": 20,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.browser.scroll_to.assert_called_once_with(
            page,
            location="point",
            behavior="instant",
            top=100.0,
            left=20.0,
        )

    def test_cookie_operations_use_plain_flow_outputs(self) -> None:
        page = object()
        cookies = [{"name": "sid", "value": "1"}]
        self.cookie.get_cookies.return_value = cookies
        args = {
            "operation": "get_cookies",
            "page": page,
            "url": "https://www.baidu.com",
            "secure": True,
        }

        self.module.main(args)

        self.assertEqual(args["cookies"], cookies)
        self.cookie.get_cookies.assert_called_once_with(
            page=page,
            address="127.0.0.1:9222",
            url="https://www.baidu.com",
            name="",
            domain="",
            path="",
            secure=True,
            session=None,
        )

    def test_set_cookie_uses_explicit_cookie_options(self) -> None:
        page = object()
        args = {
            "operation": "set_cookie",
            "page": page,
            "url": "https://www.baidu.com",
            "name": "sid",
            "value": "secret",
            "session_cookie": False,
            "expires": 300,
            "http_only": True,
            "secure": True,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.cookie.set_cookie.assert_called_once_with(
            url="https://www.baidu.com",
            name="sid",
            value="secret",
            page=page,
            address="127.0.0.1:9222",
            session_cookie=False,
            expires=300.0,
            domain="",
            path="",
            http_only=True,
            secure=True,
        )

    def test_session_cookie_allows_zero_expiry(self) -> None:
        args = {
            "operation": "set_cookie",
            "url": "https://www.baidu.com",
            "session_cookie": True,
            "expires": 0,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.assertEqual(self.cookie.set_cookie.call_args.kwargs["expires"], 0.0)

    def test_unknown_operation_is_rejected_before_branch_parameters(self) -> None:
        with self.assertRaisesRegex(ValueError, "不支持的操作"):
            self.module.main({"operation": "unknown"})

    def test_runtime_exception_is_logged_and_propagated(self) -> None:
        self.browser.navigate.side_effect = RuntimeError("网页跳转失败")
        args = {
            "operation": "navigate",
            "page": object(),
            "url": "https://www.baidu.com",
        }

        with self.assertLogs(self.module.logger, level="ERROR"):
            with self.assertRaisesRegex(RuntimeError, "网页跳转失败"):
                self.module.main(args)

        self.assertNotIn("success", args)

    def test_password_is_not_written_to_outputs(self) -> None:
        args = {
            "operation": "input_password",
            "page": object(),
            "dp_ele": object(),
            "password": "sensitive-value",
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.assertEqual(args["password"], "sensitive-value")
        self.assertNotIn("element", args)

    def test_network_operations_use_plain_outputs(self) -> None:
        page = object()
        responses = [{"url": "https://example.com/api", "status": 200}]
        self.network.get_responses.return_value = responses
        args = {
            "operation": "get_responses",
            "page": page,
            "url": "api",
            "resource_type": "XHR|Fetch",
        }

        self.module.main(args)

        self.assertEqual(args["responses"], responses)
        self.network.get_responses.assert_called_once_with(
            page,
            url="api",
            use_wildcard=False,
            resource_type="XHR|Fetch",
        )

    def test_start_network_monitor_writes_success(self) -> None:
        page = object()
        args = {
            "operation": "start_monitor_network",
            "page": page,
            "url": "*/api/*",
            "use_wildcard": True,
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.network.start_monitor_network.assert_called_once_with(
            page,
            url="*/api/*",
            use_wildcard=True,
            resource_type="All",
        )

    def test_upload_uses_yingdao_element_inputs(self) -> None:
        page = object()
        element = object()
        args = {
            "operation": "upload",
            "page": page,
            "dp_ele": element,
            "file_names": [r"C:\data\a.txt", r"C:\data\b.txt"],
        }

        self.module.main(args)

        self.assertTrue(args["success"])
        self.file.upload.assert_called_once_with(
            page,
            file_names=[r"C:\data\a.txt", r"C:\data\b.txt"],
            xpath="",
            web_ele=None,
            dp_ele=element,
            timeout=10.0,
            by_js=False,
        )

    def test_download_url_supports_original_misspelled_operation(self) -> None:
        page = object()
        self.file.download_url.return_value = r"C:\downloads\report.xlsx"
        args = {
            "operation": "dowload_url",
            "page": page,
            "url": "https://example.com/report.xlsx",
            "file_folder": r"C:\downloads",
            "file_name": None,
            "wait_complete": True,
        }

        self.module.main(args)

        self.assertEqual(args["file_path"], r"C:\downloads\report.xlsx")
        self.file.download_url.assert_called_once_with(
            page,
            url="https://example.com/report.xlsx",
            file_folder=r"C:\downloads",
            file_name="",
            overwrite=True,
            wait_complete=True,
            wait_complete_timeout=60.0,
        )

    def test_find_all_uses_browser_default_timeout(self) -> None:
        page = object()
        elements = [object(), object()]
        self.element.find_elements.return_value = elements
        args = {"operation": "find_all", "page": page, "selector": ".item"}

        self.module.main(args)

        self.assertEqual(args["elements"], elements)
        self.element.find_elements.assert_called_once_with(
            page,
            ".item",
            web_ele=None,
            dp_ele=None,
            timeout=20.0,
        )

    def test_find_by_css_can_search_inside_element(self) -> None:
        page = object()
        parent = object()
        child = object()
        self.element.find_by_css.return_value = child
        args = {
            "operation": "find_by_css",
            "page": page,
            "dp_ele": parent,
            "css_selector": ".name",
        }

        self.module.main(args)

        self.assertIs(args["element"], child)
        self.element.find_by_css.assert_called_once_with(
            page,
            ".name",
            web_ele=None,
            dp_ele=parent,
            timeout=10.0,
        )

    def test_wait_appear_accepts_selector_or_element(self) -> None:
        page = object()
        element = object()
        self.element.wait_appear.return_value = True
        args = {
            "operation": "wait_appear",
            "page": page,
            "selector_or_element": element,
        }

        self.module.main(args)

        self.assertTrue(args["appeared"])
        self.element.wait_appear.assert_called_once_with(
            page,
            locator="",
            web_ele=None,
            dp_ele=element,
            timeout=20.0,
        )

    def test_attribute_and_state_operations_write_named_outputs(self) -> None:
        page = object()
        element = object()
        cases = (
            ("get_value", "value", "文本值", "get_value"),
            (
                "get_all_attributes",
                "attributes",
                [("id", "field")],
                "get_all_attributes",
            ),
            ("is_checked", "checked", True, "is_checked"),
            ("is_enabled", "enabled", False, "is_enabled"),
            ("is_displayed", "displayed", True, "is_displayed"),
        )

        for operation, output_name, expected, function_name in cases:
            with self.subTest(operation=operation):
                function = getattr(self.element, function_name)
                function.return_value = expected
                args = {"operation": operation, "page": page, "dp_ele": element}

                self.module.main(args)

                self.assertEqual(args[output_name], expected)
                function.assert_called_once_with(
                    page,
                    xpath="",
                    web_ele=None,
                    dp_ele=element,
                    timeout=10.0,
                )
                function.reset_mock()

    def test_get_attribute_writes_named_output(self) -> None:
        page = object()
        element = object()
        self.element.get_attribute.return_value = "field-name"
        args = {
            "operation": "get_attribute",
            "page": page,
            "dp_ele": element,
            "name": "name",
        }

        self.module.main(args)

        self.assertEqual(args["attribute"], "field-name")
        self.element.get_attribute.assert_called_once_with(
            page,
            name="name",
            xpath="",
            web_ele=None,
            dp_ele=element,
            timeout=10.0,
        )

    def test_is_element_displayed_uses_immediate_lookup(self) -> None:
        page = object()
        self.element.is_displayed.return_value = False
        args = {
            "operation": "is_element_displayed",
            "page": page,
            "selector": "#missing",
        }

        self.module.main(args)

        self.assertFalse(args["displayed"])
        self.element.is_displayed.assert_called_once_with(
            page,
            xpath="#missing",
            web_ele=None,
            dp_ele=None,
            timeout=0.0,
        )


if __name__ == "__main__":
    unittest.main()
