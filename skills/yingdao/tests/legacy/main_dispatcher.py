import logging
from collections.abc import MutableMapping, Sequence
from typing import Any

from . import dp_browser, dp_cookie, dp_element, dp_file, dp_network

logger = logging.getLogger(__name__)

DEFAULT_ADDRESS = "127.0.0.1:9222"
DEFAULT_TIMEOUT = 10.0
SUPPORTED_OPERATIONS = frozenset(
    {
        "activate",
        "close",
        "download",
        "download_url",
        "dowload_url",
        "execute_javascript",
        "find",
        "find_all",
        "find_all_by_css",
        "find_all_by_xpath",
        "find_by_css",
        "find_by_xpath",
        "get_all_attributes",
        "get_attribute",
        "get_cookie",
        "get_cookies",
        "get_html",
        "open_page",
        "get_page",
        "get_responses",
        "get_text",
        "get_title",
        "get_url",
        "get_value",
        "go_back",
        "go_forward",
        "input_text",
        "input_password",
        "is_load_completed",
        "is_checked",
        "is_displayed",
        "is_element_displayed",
        "is_enabled",
        "click_element",
        "wait_element",
        "navigate",
        "reload",
        "remove_cookie",
        "scroll_to",
        "set_cookie",
        "start_monitor_network",
        "stop_load",
        "stop_monitor_network",
        "upload",
        "wait_appear",
        "wait_disappear",
        "wait_load_completed",
    }
)


def _get_required_text(args: MutableMapping[str, Any], name: str) -> str:
    """读取必填文本参数。"""
    value = args.get(name)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"参数 {name} 必须是非空字符串")
    return value


def _get_optional_text(
    args: MutableMapping[str, Any], name: str, default: str = ""
) -> str:
    """读取可选文本参数。"""
    value = args.get(name, default)
    if not isinstance(value, str):
        raise TypeError(f"参数 {name} 必须是字符串")
    return value


def _get_nullable_text(
    args: MutableMapping[str, Any], name: str, default: str = ""
) -> str:
    """读取允许为 None 的可选文本参数。"""
    value = args.get(name, default)
    if value is None:
        return default
    if not isinstance(value, str):
        raise TypeError(f"参数 {name} 必须是字符串或 None")
    return value


def _get_timeout(
    args: MutableMapping[str, Any], default: float = DEFAULT_TIMEOUT
) -> float:
    """读取并校验超时时间。"""
    value = args.get("timeout", default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError("参数 timeout 必须是数字")
    timeout = float(value)
    if timeout <= 0:
        raise ValueError("参数 timeout 必须大于 0")
    return timeout


def _get_positive_number(
    args: MutableMapping[str, Any], name: str, default: float
) -> float:
    """读取大于零的数字参数。"""
    value = args.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"参数 {name} 必须是数字")
    number = float(value)
    if number <= 0:
        raise ValueError(f"参数 {name} 必须大于 0")
    return number


def _get_number(
    args: MutableMapping[str, Any], name: str, default: float = 0.0
) -> float:
    """读取数字参数。"""
    value = args.get(name, default)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TypeError(f"参数 {name} 必须是数字")
    return float(value)


def _get_bool(args: MutableMapping[str, Any], name: str, default: bool = False) -> bool:
    """读取布尔参数。"""
    value = args.get(name, default)
    if not isinstance(value, bool):
        raise TypeError(f"参数 {name} 必须是布尔值")
    return value


def _get_optional_bool(args: MutableMapping[str, Any], name: str) -> bool | None:
    """读取允许为空的布尔参数。"""
    value = args.get(name)
    if value is not None and not isinstance(value, bool):
        raise TypeError(f"参数 {name} 必须是布尔值或 None")
    return value


def _get_page(args: MutableMapping[str, Any]) -> Any:
    """读取必填网页对象。"""
    page = args.get("page")
    if page is None:
        raise ValueError("参数 page 不能为空")
    return page


def _get_file_names(args: MutableMapping[str, Any]) -> str | list[str]:
    """读取上传文件路径或路径列表。"""
    value = args.get("file_names")
    if isinstance(value, str):
        return value
    if isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
        return list(value)
    raise TypeError("参数 file_names 必须是字符串或字符串列表")


def _get_locator(args: MutableMapping[str, Any]) -> str:
    """兼容读取 locator 或 xpath 定位参数。"""
    if "locator" in args:
        return _get_optional_text(args, "locator")
    if "selector" in args:
        return _get_optional_text(args, "selector")
    return _get_optional_text(args, "xpath")


def _get_wait_target(
    args: MutableMapping[str, Any], locator: str, dp_ele: Any
) -> tuple[str, Any]:
    """兼容影刀 selector_or_element 等待参数。"""
    target = args.get("selector_or_element")
    if target is None:
        return locator, dp_ele
    if isinstance(target, str):
        return target, dp_ele
    return locator, target if dp_ele is None else dp_ele


def _run_operation(args: MutableMapping[str, Any], operation: str) -> None:
    """执行指定的 DrissionPage 网页操作并写回影刀流程参数。"""
    address = _get_optional_text(args, "address", DEFAULT_ADDRESS)

    if operation == "open_page":
        args["page"] = dp_browser.open_page(
            url=_get_required_text(args, "url"),
            address=address,
            load_timeout=_get_positive_number(args, "load_timeout", 20.0),
        )
        return

    if operation == "get_page":
        args["page"] = dp_browser.get_page(
            title=_get_optional_text(args, "title"),
            url=_get_optional_text(args, "url"),
            address=address,
        )
        return

    if operation == "get_cookies":
        args["cookies"] = dp_cookie.get_cookies(
            page=args.get("page"),
            address=address,
            url=_get_optional_text(args, "url"),
            name=_get_optional_text(args, "name"),
            domain=_get_optional_text(args, "domain"),
            path=_get_optional_text(args, "path"),
            secure=_get_optional_bool(args, "secure"),
            session=_get_optional_bool(args, "session"),
        )
        return

    if operation == "get_cookie":
        args["cookie"] = dp_cookie.get_cookie(
            page=args.get("page"),
            address=address,
            url=_get_required_text(args, "url"),
            name=_get_optional_text(args, "name"),
        )
        return

    if operation == "set_cookie":
        dp_cookie.set_cookie(
            url=_get_required_text(args, "url"),
            name=_get_optional_text(args, "name"),
            value=_get_optional_text(args, "value"),
            page=args.get("page"),
            address=address,
            session_cookie=_get_bool(args, "session_cookie", True),
            expires=_get_number(args, "expires", 100.0),
            domain=_get_optional_text(args, "domain"),
            path=_get_optional_text(args, "path"),
            http_only=_get_bool(args, "http_only"),
            secure=_get_bool(args, "secure"),
        )
        args["success"] = True
        return

    if operation == "remove_cookie":
        dp_cookie.remove_cookie(
            url=_get_required_text(args, "url"),
            name=_get_required_text(args, "name"),
            page=args.get("page"),
            address=address,
            domain=_get_optional_text(args, "domain"),
            path=_get_optional_text(args, "path"),
        )
        args["success"] = True
        return

    page = _get_page(args)
    if operation == "start_monitor_network":
        dp_network.start_monitor_network(
            page,
            url=_get_optional_text(args, "url"),
            use_wildcard=_get_bool(args, "use_wildcard"),
            resource_type=_get_optional_text(args, "resource_type", "All"),
        )
        args["success"] = True
        return

    if operation == "stop_monitor_network":
        dp_network.stop_monitor_network(page)
        args["success"] = True
        return

    if operation == "get_responses":
        args["responses"] = dp_network.get_responses(
            page,
            url=_get_optional_text(args, "url"),
            use_wildcard=_get_bool(args, "use_wildcard"),
            resource_type=_get_optional_text(args, "resource_type", "All"),
        )
        return

    if operation in {"download_url", "dowload_url"}:
        args["file_path"] = dp_file.download_url(
            page,
            url=_get_required_text(args, "url"),
            file_folder=_get_required_text(args, "file_folder"),
            file_name=_get_nullable_text(args, "file_name"),
            overwrite=_get_bool(args, "overwrite", True),
            wait_complete=_get_bool(args, "wait_complete"),
            wait_complete_timeout=_get_positive_number(
                args, "wait_complete_timeout", 60.0
            ),
        )
        return

    if operation == "navigate":
        dp_browser.navigate(
            page,
            _get_required_text(args, "url"),
            _get_positive_number(args, "load_timeout", 20.0),
        )
        args["success"] = True
        return

    if operation == "get_url":
        args["url"] = dp_browser.get_url(page)
        return

    if operation == "get_title":
        args["title"] = dp_browser.get_title(page)
        return

    if operation == "get_text":
        args["text"] = dp_browser.get_text(page)
        return

    if operation == "get_html":
        args["html"] = dp_browser.get_html(page)
        return

    if operation == "activate":
        dp_browser.activate(page)
        args["success"] = True
        return

    if operation == "go_back":
        dp_browser.go_back(page, _get_positive_number(args, "load_timeout", 20.0))
        args["success"] = True
        return

    if operation == "go_forward":
        dp_browser.go_forward(page, _get_positive_number(args, "load_timeout", 20.0))
        args["success"] = True
        return

    if operation == "reload":
        dp_browser.reload(
            page,
            ignore_cache=_get_bool(args, "ignore_cache"),
            load_timeout=_get_positive_number(args, "load_timeout", 20.0),
        )
        args["success"] = True
        return

    if operation == "stop_load":
        dp_browser.stop_load(page)
        args["success"] = True
        return

    if operation == "is_load_completed":
        args["loaded"] = dp_browser.is_load_completed(page)
        return

    if operation == "wait_load_completed":
        dp_browser.wait_load_completed(
            page, _get_positive_number(args, "timeout", 20.0)
        )
        args["success"] = True
        return

    if operation == "close":
        dp_browser.close(page)
        args["success"] = True
        return

    if operation == "execute_javascript":
        args["result"] = dp_browser.execute_javascript(
            page,
            code=_get_required_text(args, "code"),
            argument=args.get("argument"),
            execution_world=_get_optional_text(args, "execution_world", "ISOLATED"),
        )
        return

    if operation == "scroll_to":
        dp_browser.scroll_to(
            page,
            location=_get_optional_text(args, "location", "bottom"),
            behavior=_get_optional_text(args, "behavior", "smooth"),
            top=_get_number(args, "top"),
            left=_get_number(args, "left"),
        )
        args["success"] = True
        return

    locator = _get_locator(args)
    web_ele = args.get("web_ele")
    dp_ele = args.get("dp_ele")
    default_timeout = 10.0
    if operation in {"wait_appear", "wait_disappear"}:
        default_timeout = 20.0
    elif (
        operation
        in {
            "find",
            "find_all",
            "find_all_by_css",
            "find_all_by_xpath",
            "find_by_css",
            "find_by_xpath",
        }
        and dp_ele is None
        and web_ele is None
    ):
        default_timeout = 20.0
    timeout = _get_timeout(args, default_timeout)

    if operation == "find":
        args["element"] = dp_element.find_element(
            page,
            locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "find_all":
        args["elements"] = dp_element.find_elements(
            page,
            locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "find_by_css":
        args["element"] = dp_element.find_by_css(
            page,
            _get_required_text(args, "css_selector"),
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "find_all_by_css":
        args["elements"] = dp_element.find_all_by_css(
            page,
            _get_required_text(args, "css_selector"),
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "find_by_xpath":
        args["element"] = dp_element.find_by_xpath(
            page,
            _get_required_text(args, "xpath_selector"),
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "find_all_by_xpath":
        args["elements"] = dp_element.find_all_by_xpath(
            page,
            _get_required_text(args, "xpath_selector"),
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation in {"wait_appear", "wait_disappear"}:
        locator, dp_ele = _get_wait_target(args, locator, dp_ele)
        if operation == "wait_appear":
            args["appeared"] = dp_element.wait_appear(
                page,
                locator=locator,
                web_ele=web_ele,
                dp_ele=dp_ele,
                timeout=timeout,
            )
        else:
            args["disappeared"] = dp_element.wait_disappear(
                page,
                locator=locator,
                web_ele=web_ele,
                dp_ele=dp_ele,
                timeout=timeout,
            )
        return

    if operation == "get_value":
        args["value"] = dp_element.get_value(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "get_attribute":
        args["attribute"] = dp_element.get_attribute(
            page,
            name=_get_required_text(args, "name"),
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "get_all_attributes":
        args["attributes"] = dp_element.get_all_attributes(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "is_checked":
        args["checked"] = dp_element.is_checked(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation == "is_enabled":
        args["enabled"] = dp_element.is_enabled(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        return

    if operation in {"is_displayed", "is_element_displayed"}:
        displayed_timeout = (
            0.0
            if operation == "is_element_displayed" and "timeout" not in args
            else timeout
        )
        args["displayed"] = dp_element.is_displayed(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=displayed_timeout,
        )
        return

    if operation == "input_text":
        dp_element.input_text(
            page,
            _get_required_text(args, "text"),
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        args["success"] = True
        return

    if operation == "input_password":
        dp_element.input_password(
            page,
            _get_required_text(args, "password"),
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        args["success"] = True
        return

    if operation == "click_element":
        dp_element.click_element(
            page,
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
        )
        args["success"] = True
        return

    if operation == "upload":
        dp_file.upload(
            page,
            file_names=_get_file_names(args),
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
            by_js=_get_bool(args, "by_js"),
        )
        args["success"] = True
        return

    if operation == "download":
        args["file_path"] = dp_file.download(
            page,
            file_folder=_get_required_text(args, "file_folder"),
            file_name=_get_nullable_text(args, "file_name"),
            overwrite=_get_bool(args, "overwrite", True),
            wait_complete=_get_bool(args, "wait_complete", True),
            wait_complete_timeout=_get_positive_number(
                args, "wait_complete_timeout", 300.0
            ),
            xpath=locator,
            web_ele=web_ele,
            dp_ele=dp_ele,
            timeout=timeout,
            by_js=_get_bool(args, "by_js"),
        )
        return

    args["element"] = dp_element.wait_element(
        page,
        xpath=locator,
        web_ele=web_ele,
        dp_ele=dp_ele,
        timeout=timeout,
    )


def main(args: MutableMapping[str, Any]) -> None:
    """
    执行 DrissionPage 网页指令。

    输入参数：
    - operation：操作名称
    - address：浏览器 CDP 地址，默认 127.0.0.1:9222
    - 其他参数：根据具体操作从 args 中读取

    输出参数：
    - page：open_page、get_page 返回的网页对象
    - element：wait_element 返回的网页元素对象
    - elements：find_all 系列返回的网页元素对象列表
    - value、attribute、attributes：元素值和属性
    - appeared、disappeared、checked、enabled、displayed：元素状态
    - url、title、text、html：网页信息
    - cookies、cookie：Cookie 查询结果
    - responses：网络监听结果列表
    - file_path：下载文件完整路径
    - loaded：网页是否加载完成
    - result：JavaScript 执行结果
    - success：无返回值操作是否执行成功
    """
    if not isinstance(args, MutableMapping):
        raise TypeError("args 必须是可修改的映射对象")

    operation = _get_required_text(args, "operation")
    if operation not in SUPPORTED_OPERATIONS:
        supported = "、".join(sorted(SUPPORTED_OPERATIONS))
        raise ValueError(f"不支持的操作：{operation}；可用操作：{supported}")

    try:
        _run_operation(args, operation)
    except Exception:
        logger.exception("DrissionPage 指令执行失败：operation=%s", operation)
        raise
