from __future__ import annotations

import base64
import fnmatch
from collections.abc import Mapping
from threading import Lock
from typing import Any
from weakref import WeakKeyDictionary

RESOURCE_TYPES = frozenset(
    {
        "Document",
        "Stylesheet",
        "Image",
        "Media",
        "Font",
        "Script",
        "TextTrack",
        "XHR",
        "Fetch",
        "Prefetch",
        "EventSource",
        "WebSocket",
        "Manifest",
        "SignedExchange",
        "Ping",
        "CSPViolationReport",
        "Preflight",
        "Other",
    }
)
_RESOURCE_TYPE_MAP = {item.casefold(): item for item in RESOURCE_TYPES}
_STOPPED_RESPONSES: WeakKeyDictionary[Any, list[dict[str, Any]]] = WeakKeyDictionary()
_STOPPED_RESPONSES_LOCK = Lock()
_DRAIN_BATCH_SIZE = 1000
_DRAIN_TIMEOUT = 0.02


def _parse_resource_types(resource_type: str) -> list[str]:
    if not isinstance(resource_type, str):
        raise TypeError("resource_type 必须是字符串")
    names = [item.strip() for item in resource_type.split("|") if item.strip()]
    if not names or any(item.casefold() == "all" for item in names):
        return []

    result: list[str] = []
    for name in names:
        normalized = _RESOURCE_TYPE_MAP.get(name.casefold())
        if normalized is None:
            supported = "、".join(sorted(RESOURCE_TYPES))
            raise ValueError(f"不支持的资源类型：{name}；可用类型：All、{supported}")
        if normalized not in result:
            result.append(normalized)
    return result


def _configure_targets(listener: Any, url: str, use_wildcard: bool) -> None:
    target: str | bool = fnmatch.translate(url) if url and use_wildcard else url or True
    is_regex = bool(url and use_wildcard)
    if hasattr(listener, "set_urls"):
        listener.set_urls(target, is_regex)
        return
    if hasattr(listener, "set_targets"):
        listener.set_targets(target, is_regex)
        return
    raise RuntimeError("当前 DrissionPage 不支持 4.2+ 网络监听目标配置")


def _configure_filters(listener: Any, resource_types: list[str]) -> None:
    listener.set_method.all()
    resource_setter = listener.set_res_type
    if not resource_types:
        resource_setter.all()
        return
    getattr(resource_setter, resource_types[0])(only=True)
    for name in resource_types[1:]:
        getattr(resource_setter, name)()


def _start_monitor_network(
    page: Any,
    url: str,
    use_wildcard: bool,
    resource_type: str,
) -> None:
    if not isinstance(url, str):
        raise TypeError("url 必须是字符串")
    if not isinstance(use_wildcard, bool):
        raise TypeError("use_wildcard 必须是布尔值")
    listener = page.listen
    _configure_targets(listener, url, use_wildcard)
    _configure_filters(listener, _parse_resource_types(resource_type))
    with _STOPPED_RESPONSES_LOCK:
        _STOPPED_RESPONSES.pop(page, None)
    listener.start()


def _drain_packets(listener: Any) -> list[Any]:
    packets: list[Any] = []
    while True:
        batch = listener.wait(
            count=_DRAIN_BATCH_SIZE,
            timeout=_DRAIN_TIMEOUT,
            fit_count=False,
            raise_err=False,
        )
        if batch is False or batch is None:
            break
        current = list(batch) if isinstance(batch, (list, tuple)) else [batch]
        packets.extend(current)
        if len(current) < _DRAIN_BATCH_SIZE:
            break
    return packets


def _to_plain(value: Any) -> Any:
    if value is None or isinstance(value, (str, int, float, bool)):
        return value
    if isinstance(value, bytes):
        return base64.b64encode(value).decode("ascii")
    if isinstance(value, Mapping):
        return {str(key): _to_plain(item) for key, item in value.items()}
    if isinstance(value, (list, tuple, set)):
        return [_to_plain(item) for item in value]
    return str(value)


def _headers_to_dict(value: Any) -> dict[str, Any]:
    if value is None:
        return {}
    if isinstance(value, Mapping):
        return {str(key): _to_plain(item) for key, item in value.items()}
    return dict(value)


def _serialize_packet(packet: Any) -> dict[str, Any]:
    request = getattr(packet, "request", None)
    response = (
        None
        if getattr(packet, "is_failed", False)
        else getattr(packet, "response", None)
    )
    resource_type = getattr(packet, "resourceType", None) or getattr(
        packet, "type", "Other"
    )
    body = getattr(response, "body", None) if response is not None else None
    if body is None and resource_type in {"WebSocket", "EventSource"}:
        body = getattr(packet, "data", None)
    return {
        "url": getattr(packet, "url", None),
        "type": resource_type,
        "headers": _headers_to_dict(getattr(response, "headers", None)),
        "body": _to_plain(body),
        "base64Encoded": isinstance(body, bytes),
        "status": getattr(response, "status", None),
        "requestHeaders": _headers_to_dict(getattr(request, "headers", None)),
        "requestBody": _to_plain(getattr(request, "postData", None)),
        "method": getattr(packet, "method", None) or getattr(request, "method", None),
    }


def _stop_monitor_network(page: Any) -> None:
    listener = page.listen
    packets = _drain_packets(listener) if listener.listening else []
    responses = [_serialize_packet(packet) for packet in packets]
    listener.stop()
    with _STOPPED_RESPONSES_LOCK:
        _STOPPED_RESPONSES[page] = responses


def _matches_url(value: str, pattern: str, use_wildcard: bool) -> bool:
    if not pattern:
        return True
    return fnmatch.fnmatchcase(value, pattern) if use_wildcard else pattern in value


def _get_responses(
    page: Any,
    url: str,
    use_wildcard: bool,
    resource_type: str,
) -> list[dict[str, Any]]:
    if not isinstance(url, str):
        raise TypeError("url 必须是字符串")
    if not isinstance(use_wildcard, bool):
        raise TypeError("use_wildcard 必须是布尔值")
    resource_types = set(_parse_resource_types(resource_type))
    with _STOPPED_RESPONSES_LOCK:
        responses = list(_STOPPED_RESPONSES.pop(page, []))
    if page.listen.listening:
        responses.extend(
            _serialize_packet(packet) for packet in _drain_packets(page.listen)
        )
    return [
        item
        for item in responses
        if _matches_url(str(item.get("url") or ""), url, use_wildcard)
        and (not resource_types or item.get("type") in resource_types)
    ]


def start_monitor_network(page, url, use_wildcard, resource_type):
    """开始监听网络请求。"""
    _start_monitor_network(page, url, use_wildcard, resource_type)


def stop_monitor_network(page):
    """停止监听网络请求。"""
    _stop_monitor_network(page)


def get_responses(page, url, use_wildcard, resource_type):
    """获取网络响应。"""
    return _get_responses(page, url, use_wildcard, resource_type)
