import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock


class DrissionPageModulesTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chromium = Mock()
        cls.chromium_options = Mock()
        drission_page = types.ModuleType("DrissionPage")
        drission_page.Chromium = cls.chromium
        drission_page.ChromiumOptions = cls.chromium_options
        sys.modules["DrissionPage"] = drission_page

        root = types.ModuleType("dp_modules")
        root.__path__ = []
        sys.modules["dp_modules"] = root
        cls.common = cls.load("dp_common")
        sys.modules["dp_modules.dp_common"] = cls.common
        cls.browser = cls.load("dp_browser")
        cls.element = cls.load("dp_element")

    @classmethod
    def load(cls, name: str) -> types.ModuleType:
        path = Path(__file__).resolve().parents[1] / f"{name}.py"
        spec = importlib.util.spec_from_file_location(f"dp_modules.{name}", path)
        assert spec is not None
        assert spec.loader is not None
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module

    def setUp(self) -> None:
        self.chromium.reset_mock()
        self.chromium_options.reset_mock()
        self.chromium_options.return_value.reset_mock()

    def test_browser_functions_return_and_use_page(self) -> None:
        page = MagicMock()
        self.chromium.return_value.new_tab.return_value = page

        opened = self.browser.open_page("https://www.baidu.com")
        self.browser.navigate(opened, "https://map.baidu.com")

        self.assertIs(opened, page)
        self.chromium.assert_called_once_with(self.chromium_options.return_value)
        self.chromium.return_value.new_tab.assert_called_once_with()
        page.set.load_mode.normal.assert_called_once_with()
        self.assertEqual(page.get.call_count, 2)
        page.get.assert_any_call("https://www.baidu.com", timeout=20.0, raise_err=True)
        page.get.assert_any_call("https://map.baidu.com", timeout=20.0, raise_err=True)

    def test_open_page_applies_chrome_profile_and_advanced_options(self) -> None:
        page = MagicMock()
        self.chromium.return_value.new_tab.return_value = page
        profile_path = Path(r"H:\Chrome Data\User Data\Profile 2")

        opened = self.browser.open_page(
            "https://www.baidu.com",
            port=9333,
            chrome_path=r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            profile_path=str(profile_path),
            command_line_args="--disable-gpu --window-size=1280,900",
            headless=True,
            wait_load_complete=False,
            load_timeout=15,
            raise_on_load_error=False,
        )

        options = self.chromium_options.return_value
        self.assertIs(opened, page)
        options.set_browser_path.assert_called_once_with(
            r"C:\Program Files\Google\Chrome\Application\chrome.exe"
        )
        options.set_user_data_path.assert_called_once_with(
            str(profile_path.resolve().parent)
        )
        options.set_argument.assert_any_call("--disable-gpu")
        options.set_argument.assert_any_call("--window-size", "1280,900")
        options.set_argument.assert_any_call("--profile-directory", "Profile 2")
        options.headless.assert_called_once_with(True)
        options.set_local_port.assert_called_once_with(9333)
        options.set_address.assert_not_called()
        page.set.load_mode.none.assert_called_once_with()
        page.get.assert_called_once_with(
            "https://www.baidu.com", timeout=15.0, raise_err=False
        )

    def test_open_page_accepts_user_data_root_and_profile_name(self) -> None:
        page = MagicMock()
        self.chromium.return_value.new_tab.return_value = page

        self.browser.open_page(
            "https://example.com",
            user_data_path=r"H:\Chrome Data\User Data",
            profile_directory="Default",
        )

        options = self.chromium_options.return_value
        options.set_user_data_path.assert_called_once_with(r"H:\Chrome Data\User Data")
        options.set_argument.assert_called_once_with("--profile-directory", "Default")
        options.set_address.assert_called_once_with("127.0.0.1:9222")

    def test_open_page_rejects_conflicting_profile_inputs(self) -> None:
        with self.assertRaisesRegex(ValueError, "不能同时设置"):
            self.browser.open_page(
                "https://example.com",
                profile_path=r"H:\Chrome Data\User Data\Default",
                user_data_path=r"H:\Other Data",
            )

    def test_get_page_returns_matching_page(self) -> None:
        page = object()
        self.chromium.return_value.get_tab.return_value = page

        result = self.browser.get_page(url="baidu.com")

        self.assertIs(result, page)

    def test_element_functions_resolve_and_operate_element(self) -> None:
        element = MagicMock()
        page = MagicMock()
        page.return_value = element

        self.element.input_text(page, "张三", xpath="#name")
        self.element.input_password(page, "secret", dp_ele=element)
        self.element.click_element(page, web_ele=element)
        waited = self.element.wait_element(page, xpath="#result")

        element.input.assert_any_call("张三", clear=True)
        element.input.assert_any_call("secret", clear=True)
        element.click.assert_called_once_with()
        self.assertIs(waited, element)

    def test_find_functions_use_new_call_and_eles_syntax(self) -> None:
        page = MagicMock()
        element = MagicMock()
        elements = [MagicMock(), MagicMock()]
        page.return_value = element
        page.eles.return_value = elements

        found = self.element.find_element(page, "#item", timeout=6)
        found_all = self.element.find_elements(page, ".item", timeout=7)

        self.assertIs(found, element)
        self.assertEqual(found_all, elements)
        page.assert_called_once_with("#item", timeout=6.0)
        page.eles.assert_called_once_with(".item", timeout=7.0)

    def test_css_and_xpath_find_can_be_scoped_to_element(self) -> None:
        page = MagicMock()
        parent = MagicMock()
        child = MagicMock()
        children = [MagicMock()]
        parent.return_value = child
        parent.eles.return_value = children

        found = self.element.find_by_css(page, ".name", dp_ele=parent)
        found_all = self.element.find_all_by_xpath(page, ".//li", dp_ele=parent)

        self.assertIs(found, child)
        self.assertEqual(found_all, children)
        parent.assert_called_once_with("css:.name", timeout=10.0)
        parent.eles.assert_called_once_with("xpath:.//li", timeout=10.0)
        page.assert_not_called()

    def test_wait_appear_and_disappear_return_boolean(self) -> None:
        page = MagicMock()
        page.wait.ele_displayed.return_value = True
        page.wait.ele_hidden.return_value = False
        element = object()

        appeared = self.element.wait_appear(page, locator="#dialog", timeout=8)
        disappeared = self.element.wait_disappear(page, dp_ele=element, timeout=9)

        self.assertTrue(appeared)
        self.assertFalse(disappeared)
        page.wait.ele_displayed.assert_called_once_with(
            "#dialog", timeout=8.0, raise_err=False
        )
        page.wait.ele_hidden.assert_called_once_with(
            element, timeout=9.0, raise_err=False
        )

    def test_element_value_attributes_and_states(self) -> None:
        page = MagicMock()
        element = MagicMock()
        element.value = "输入值"
        element.attr.return_value = "field-name"
        element.attrs = {"id": "field", "name": "field-name"}
        element.states.is_checked = True
        element.states.is_enabled = False
        element.states.is_displayed = True

        self.assertEqual(self.element.get_value(page, dp_ele=element), "输入值")
        self.assertEqual(
            self.element.get_attribute(page, "name", dp_ele=element),
            "field-name",
        )
        self.assertEqual(
            self.element.get_all_attributes(page, dp_ele=element),
            [("id", "field"), ("name", "field-name")],
        )
        self.assertTrue(self.element.is_checked(page, dp_ele=element))
        self.assertFalse(self.element.is_enabled(page, dp_ele=element))
        self.assertTrue(self.element.is_displayed(page, dp_ele=element))

    def test_is_displayed_returns_false_when_element_is_missing(self) -> None:
        page = MagicMock()
        page.return_value = None

        result = self.element.is_displayed(page, xpath="#missing", timeout=0)

        self.assertFalse(result)
        page.assert_called_once_with("#missing", timeout=0.0)

    def test_page_information_functions(self) -> None:
        body = types.SimpleNamespace(text="网页正文")
        page = MagicMock()
        page.url = "https://www.baidu.com"
        page.title = "百度一下"
        page.html = "<html></html>"
        page.return_value = body

        self.assertEqual(self.browser.get_url(page), "https://www.baidu.com")
        self.assertEqual(self.browser.get_title(page), "百度一下")
        self.assertEqual(self.browser.get_text(page), "网页正文")
        self.assertEqual(self.browser.get_html(page), "<html></html>")
        page.assert_called_once_with("t:body")

    def test_page_navigation_and_lifecycle_functions(self) -> None:
        page = MagicMock()
        page.wait.doc_loaded.return_value = True
        page.states.is_loading = False

        self.browser.activate(page)
        self.browser.go_back(page, 8)
        self.browser.go_forward(page, 9)
        self.browser.reload(page, ignore_cache=True, load_timeout=11)
        self.browser.stop_load(page)
        loaded = self.browser.is_load_completed(page)
        self.browser.close(page)

        page.activate.assert_called_once_with()
        page.back.assert_called_once_with()
        page.forward.assert_called_once_with()
        page.refresh.assert_called_once_with(ignore_cache=True)
        self.assertEqual(page.wait.doc_loaded.call_count, 3)
        page.stop_loading.assert_called_once_with()
        self.assertTrue(loaded)
        page.close.assert_called_once_with()

    def test_wait_load_completed_raises_on_timeout(self) -> None:
        page = MagicMock()
        page.wait.doc_loaded.return_value = False

        with self.assertRaisesRegex(TimeoutError, "12"):
            self.browser.wait_load_completed(page, 12)

    def test_javascript_and_scroll_functions(self) -> None:
        page = MagicMock()
        page.run_js.return_value = "执行结果"

        result = self.browser.execute_javascript(
            page, "function (element, args) { return args; }", "参数", "MAIN"
        )
        self.browser.scroll_to(
            page, location="point", behavior="instant", top=120, left=30
        )

        self.assertEqual(result, "执行结果")
        first_call = page.run_js.call_args_list[0]
        self.assertIn("action(null, argument)", first_call.args[0])
        self.assertEqual(first_call.args[1:], ("参数",))
        second_call = page.run_js.call_args_list[1]
        self.assertEqual(second_call.args[1:], ("point", 120.0, 30.0, "instant"))


if __name__ == "__main__":
    unittest.main()
