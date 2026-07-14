import types
import unittest
from unittest.mock import MagicMock

from skills.yingdao import db_network


class _Page:
    def __init__(self, listener: MagicMock) -> None:
        self.listen = listener


class _LegacyListener:
    def __init__(self) -> None:
        self.targets: tuple[object, bool] | None = None

    def set_targets(self, targets: object, is_regex: bool) -> None:
        self.targets = (targets, is_regex)


class NetworkTest(unittest.TestCase):
    def test_start_uses_current_listener_setters(self) -> None:
        listener = MagicMock()
        page = _Page(listener)

        db_network.start_monitor_network(
            page,
            "https://example.com/api/*",
            True,
            "XHR|Fetch",
        )

        configured_url, is_regex = listener.set_urls.call_args.args
        self.assertIn("example", configured_url)
        self.assertTrue(is_regex)
        listener.set_method.all.assert_called_once_with()
        listener.set_res_type.XHR.assert_called_once_with(only=True)
        listener.set_res_type.Fetch.assert_called_once_with()
        listener.start.assert_called_once_with()

    def test_target_configuration_supports_drissionpage_42(self) -> None:
        listener = _LegacyListener()

        db_network._configure_targets(listener, "api", False)

        self.assertEqual(listener.targets, ("api", False))

    def test_stop_then_get_returns_plain_response(self) -> None:
        listener = MagicMock()
        listener.listening = True
        request = types.SimpleNamespace(
            headers={"content-type": "application/json"},
            postData={"page": 1},
            method="POST",
        )
        response = types.SimpleNamespace(
            headers={"content-type": "application/octet-stream"},
            body=b"binary",
            status=200,
        )
        packet = types.SimpleNamespace(
            request=request,
            response=response,
            resourceType="XHR",
            is_failed=False,
            url="https://example.com/api/items",
            method="POST",
        )
        listener.wait.return_value = [packet]
        page = _Page(listener)

        db_network.stop_monitor_network(page)
        listener.listening = False
        responses = db_network.get_responses(page, "*/api/*", True, "XHR")

        self.assertEqual(len(responses), 1)
        self.assertEqual(responses[0]["url"], "https://example.com/api/items")
        self.assertEqual(responses[0]["body"], "YmluYXJ5")
        self.assertTrue(responses[0]["base64Encoded"])
        self.assertEqual(responses[0]["requestBody"], {"page": 1})
        listener.stop.assert_called_once_with()

    def test_invalid_resource_type_is_rejected(self) -> None:
        listener = MagicMock()
        page = _Page(listener)

        with self.assertRaisesRegex(ValueError, "不支持的资源类型"):
            db_network.start_monitor_network(page, "", False, "Unknown")


if __name__ == "__main__":
    unittest.main()
