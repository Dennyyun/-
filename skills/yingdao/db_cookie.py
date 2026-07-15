from __future__ import annotations

from time import time
from typing import Any
from urllib.parse import urlparse

from DrissionPage import Chromium

DEFAULT_ADDRESS = "127.0.0.1:9222"


def _validate_mode(mode: object) -> None:
    if str(mode or "cef").strip().lower() not in {
        "auto",
        "cef",
        "chrome",
        "edge",
        "360se",
        "chromium",
    }:
        raise NotImplementedError("DrissionPage 仅支持 Chromium 内核浏览器")


def _page(page: Any = None) -> Any:
    if page is None:
        return Chromium(DEFAULT_ADDRESS).latest_tab
    from .db_browser import _resolve_page

    return _resolve_page(page)


def _matches_url(cookie: dict[str, Any], url: str) -> bool:
    if not url:
        return True
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    domain = str(cookie.get("domain", "")).lstrip(".").lower()
    if domain and host != domain and not host.endswith(f".{domain}"):
        return False
    request_path = parsed.path or "/"
    cookie_path = str(cookie.get("path", "/")) or "/"
    if not request_path.startswith(cookie_path):
        return False
    return not bool(cookie.get("secure")) or parsed.scheme == "https"


def _is_session(cookie: dict[str, Any]) -> bool:
    if "session" in cookie:
        return bool(cookie["session"])
    return not any(key in cookie for key in ("expires", "expiry", "expirationDate"))


def _filter(
    page: Any,
    url: str,
    name: str,
    domain: str,
    path: str,
    partition_key: str,
    secure: bool | None,
    session: bool | None,
) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = []
    for source in _page(page).cookies(all_domains=True, all_info=True):
        cookie = dict(source)
        if not _matches_url(cookie, url):
            continue
        if name and cookie.get("name") != name:
            continue
        if domain and cookie.get("domain") != domain:
            continue
        if path and cookie.get("path") != path:
            continue
        actual_partition = cookie.get("partitionKey") or cookie.get("partition_key")
        if partition_key and actual_partition != partition_key:
            continue
        if secure is not None and bool(cookie.get("secure")) is not secure:
            continue
        if session is not None and _is_session(cookie) is not session:
            continue
        result.append(cookie)
    return result


def _set(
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
        "name": str(name),
        "value": "" if value is None else str(value),
        "httpOnly": bool(http_only),
        "secure": bool(secure),
    }
    if domain:
        cookie["domain"] = domain
    elif url:
        cookie["url"] = url
    else:
        raise ValueError("domain 为空时 url 不能为空")
    if path:
        cookie["path"] = path
    if not session_cookie:
        seconds = float(expires)
        if seconds <= 0:
            raise ValueError("持久 Cookie 的 expires 必须大于 0")
        cookie["expires"] = time() + seconds
    _page(page).set.cookies(cookie)


def get_cookies(url: str, mode: str, name: str, domain: str, path: str, secure: bool, session: bool):
    """从单个 cookie store 中获取与给定信息匹配的所有 cookie 集合 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'360se'` 360 安全浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params url：根据是否与给定的 URL比如 'https://www.winrobot360.com'匹配, 筛选浏览器cookie(url为必填项)
    @params mode：浏览器类型
    @params name：根据是否与给定的 name匹配, 筛选cookie(值为空则忽略 name筛选条件)
    @params domain：根据是否完全与给定的 domain比如 '.winrobot360.com'匹配, 或是否是其的子域名, 筛选cookie(浏览器类型为IE或值为空则忽略 domain筛选条件)
    @params path：根据是否与给定的path比如 '/', 筛选cookie(浏览器类型为IE或值为空则忽略 path筛选条件)
    @params secure：不传为 None 则忽略，不根据是否 secure 过滤 Cookie 集合, True 则获取 secure Cookie 集合, False 则获取非 secure Cookie 集合(浏览器类型为IE则忽略该设置)
    @params session：不传为 None 则忽略，不根据是否为会话 Cookie 过滤 Cookie 集合，True 则获取会话 Cookie 集合, False 则获取永久性 Cookie 集合(浏览器类型为IE则忽略该设置)
    """
    """对应 xbot.web.get_cookies。"""
    _validate_mode(mode)
    return _filter(None, url or "", name or "", domain or "", path or "", "", secure, session)


def get_cookies_v2(mode: str, name: str, url: str, domain: str, path: str, partition_key: str, secure: bool, session: bool):
    """从单个 cookie store 中获取与给定信息匹配的所有 cookie 集合，支持筛选具有 partitionKey 的 cookie *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'360se'` 360 安全浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params mode：浏览器类型
    @params name：根据给定的 name 筛选cookie, 值为空则忽略 name 筛选条件
    @params url：根据给定的 URL 比如 'https://www.winrobot360.com' 筛选cookie, 值为空则忽略 url筛选条件(IE 不能为空)
    @params domain：根据给定的 domain 比如 '.winrobot360.com'匹配, 或是否是其的子域名, 筛选cookie, 浏览器类型为IE或值为空则忽略 domain 筛选条件
    @params path：根据给定的 path 比如 '/', 筛选cookie, 浏览器类型为IE或值为空则忽略 path 筛选条件
    @params partition_key：根据给定的 partition key 比如 'https://taobao.com', 筛选cookie, 浏览器类型为IE或cef或者值为空则忽略 partition key 筛选条件
    @params secure：不传为 None 则忽略，不根据是否 secure 过滤 Cookie 集合, True 则获取 secure Cookie 集合, False 则获取非 secure Cookie 集合, 浏览器类型为IE则忽略该参数
    @params session：不传为 None 则忽略，不根据是否为会话 Cookie 过滤 Cookie 集合，True 则获取会话 Cookie 集合, False 则获取永久性 Cookie 集合, 浏览器类型为IE则忽略该参数
    """
    """对应 xbot.web.get_cookies_v2。"""
    _validate_mode(mode)
    return _filter(
        None,
        url or "",
        name or "",
        domain or "",
        path or "",
        partition_key or "",
        secure,
        session,
    )


def get_cookie(url: str, mode: str, name: str):
    """获取特定cookie信息 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params url：根据是否与给定的 URL比如 'https://www.winrobot360.com'匹配, 筛选浏览器cookie(url为必填项)
    @params mode：浏览器类型
    @params name：根据是否与给定的 name匹配, 筛选cookie(值为空则忽略 name筛选条件)
    """
    """对应 xbot.web.get_cookie。"""
    cookies = get_cookies(url, mode, name, "", "", None, None)
    return cookies[0] if cookies else {}


def set_cookie(url: str, mode: str, name: str, value: str, sessionCookie: bool, expires: str, domain: str, path: str, httpOnly: bool, secure: bool):
    """根据指定的 cookie 数据设置 cookie，若存在等效 cookie 则覆盖 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params url：cookie url，与 cookie 设置相关联的 url，该值影响创建 cookie 的默认 domain 和 path 值
    @params mode：浏览器类型
    @params name：cookie name, 忽略则为空
    @params value：cookie value，忽略则为空
    @params sessionCookie：默认为 True，设置为会话 cookie，浏览器关闭后失效。False 则设置为持久化 cookie，需要指定 cookie 有效期
    @params expires：持久化 cookie 需要设置有效期（cookie 生效到失效的时间间隔，单位为秒），默认 100s
    @params domain：cookie domain，默认为 url 的 domain 部分。忽略这该 cookie 为 host-only cookie
    @params path：cookie path，默认为 url 的 path 部分，忽略则为空
    @params httpOnly：设置该 cookie 是否被标记为 HttpOnly，默认为 False
    @params secure：设置该 cookie 是否被标记为 Secure，默认为 False
    """
    """对应 xbot.web.set_cookie。"""
    _validate_mode(mode)
    _set(None, url, name, value, bool(sessionCookie), expires, domain or "", path or "", bool(httpOnly), bool(secure))


def remove_cookie(url: str, name: str, mode: str):
    """移除通过 cookie url、 cookie name 指定的 cookie *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params url：cookie url，将被移除的 cookie url
    @params name：cookie name, 将被移除的 cookie 名称
    @params mode：浏览器类型
    """
    """对应 xbot.web.remove_cookie。"""
    _validate_mode(mode)
    if not name:
        raise ValueError("Cookie 名称不能为空")
    _page().set.cookies.remove(name, url=url or None)


def get_page_cookies(page, url: str, name: str, domain: str, path: str, secure: bool, session: bool):
    """在指定页面上下文获取符合条件的 Cookie 集合。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params name：Cookie 名称。
    @params domain：Cookie 域名。
    @params path：Cookie 路径。
    @params secure：是否筛选 Secure Cookie。
    @params session：是否筛选会话 Cookie。
    """
    return _filter(page, url or "", name or "", domain or "", path or "", "", secure, session)


def get_page_cookie(page, url: str, name: str):
    """在指定页面上下文获取符合条件的单个 Cookie。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params name：Cookie 名称。
    """
    cookies = _filter(page, url or "", name or "", "", "", "", None, None)
    return cookies[0] if cookies else {}


def set_page_cookie(page, url: str, name: str, value: str, session_cookie: str, expires: str, domain: str, path: str, http_only: str, secure: bool):
    """在指定页面上下文设置或覆盖 Cookie。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params name：Cookie 名称。
    @params value：Cookie 值。
    @params session_cookie：是否设置为会话 Cookie。
    @params expires：持久 Cookie 有效期，单位为秒。
    @params domain：Cookie 域名。
    @params path：Cookie 路径。
    @params http_only：是否设置 HttpOnly 属性。
    @params secure：是否设置 Secure 属性。
    """
    _set(page, url, name, value, bool(session_cookie), expires, domain or "", path or "", bool(http_only), bool(secure))


def remove_page_cookie(page, url: str, name: str, domain: str, path: str):
    """在指定页面上下文移除指定 Cookie。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params name：Cookie 名称。
    @params domain：Cookie 域名。
    @params path：Cookie 路径。
    """
    if not name:
        raise ValueError("Cookie 名称不能为空")
    _page(page).set.cookies.remove(
        name,
        url=url or None,
        domain=domain or None,
        path=path or None,
    )
