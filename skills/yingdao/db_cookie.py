from __future__ import annotations

from time import time
from typing import Any
from urllib.parse import urlparse

from DrissionPage import Chromium

DEFAULT_ADDRESS = "127.0.0.1:9222"


def _get_page(page: Any) -> Any:
    if page is not None:
        return page
    return Chromium(DEFAULT_ADDRESS).latest_tab


def _matches_url(cookie: dict[str, Any], url: str) -> bool:
    if not url:
        return True

    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    domain = str(cookie.get("domain", "")).lstrip(".").lower()
    if domain and host != domain and not host.endswith(f".{domain}"):
        return False

    cookie_path = str(cookie.get("path", "/")) or "/"
    request_path = parsed.path or "/"
    if not request_path.startswith(cookie_path):
        return False
    if (
        request_path != cookie_path
        and not cookie_path.endswith("/")
        and request_path[len(cookie_path) : len(cookie_path) + 1] != "/"
    ):
        return False
    return not cookie.get("secure", False) or parsed.scheme == "https"


def _get_cookies(
    page: Any,
    url: str,
    name: str,
    domain: str,
    path: str,
    secure: bool | None,
    session: bool | None,
) -> list[dict[str, Any]]:
    source_cookies = _get_page(page).cookies(all_domains=True, all_info=True)
    result: list[dict[str, Any]] = []
    for source in source_cookies:
        cookie = dict(source)
        if not _matches_url(cookie, url):
            continue
        if name and cookie.get("name") != name:
            continue
        if domain and cookie.get("domain") != domain:
            continue
        if path and cookie.get("path") != path:
            continue
        if secure is not None and bool(cookie.get("secure")) is not secure:
            continue
        if session is not None and bool(cookie.get("session")) is not session:
            continue
        result.append(cookie)
    return result


def _set_cookie(
    page: Any,
    url: str,
    name: str,
    value: str,
    session_cookie: bool,
    expires: object,
    domain: str,
    path: str,
    http_only: bool,
    secure: bool,
) -> None:
    if not name:
        raise ValueError("Cookie 名称不能为空")
    cookie: dict[str, Any] = {
        "name": name,
        "value": value,
        "httpOnly": bool(http_only),
        "secure": bool(secure),
    }
    if domain:
        cookie["domain"] = domain
    else:
        if not url:
            raise ValueError("domain 为空时 url 不能为空")
        cookie["url"] = url
    if path:
        cookie["path"] = path
    if not session_cookie:
        expiry_seconds = float(expires)
        if expiry_seconds <= 0:
            raise ValueError("持久 Cookie 的 expires 必须大于 0")
        cookie["expires"] = time() + expiry_seconds
    _get_page(page).set.cookies(cookie)


def get_cookies(page, url, name, domain, path, secure, session):
    """获取 Cookie 列表。"""
    return _get_cookies(page, url, name, domain, path, secure, session)


def get_cookie(page, url, name):
    """获取单个 Cookie。"""
    cookies = _get_cookies(page, url, name, "", "", None, None)
    return cookies[0] if cookies else {}


def set_cookie(
    page,
    url,
    name,
    value,
    session_cookie,
    expires,
    domain,
    path,
    http_only,
    secure,
):
    """设置 Cookie。"""
    _set_cookie(
        page,
        url,
        name,
        value,
        session_cookie,
        expires,
        domain,
        path,
        http_only,
        secure,
    )


def remove_cookie(page, url, name, domain, path):
    """删除 Cookie。"""
    if not name:
        raise ValueError("Cookie 名称不能为空")
    _get_page(page).set.cookies.remove(
        name,
        url=url or None,
        domain=domain or None,
        path=path or None,
    )
