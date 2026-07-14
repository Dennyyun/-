import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch

from skills.yingdao import db_browser, db_element


class BrowserTest(unittest.TestCase):
    @patch.object(db_browser, "Chromium")
    def test_open_page_uses_drissionpage_default_configuration(
        self,
        chromium_class: Mock,
    ) -> None:
        page = MagicMock()
        chromium_class.return_value.latest_tab = page

        result = db_browser.open_page("www.baidu.com")

        self.assertIs(result, page)
        chromium_class.assert_called_once_with()
        page.set.load_mode.normal.assert_called_once_with()
        page.get.assert_called_once_with(
            "https://www.baidu.com",
            timeout=20.0,
            raise_err=True,
        )

    @patch.object(db_browser, "Chromium")
    @patch.object(db_browser, "ChromiumOptions")
    def test_open_page_with_options_uses_profile_and_port(
        self,
        options_class: Mock,
        chromium_class: Mock,
    ) -> None:
        options = options_class.return_value
        page = MagicMock()
        chromium_class.return_value.new_tab.return_value = page
        profile_path = Path(r"H:\Chrome Data\User Data\Profile 2")

        result = db_browser.open_page_with_options(
            "https://example.com",
            r"C:\Chrome\chrome.exe",
            str(profile_path),
            "9333",
            "--disable-gpu --window-size=1280,900",
        )

        self.assertIs(result, page)
        options.set_browser_path.assert_called_once_with(r"C:\Chrome\chrome.exe")
        options.set_user_data_path.assert_called_once_with(
            str(profile_path.resolve().parent)
        )
        options.set_argument.assert_any_call("--profile-directory", "Profile 2")
        options.set_argument.assert_any_call("--disable-gpu")
        options.set_argument.assert_any_call("--window-size", "1280,900")
        options.set_local_port.assert_called_once_with(9333)
        chromium_class.assert_called_once_with(options)
        page.set.load_mode.normal.assert_called_once_with()
        page.get.assert_called_once_with(
            "https://example.com",
            timeout=20.0,
            raise_err=True,
        )

    @patch.object(db_browser, "Chromium")
    def test_get_page_uses_requested_port(self, chromium_class: Mock) -> None:
        page = object()
        chromium_class.return_value.get_tab.return_value = page

        result = db_browser.get_page("", "example.com", 9444)

        self.assertIs(result, page)
        chromium_class.assert_called_once_with("127.0.0.1:9444")
        chromium_class.return_value.get_tab.assert_called_once_with(
            title=None,
            url="example.com",
        )

    @patch.object(db_browser, "Chromium")
    def test_get_active_page_uses_default_browser(self, chromium_class: Mock) -> None:
        page = object()
        chromium_class.return_value.latest_tab = page

        result = db_browser.get_active_page()

        self.assertIs(result, page)
        chromium_class.assert_called_once_with()

    @patch.object(db_browser, "Chromium")
    def test_get_page_by_title_uses_default_browser(self, chromium_class: Mock) -> None:
        page = object()
        chromium_class.return_value.get_tab.return_value = page

        result = db_browser.get_page_by_title("百度一下")

        self.assertIs(result, page)
        chromium_class.assert_called_once_with()
        chromium_class.return_value.get_tab.assert_called_once_with(
            title="百度一下",
            url=None,
        )

    @patch.object(db_browser, "Chromium")
    def test_get_page_by_url_uses_default_browser(self, chromium_class: Mock) -> None:
        page = object()
        chromium_class.return_value.get_tab.return_value = page

        result = db_browser.get_page_by_url("baidu.com")

        self.assertIs(result, page)
        chromium_class.assert_called_once_with()
        chromium_class.return_value.get_tab.assert_called_once_with(
            title=None,
            url="baidu.com",
        )

    @patch.object(db_browser, "Chromium")
    def test_get_all_pages_uses_default_browser(self, chromium_class: Mock) -> None:
        pages = [object(), object()]
        chromium_class.return_value.get_tabs.return_value = pages

        result = db_browser.get_all_pages()

        self.assertEqual(result, pages)
        chromium_class.assert_called_once_with()

    def test_handle_javascript_dialog_combines_actions(self) -> None:
        page = MagicMock()
        page.handle_alert.return_value = "确定删除吗？"

        result = db_browser.handle_javascript_dialog(
            page,
            "accept",
            "",
            10,
        )

        self.assertEqual(result, "确定删除吗？")
        page.handle_alert.assert_called_once_with(
            accept=True,
            send=None,
            timeout=10.0,
        )

    def test_handle_javascript_dialog_timeout_is_not_ignored(self) -> None:
        page = MagicMock()
        page.handle_alert.return_value = False

        with self.assertRaisesRegex(TimeoutError, "对话框超时"):
            db_browser.handle_javascript_dialog(page, "get_text", "", 5)

    def test_load_page_supports_drissionpage_4114(self) -> None:
        page = MagicMock()

        with patch.object(db_browser, "DRISSIONPAGE_VERSION", "4.1.1.4"):
            db_browser._load_page(page, "https://example.com", 20.0)

        page.get.assert_called_once_with(
            "https://example.com",
            timeout=20.0,
            show_errmsg=True,
        )

    def test_load_page_4114_failure_is_not_silently_ignored(self) -> None:
        page = MagicMock()
        page.get.return_value = False

        with patch.object(db_browser, "DRISSIONPAGE_VERSION", "4.1.1.4"):
            with self.assertRaisesRegex(RuntimeError, "网页加载失败"):
                db_browser._load_page(page, "https://example.com", 20.0)

    def test_open_page_adds_https_to_plain_domain(self) -> None:
        self.assertEqual(
            db_browser._normalize_url("www.baidu.com"),
            "https://www.baidu.com",
        )
        self.assertEqual(
            db_browser._normalize_url("about:blank"),
            "about:blank",
        )

    def test_page_actions_use_drissionpage_api(self) -> None:
        page = MagicMock()
        page.wait.doc_loaded.return_value = True
        page.states.is_loading = False

        db_browser.navigate(page, "https://example.com/next")
        db_browser.go_back(page)
        db_browser.reload(page, True)
        loaded = db_browser.is_load_completed(page)

        page.get.assert_called_once_with(
            "https://example.com/next",
            timeout=20.0,
            raise_err=True,
        )
        page.back.assert_called_once_with()
        page.refresh.assert_called_once_with(ignore_cache=True)
        self.assertEqual(page.wait.doc_loaded.call_count, 2)
        self.assertTrue(loaded)

    def test_wait_load_completed_raises_timeout(self) -> None:
        page = MagicMock()
        page.wait.doc_loaded.return_value = False

        with self.assertRaisesRegex(TimeoutError, "12"):
            db_browser.wait_load_completed(page, 12)


class ElementTest(unittest.TestCase):
    def test_find_and_operate_element(self) -> None:
        page = MagicMock()
        element = MagicMock()
        page.return_value = element

        found = db_element.find_element(page, "#name", 6)
        db_element.input_text(page, element, "测试")
        db_element.click_element(page, element)

        self.assertIs(found, element)
        page.assert_called_once_with("#name", timeout=6.0)
        element.input.assert_called_once_with("测试", clear=True)
        element.click.assert_called_once_with()

    def test_css_xpath_and_wait_use_current_api(self) -> None:
        page = MagicMock()
        page.eles.return_value = [object(), object()]
        page.wait.ele_displayed.return_value = True

        items = db_element.find_all_by_css(page, ".item", 7)
        appeared = db_element.wait_appear(page, "#dialog", 8)

        self.assertEqual(len(items), 2)
        page.eles.assert_called_once_with("css:.item", timeout=7.0)
        page.wait.ele_displayed.assert_called_once_with(
            "#dialog",
            timeout=8.0,
            raise_err=False,
        )
        self.assertTrue(appeared)

    def test_element_content_and_mouse_actions_use_native_api(self) -> None:
        page = MagicMock()
        element = MagicMock()
        element.text = "商品名称"
        element.html = "<div>商品名称</div>"

        text = db_element.get_element_text(page, element)
        html = db_element.get_element_html(page, element)
        db_element.double_click_element(page, element)
        db_element.hover_element(page, element)

        self.assertEqual(text, "商品名称")
        self.assertEqual(html, "<div>商品名称</div>")
        element.click.multi.assert_called_once_with(2)
        element.hover.assert_called_once_with()

    def test_checkbox_supports_drissionpage_4114_and_42(self) -> None:
        page = MagicMock()
        element = MagicMock()

        with patch.object(db_element, "DRISSIONPAGE_VERSION", "4.1.1.4"):
            db_element.set_checkbox(page, element, False)
        element.check.assert_called_once_with(uncheck=True)

        element.reset_mock()
        with patch.object(db_element, "DRISSIONPAGE_VERSION", "4.2.0"):
            db_element.set_checkbox(page, element, True)
        element.check.assert_called_once_with(checked=True)

    def test_select_option_consolidates_text_value_and_index(self) -> None:
        page = MagicMock()
        element = MagicMock()
        element.select.by_text.return_value = True
        element.select.by_index.return_value = True

        by_text = db_element.select_option(page, element, "广东省", "text")
        by_index = db_element.select_option(page, element, "2", "index")

        self.assertTrue(by_text)
        self.assertTrue(by_index)
        element.select.by_text.assert_called_once_with("广东省")
        element.select.by_index.assert_called_once_with(2)


if __name__ == "__main__":
    unittest.main()
