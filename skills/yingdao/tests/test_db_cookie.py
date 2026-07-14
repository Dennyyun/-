import unittest
from unittest.mock import MagicMock, patch

from skills.yingdao import db_cookie


class CookieTest(unittest.TestCase):
    def test_get_cookies_filters_url_and_fields(self) -> None:
        page = MagicMock()
        page.cookies.return_value = [
            {
                "name": "sid",
                "value": "1",
                "domain": ".example.com",
                "path": "/",
                "secure": True,
                "session": True,
            },
            {
                "name": "other",
                "value": "2",
                "domain": ".invalid.com",
                "path": "/",
                "secure": False,
                "session": False,
            },
        ]

        result = db_cookie.get_cookies(
            page,
            "https://www.example.com/search",
            "sid",
            "",
            "",
            True,
            True,
        )

        self.assertEqual(result, [page.cookies.return_value[0]])
        page.cookies.assert_called_once_with(all_domains=True, all_info=True)

    def test_get_cookie_returns_empty_dict(self) -> None:
        page = MagicMock()
        page.cookies.return_value = []

        result = db_cookie.get_cookie(page, "https://example.com", "missing")

        self.assertEqual(result, {})

    def test_set_persistent_cookie_converts_expiry_seconds(self) -> None:
        page = MagicMock()

        with patch.object(db_cookie, "time", return_value=1000.0):
            db_cookie.set_cookie(
                page,
                "https://example.com",
                "sid",
                "secret",
                False,
                120,
                "",
                "",
                True,
                True,
            )

        page.set.cookies.assert_called_once_with(
            {
                "name": "sid",
                "value": "secret",
                "httpOnly": True,
                "secure": True,
                "url": "https://example.com",
                "expires": 1120.0,
            }
        )

    def test_remove_cookie_uses_drissionpage_setter(self) -> None:
        page = MagicMock()

        db_cookie.remove_cookie(
            page,
            "https://example.com",
            "sid",
            ".example.com",
            "/",
        )

        page.set.cookies.remove.assert_called_once_with(
            "sid",
            url="https://example.com",
            domain=".example.com",
            path="/",
        )


if __name__ == "__main__":
    unittest.main()
