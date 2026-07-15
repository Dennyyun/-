from __future__ import annotations

import base64
import fnmatch
from collections.abc import Mapping
from threading import Lock
from typing import Any

RESOURCE_TYPES = frozenset(
    {
        "Document", "Stylesheet", "Image", "Media", "Font", "Script",
        "TextTrack", "XHR", "Fetch", "Prefetch", "EventSource", "WebSocket",
        "Manifest", "SignedExchange", "Ping", "CSPViolationReport", "Preflight",
        "Other",
    }
)
_TYPE_MAP = {item.casefold(): item for item in RESOURCE_TYPES}
_STOPPED: dict[int, list[dict[str, Any]]] = {}
_LOCK = Lock()


def _types(value: str) -> list[str]:
    if not isinstance(value, str):
        raise TypeError("resource_type 必须是字符串")
    values = [item.strip() for item in value.split("|") if item.strip()]
    if not values or any(item.casefold() == "all" for item in values):
        return []
    result: list[str] = []
    for item in values:
        normalized = _TYPE_MAP.get(item.casefold())
        if normalized is None:
            raise ValueError(f"不支持的资源类型：{item}")
        if normalized not in result:
            result.append(normalized)
    return result


def _target(url: str, wildcard: bool) -> tuple[str | bool, bool]:
    if not url:
        return True, False
    return (fnmatch.translate(url), True) if wildcard else (url, False)


def _configure(listener: Any, url: str, wildcard: bool, types: list[str]) -> None:
    target, is_regex = _target(url, wildcard)
    if hasattr(listener, "set_targets"):
        listener.set_targets(target, is_regex, method=("GET", "POST"), res_type=types or True)
        return
    if hasattr(listener, "set_urls"):
        listener.set_urls(target, is_regex)
        listener.set_method.all()
        if not types:
            listener.set_res_type.all()
        else:
            getattr(listener.set_res_type, types[0])(only=True)
            for item in types[1:]:
                getattr(listener.set_res_type, item)()
        return
    raise RuntimeError("当前 DrissionPage 不支持网络监听配置")


def _drain(listener: Any) -> list[Any]:
    packets: list[Any] = []
    while True:
        batch = listener.wait(count=1000, timeout=0.02, fit_count=False, raise_err=False)
        if batch in (False, None):
            break
        current = list(batch) if isinstance(batch, (list, tuple)) else [batch]
        packets.extend(current)
        if len(current) < 1000:
            break
    return packets


def _plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_plain(item) for item in value]
    return str(value)


def _headers(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, Mapping):
        return {str(key): _plain(item) for key, item in value.items()}
    return dict(value)


def _packet(packet: Any) -> dict[str, Any]:
    request = getattr(packet, "request", None)
    response = None if getattr(packet, "is_failed", False) else getattr(packet, "response", None)
    resource_type = getattr(packet, "resourceType", None) or getattr(packet, "type", "Other")
    body = getattr(response, "body", None) if response is not None else None
    if body is None and resource_type in {"WebSocket", "EventSource"}:
        body = getattr(packet, "data", None)
    return {
        "url": getattr(packet, "url", None),
        "type": resource_type,
        "headers": _headers(getattr(response, "headers", None)),
        "body": _plain(body),
        "base64Encoded": isinstance(body, bytes),
        "status": getattr(response, "status", None),
        "requestHeaders": _headers(getattr(request, "headers", None)),
        "requestBody": _plain(getattr(request, "postData", None)),
        "method": getattr(packet, "method", None) or getattr(request, "method", None),
    }


def _url_matches(value: str, pattern: str, wildcard: bool) -> bool:
    if not pattern:
        return True
    return fnmatch.fnmatchcase(value, pattern) if wildcard else pattern in value


def start_monitor_network(page, url: str, use_wildcard: bool, resource_type: str):
    """开始监听网页网络请求。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params use_wildcard：是否使用通配符匹配。
    @params resource_type：网络资源类型。
    """
    """对应 WebBrowser.start_monitor_network。"""
    from .db_browser import _resolve_page

    page = _resolve_page(page)
    if not isinstance(url, str) or not isinstance(use_wildcard, bool):
        raise TypeError("url 必须是字符串，use_wildcard 必须是布尔值")
    _configure(page.listen, url, use_wildcard, _types(resource_type))
    with _LOCK:
        _STOPPED.pop(id(page), None)
    page.listen.start()


def stop_monitor_network(page):
    """停止网络监听。

    @params page：DrissionPage 页面对象。
    """
    """停止监听并保留尚未读取的数据包。"""
    from .db_browser import _resolve_page

    page = _resolve_page(page)
    packets = _drain(page.listen) if page.listen.listening else []
    responses = [_packet(packet) for packet in packets]
    page.listen.stop()
    with _LOCK:
        _STOPPED[id(page)] = responses


def get_responses(page, url: str, use_wildcard: bool, resource_type: str):
    """获取网络监听结果。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params use_wildcard：是否使用通配符匹配。
    @params resource_type：网络资源类型。
    """
    """获取并清空已捕获的响应。"""
    from .db_browser import _resolve_page

    page = _resolve_page(page)
    if not isinstance(url, str) or not isinstance(use_wildcard, bool):
        raise TypeError("url 必须是字符串，use_wildcard 必须是布尔值")
    wanted = set(_types(resource_type))
    with _LOCK:
        responses = list(_STOPPED.pop(id(page), []))
    if page.listen.listening:
        responses.extend(_packet(packet) for packet in _drain(page.listen))
    return [
        item for item in responses
        if _url_matches(str(item.get("url") or ""), url, use_wildcard)
        and (not wanted or item.get("type") in wanted)
    ]
