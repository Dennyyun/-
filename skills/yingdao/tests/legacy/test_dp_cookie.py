import importlib.util
import sys
import types
import unittest
from pathlib import Path
from unittest.mock import MagicMock, Mock, patch


class DrissionPageCookieTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.chromium = Mock()
        drission_page = types.ModuleType("DrissionPage")
        drission_page.Chromium = cls.chromium
        sys.modules["DrissionPage"] = drission_page

        package = types.ModuleType("dp_cookie_modules")
        package.__path__ = []
        browser = types.ModuleType("dp_cookie_modules.dp_browser")
        browser.DEFAULT_ADDRESS = "127.0.0.1:9222"
        package.dp_browser = browser
        sys.modules["dp_cookie_modules"] = package
        sys.modules["dp_cookie_modules.dp_browser"] = browser

        path = Path(__file__).resolve().parents[1] / "dp_cookie.py"
        spec = importlib.util.spec_from_file_location(
            "dp_cookie_modules.dp_cookie", path
        )
        assert spec is not None
        assert spec.loader is not None
        cls.module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.module)

    def setUp(self) -> None:
        self.chromium.reset_mock()

    def test_get_cookies_filters_url_and_fields(self) -> None:
        page = MagicMock()
        page.cookies.return_value = [
            {
                "name": "sid",
                "value": "1",
                "domain": ".baidu.com",
                "path": "/",
                "secure": True,
                "session": True,
            },
            {
                "name": "other",
                "value": "2",
                "domain": ".example.com",
                "path": "/",
                "secure": False,
                "session": False,
            },
        ]

        result = self.module.get_cookies(
            page=page,
            url="https://www.baidu.com/search",
            name="sid",
            secure=True,
            session=True,
        )

        self.assertEqual(result, [page.cookies.return_value[0]])
        page.cookies.assert_called_once_with(all_domains=True, all_info=True)

    def test_get_cookie_returns_empty_dict_when_not_found(self) -> None:
        page = MagicMock()
        page.cookies.return_value = []

        result = self.module.get_cookie(
            page=page, url="https://www.baidu.com", name="missing"
        )

        self.assertEqual(result, {})

    def test_cookie_path_uses_url_path_boundary(self) -> None:
        cookie = {
            "name": "sid",
            "value": "1",
            "domain": ".baidu.com",
            "path": "/foo",
        }

        self.assertTrue(
            self.module._matches_url(cookie, "https://www.baidu.com/foo/bar")
        )
        self.assertFalse(
            self.module._matches_url(cookie, "https://www.baidu.com/foobar")
        )

    def test_set_persistent_cookie_converts_expiry_seconds(self) -> None:
        page = MagicMock()

        with patch.object(self.module, "time", return_value=1000.0):
            self.module.set_cookie(
                url="https://www.baidu.com",
                name="sid",
                value="secret",
                page=page,
                session_cookie=False,
                expires=120,
                http_only=True,
                secure=True,
            )

        page.set.cookies.assert_called_once_with(
            {
                "name": "sid",
                "value": "secret",
                "httpOnly": True,
                "secure": True,
                "url": "https://www.baidu.com",
                "expires": 1120.0,
            }
        )

    def test_remove_cookie_uses_drissionpage_cookie_setter(self) -> None:
        page = MagicMock()

        self.module.remove_cookie(
            url="https://www.baidu.com",
            name="sid",
            page=page,
            domain=".baidu.com",
            path="/",
        )

        page.set.cookies.remove.assert_called_once_with(
            "sid",
            url="https://www.baidu.com",
            domain=".baidu.com",
            path="/",
        )


if __name__ == "__main__":
    unittest.main()
