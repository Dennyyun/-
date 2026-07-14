from __future__ import annotations

from time import time
from typing import Any
from urllib.parse import urlparse

from DrissionPage import Chromium

from .dp_browser import DEFAULT_ADDRESS


def _get_page(page: Any, address: str) -> Any:
    """获取调用方传入的网页或指定浏览器的最新网页。"""
    if page is not None:
        return page
    return Chromium(address).latest_tab


def _matches_url(cookie: dict[str, Any], url: str) -> bool:
    """判断 Cookie 是否适用于指定 URL。"""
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


def get_cookies(
    page: Any = None,
    address: str = DEFAULT_ADDRESS,
    url: str = "",
    name: str = "",
    domain: str = "",
    path: str = "",
    secure: bool | None = None,
    session: bool | None = None,
) -> list[dict[str, Any]]:
    """获取并筛选浏览器 Cookie，返回影刀可继续处理的普通字典列表。"""
    target_page = _get_page(page, address)
    cookies = target_page.cookies(all_domains=True, all_info=True)
    result: list[dict[str, Any]] = []

    for source in cookies:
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


def get_cookie(
    page: Any = None,
    address: str = DEFAULT_ADDRESS,
    url: str = "",
    name: str = "",
) -> dict[str, Any]:
    """获取第一个符合条件的 Cookie，未找到时返回空字典。"""
    cookies = get_cookies(page=page, address=address, url=url, name=name)
    return cookies[0] if cookies else {}


def set_cookie(
    url: str,
    name: str = "",
    value: str = "",
    page: Any = None,
    address: str = DEFAULT_ADDRESS,
    session_cookie: bool = True,
    expires: float = 100.0,
    domain: str = "",
    path: str = "",
    http_only: bool = False,
    secure: bool = False,
) -> None:
    """设置会话 Cookie 或按指定秒数过期的持久 Cookie。"""
    target_page = _get_page(page, address)
    cookie: dict[str, Any] = {
        "name": name,
        "value": value,
        "httpOnly": http_only,
        "secure": secure,
    }

    if domain:
        cookie["domain"] = domain
    else:
        cookie["url"] = url
    if path:
        cookie["path"] = path
    if not session_cookie:
        if expires <= 0:
            raise ValueError("持久 Cookie 的 expires 必须大于 0")
        cookie["expires"] = time() + float(expires)

    target_page.set.cookies(cookie)


def remove_cookie(
    url: str,
    name: str,
    page: Any = None,
    address: str = DEFAULT_ADDRESS,
    domain: str = "",
    path: str = "",
) -> None:
    """删除指定 Cookie。"""
    target_page = _get_page(page, address)
    target_page.set.cookies.remove(
        name,
        url=url or None,
        domain=domain or None,
        path=path or None,
    )
