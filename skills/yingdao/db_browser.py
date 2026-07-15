from __future__ import annotations

import fnmatch
import json
import re
import shlex
from collections.abc import Sequence
from pathlib import Path
from threading import Lock
from typing import Any
from urllib.error import URLError
from urllib.request import urlopen

import psutil
from DrissionPage import Chromium, ChromiumOptions, __version__ as DRISSIONPAGE_VERSION

DEFAULT_ADDRESS = "127.0.0.1:9222"
_CHROMIUM_MODES = {"auto", "cef", "chrome", "edge", "360se", "chromium"}
_TAKEOVER_PAGES: dict[int, tuple[Any, Any]] = {}
_TAKEOVER_LOCK = Lock()
_DEBUG_PORT_PATTERN = re.compile(r"^--remote-debugging-port(?:=(\d+))?$")
_USER_DATA_PATTERN = re.compile(r"^--user-data-dir(?:=(.*))?$")
_LOW_TRACE_SCRIPT = """
(() => {
    if (navigator.webdriver === true) {
        Object.defineProperty(Navigator.prototype, 'webdriver', {
            configurable: true,
            get: () => undefined,
        });
    }
})();
"""


def _looks_like_drission_page(page: Any) -> bool:
    return all(hasattr(page, name) for name in ("run_js", "wait", "ele", "states"))


def _resolve_page(page: Any) -> Any:
    with _TAKEOVER_LOCK:
        taken_over = _TAKEOVER_PAGES.get(id(page))
    if taken_over is not None and taken_over[0] is page:
        return taken_over[1]
    if _looks_like_drission_page(page):
        return page
    raise RuntimeError(
        "该影刀浏览器对象尚未接管，请先调用 takeover_shadowbot_browser()"
    )


def _object_value(target: Any, names: tuple[str, ...]) -> str:
    for name in names:
        try:
            value = getattr(target, name)
            value = value() if callable(value) else value
        except Exception:
            continue
        if value not in (None, ""):
            return str(value)
    return ""


def _address_from_value(value: object) -> str:
    if value in (None, ""):
        return ""
    text = str(value).strip()
    if text.isdigit():
        return f"127.0.0.1:{_normalize_port(text)}"
    match = re.search(r"(?:127\.0\.0\.1|localhost):(\d+)", text)
    if match:
        return f"127.0.0.1:{_normalize_port(match.group(1))}"
    return text if text.startswith(("ws://", "wss://")) else ""


def _process_debug_addresses() -> list[str]:
    addresses: list[str] = []
    for process in psutil.process_iter(("name", "cmdline")):
        try:
            name = str(process.info.get("name") or "").casefold()
            if not any(item in name for item in ("chrome", "msedge", "chromium")):
                continue
            command = list(process.info.get("cmdline") or [])
        except (psutil.AccessDenied, psutil.NoSuchProcess, psutil.ZombieProcess):
            continue
        port = ""
        user_data_dir = ""
        for index, argument in enumerate(command):
            port_match = _DEBUG_PORT_PATTERN.match(argument)
            if port_match:
                port = port_match.group(1) or (
                    command[index + 1] if index + 1 < len(command) else ""
                )
            data_match = _USER_DATA_PATTERN.match(argument)
            if data_match:
                user_data_dir = data_match.group(1) or (
                    command[index + 1] if index + 1 < len(command) else ""
                )
        if port and port != "0":
            address = _address_from_value(port)
            if address:
                addresses.append(address)
        elif port == "0" and user_data_dir:
            active_port_file = Path(user_data_dir) / "DevToolsActivePort"
            try:
                active_port = active_port_file.read_text(encoding="utf-8").splitlines()[0]
            except (OSError, IndexError):
                continue
            address = _address_from_value(active_port)
            if address:
                addresses.append(address)
    return addresses


def _candidate_addresses(shadowbot_browser: Any, port: object) -> list[str]:
    values: list[object] = [port]
    for target in (
        shadowbot_browser,
        getattr(shadowbot_browser, "controller", None),
        getattr(shadowbot_browser, "_controller", None),
    ):
        if target is None:
            continue
        for name in (
            "remote_debugging_port",
            "debug_port",
            "debugging_port",
            "port",
            "address",
            "debug_address",
            "ws_url",
        ):
            try:
                values.append(getattr(target, name))
            except Exception:
                continue
    values.extend(_process_debug_addresses())
    result: list[str] = []
    for value in values:
        address = _address_from_value(value)
        if address and address not in result:
            result.append(address)
    return result


def _probe_address(address: str, timeout: float) -> bool:
    if address.startswith(("ws://", "wss://")):
        return True
    try:
        with urlopen(
            f"http://{address}/json/version",
            timeout=max(0.1, min(timeout, 2.0)),
        ) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (OSError, URLError, ValueError, json.JSONDecodeError):
        return False
    return bool(payload.get("webSocketDebuggerUrl") or payload.get("Browser"))


def _connect_existing(address: str) -> Any:
    options = ChromiumOptions(read_file=False)
    options.set_address(address)
    options.existing_only(True)
    return Chromium(options)


def _select_takeover_tab(browser: Any, shadowbot_browser: Any) -> Any:
    expected_url = _object_value(shadowbot_browser, ("get_url", "url"))
    expected_title = _object_value(shadowbot_browser, ("get_title", "title"))
    tabs = list(browser.get_tabs())
    for tab in tabs:
        if expected_url and str(getattr(tab, "url", "")) == expected_url:
            return tab
    for tab in tabs:
        if expected_title and str(getattr(tab, "title", "")) == expected_title:
            return tab
    if len(tabs) == 1:
        return tabs[0]
    raise LookupError(
        f"已连接浏览器，但无法唯一匹配影刀标签页：title={expected_title!r}, "
        f"url={expected_url!r}"
    )


def _reduce_automation_marks(page: Any) -> None:
    try:
        page.run_cdp(
            "Page.addScriptToEvaluateOnNewDocument",
            source=_LOW_TRACE_SCRIPT,
        )
    except Exception:
        pass
    try:
        page.run_js(_LOW_TRACE_SCRIPT)
    except Exception:
        pass


def _validate_mode(mode: object) -> str:
    normalized = str(mode or "cef").strip().lower()
    if normalized not in _CHROMIUM_MODES:
        raise NotImplementedError(
            f"DrissionPage 仅支持 Chromium 内核浏览器，无法使用 mode={mode!r}"
        )
    return normalized


def _positive_timeout(value: object, name: str = "timeout") -> float:
    timeout = float(value)
    if timeout == -1:
        return 365 * 24 * 60 * 60.0
    if timeout < 0:
        raise ValueError(f"{name} 必须大于等于 0，或使用 -1 表示持续等待")
    return timeout


def _normalize_url(url: str) -> str:
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url 必须是非空字符串")
    normalized = url.strip()
    if "://" in normalized or normalized.startswith(("about:", "data:", "file:")):
        return normalized
    return f"https://{normalized}"


def _normalize_port(port: object) -> int | None:
    if port in (None, ""):
        return None
    if isinstance(port, bool):
        raise TypeError("port 必须是整数")
    try:
        result = int(port)
    except (TypeError, ValueError) as exc:
        raise TypeError("port 必须是整数") from exc
    if not 1 <= result <= 65535:
        raise ValueError("port 必须在 1 到 65535 之间")
    return result


def _normalize_arguments(arguments: str | Sequence[str] | None) -> list[str]:
    if arguments in (None, ""):
        return []
    if isinstance(arguments, str):
        return shlex.split(arguments, posix=True)
    if isinstance(arguments, Sequence):
        result = list(arguments)
        if any(not isinstance(item, str) for item in result):
            raise TypeError("arguments 中的每一项都必须是字符串")
        return result
    raise TypeError("arguments 必须是字符串、字符串列表或 None")


def _set_argument(options: ChromiumOptions, argument: str) -> None:
    argument = argument.strip()
    if not argument.startswith("--"):
        raise ValueError(f"浏览器参数必须以 -- 开头：{argument}")
    if "=" in argument:
        name, value = argument.split("=", 1)
        options.set_argument(name, value.strip("\"'"))
    else:
        options.set_argument(argument)


def _resolve_profile(profile_path: str) -> tuple[str, str]:
    if not profile_path:
        return "", ""
    path = Path(profile_path).expanduser().resolve()
    if path.name == "Default" or path.name.startswith("Profile "):
        return str(path.parent), path.name
    return str(path), ""


def _build_options(
    executable_path: str,
    profile_path: str,
    port: object,
    arguments: str | Sequence[str] | None,
    silent_running: bool,
) -> ChromiumOptions:
    options = ChromiumOptions()
    if executable_path:
        options.set_browser_path(executable_path)
    user_path, profile = _resolve_profile(profile_path)
    if user_path:
        options.set_user_data_path(user_path)
    if profile:
        options.set_argument("--profile-directory", profile)
    for argument in _normalize_arguments(arguments):
        _set_argument(options, argument)
    options.headless(bool(silent_running))
    normalized_port = _normalize_port(port)
    if normalized_port is None:
        options.set_address(DEFAULT_ADDRESS)
    else:
        options.set_local_port(normalized_port)
    return options


def _supports_raise_err(version: str) -> bool:
    parts = version.split(".", 2)
    return len(parts) >= 2 and all(part.isdigit() for part in parts[:2]) and (
        int(parts[0]), int(parts[1])
    ) >= (4, 2)


def _load_page(
    page: Any,
    url: str,
    timeout: object,
    stop_if_timeout: bool = False,
) -> None:
    normalized_url = _normalize_url(url)
    normalized_timeout = _positive_timeout(timeout, "load_timeout")
    if normalized_timeout == 0:
        page.set.load_mode.none()
        page.get(normalized_url)
        return
    try:
        if _supports_raise_err(DRISSIONPAGE_VERSION):
            page.get(normalized_url, timeout=normalized_timeout, raise_err=True)
        else:
            loaded = page.get(
                normalized_url,
                timeout=normalized_timeout,
                show_errmsg=True,
            )
            if loaded is False:
                raise TimeoutError(f"网页加载失败或超时：{normalized_url}")
    except Exception:
        if stop_if_timeout:
            page.stop_loading()
        raise


def _get_browser(port: object = None, options: ChromiumOptions | None = None) -> Any:
    if options is not None:
        return Chromium(options)
    normalized_port = _normalize_port(port)
    return Chromium() if normalized_port is None else Chromium(normalized_port)


def _get_existing_browser(port: object) -> Any:
    """只连接已有 CDP 浏览器，连接失败时禁止 DrissionPage 自动启动新实例。"""
    normalized_port = _normalize_port(port)
    if normalized_port is None:
        raise ValueError("接管浏览器必须提供 CDP 端口")
    options = ChromiumOptions()
    options.set_local_port(normalized_port)
    options.existing_only()
    return Chromium(options)


def _matches(value: str, pattern: str | None, wildcard: bool) -> bool:
    if not pattern:
        return True
    return fnmatch.fnmatchcase(value, pattern) if wildcard else pattern in value


def _find_tabs(
    browser: Any,
    title: str | None,
    url: str | None,
    wildcard: bool,
) -> list[Any]:
    tabs = list(browser.get_tabs())
    return [
        tab
        for tab in tabs
        if _matches(str(getattr(tab, "title", "")), title, wildcard)
        and _matches(str(getattr(tab, "url", "")), url, wildcard)
    ]


def _execute_javascript(page: Any, code: str, argument: Any, world: str) -> Any:
    if not isinstance(code, str) or not code.strip():
        raise ValueError("JavaScript 代码不能为空")
    if str(world).upper() not in {"ISOLATED", "MAIN"}:
        raise ValueError("execution_world 只支持 ISOLATED 或 MAIN")
    script = (
        "function(argument){const action=(" + code + ");return action(null,argument);}"
    )
    return page.run_js(script) if argument is None else page.run_js(script, argument)


def _wait_loaded(page: Any, timeout: object) -> None:
    seconds = _positive_timeout(timeout)
    if seconds == 0 or not page.wait.doc_loaded(timeout=seconds, raise_err=False):
        raise TimeoutError(f"等待网页加载完成超时：{timeout} 秒")


def _scroll(page: Any, location: str, behavior: str, top: object, left: object) -> None:
    location = str(location)
    behavior = str(behavior)
    if location not in {"bottom", "top", "point", "oneScreen"}:
        raise ValueError("location 只支持 bottom、top、point、oneScreen")
    if behavior not in {"instant", "smooth"}:
        raise ValueError("behavior 只支持 instant 或 smooth")
    page.run_js(
        """function(location, top, left, behavior){
        if(location==='bottom') top=document.documentElement.scrollHeight;
        else if(location==='top'){top=0;left=0;}
        else if(location==='oneScreen'){top=window.scrollY+window.innerHeight;left=window.scrollX;}
        window.scrollTo({top:top,left:left,behavior:behavior});
        }""",
        location,
        float(top),
        float(left),
        behavior,
    )


def takeover_shadowbot_browser(shadowbot_browser, port: int, timeout: float, reduce_automation_marks: bool):
    """接管影刀启动的 Chrome，并在内部登记对象映射，不返回新对象。

    @params shadowbot_browser：影刀启动的浏览器对象。
    @params port：Chrome 远程调试端口。
    @params timeout：等待超时时间，单位为秒。
    @params reduce_automation_marks：是否在新页面注入基础初始化脚本。
    """
    seconds = _positive_timeout(timeout)
    if seconds == 0:
        raise ValueError("timeout 必须大于 0")
    addresses = _candidate_addresses(shadowbot_browser, port)
    if not addresses:
        raise ConnectionError(
            "未发现 Chrome 调试端口；请让影刀启动 Chrome 时同时设置 "
            "--remote-debugging-port 和非默认 --user-data-dir"
        )
    errors: list[str] = []
    for address in addresses:
        if not _probe_address(address, seconds):
            errors.append(f"{address}: CDP 不可访问")
            continue
        try:
            browser = _connect_existing(address)
            page = _select_takeover_tab(browser, shadowbot_browser)
            if reduce_automation_marks:
                _reduce_automation_marks(page)
        except Exception as exc:
            errors.append(f"{address}: {exc}")
            continue
        with _TAKEOVER_LOCK:
            _TAKEOVER_PAGES[id(shadowbot_browser)] = (shadowbot_browser, page)
        return None
    raise ConnectionError("接管影刀 Chrome 失败；" + "；".join(errors))


def build_shadowbot_chrome_arguments(port: int, user_data_dir: str, extra_arguments: str):
    """构造供影刀 xbot.web.create(arguments=...) 使用的 Chrome 参数。

    @params port：Chrome 远程调试端口。
    @params user_data_dir：Chrome 用户数据目录。
    @params extra_arguments：额外的 Chrome 命令行参数。
    """
    normalized_port = _normalize_port(port)
    if normalized_port is None:
        raise ValueError("port 不能为空")
    if not isinstance(user_data_dir, str) or not user_data_dir.strip():
        raise ValueError("user_data_dir 必须是非空的独立目录")
    profile = Path(user_data_dir).expanduser().resolve()
    profile.mkdir(parents=True, exist_ok=True)
    arguments = [
        f"--remote-debugging-port={normalized_port}",
        f"--user-data-dir={profile}",
        "--disable-blink-features=AutomationControlled",
        "--disable-infobars",
        "--no-first-run",
        "--no-default-browser-check",
    ]
    for argument in _normalize_arguments(extra_arguments):
        name = argument.split("=", 1)[0]
        arguments = [item for item in arguments if item.split("=", 1)[0] != name]
        arguments.append(argument)
    return arguments


def release_shadowbot_browser(shadowbot_browser):
    """解除内部接管映射，但不关闭影刀启动的 Chrome。

    @params shadowbot_browser：影刀启动的浏览器对象。
    """
    with _TAKEOVER_LOCK:
        _TAKEOVER_PAGES.pop(id(shadowbot_browser), None)


def is_shadowbot_browser_taken_over(shadowbot_browser):
    """检查影刀浏览器对象是否已经完成 DrissionPage 接管。

    @params shadowbot_browser：影刀启动的浏览器对象。
    """
    with _TAKEOVER_LOCK:
        taken_over = _TAKEOVER_PAGES.get(id(shadowbot_browser))
        return taken_over is not None and taken_over[0] is shadowbot_browser


def create(url: str, mode: str, load_timeout: float, stop_if_timeout: bool, silent_running: bool, executable_path: str, arguments):
    """打开网页 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'360se'` 360安全浏览器 *`'firefox'` Firefox浏览器

    @params url：目标网址
    @params mode：浏览器类型
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    @params stop_if_timeout：网页加载超时时是否停止加载网页, 默认是 `False` 不停止加载
    @params silent_running：是否启用静默运行, 默认是 `False`, 不启用静默运行
    @params executable_path：浏览器可执行文件路径。
    @params arguments：命令行参数, 必须是目标浏览器支持的命令行, 可为空
    """
    """对应 xbot.web.create。"""
    _validate_mode(mode)
    options = _build_options(executable_path or "", "", None, arguments, silent_running)
    browser = _get_browser(options=options)
    page = browser.new_tab()
    page.set.load_mode.normal()
    _load_page(page, url, load_timeout, bool(stop_if_timeout))
    return page


def open_page(url: str):
    """使用 DrissionPage 默认配置打开网页。

    @params url：网页地址或 URL 匹配条件。
    """
    """使用 DrissionPage 默认配置打开网页。"""
    browser = _get_browser()
    page = browser.latest_tab
    page.set.load_mode.normal()
    _load_page(page, url, 20)
    return page


def open_page_with_options(url: str, chrome_path: str, profile_path: str, port: int, command_line_args):
    """使用指定浏览器配置打开网页。

    @params url：网页地址或 URL 匹配条件。
    @params chrome_path：Chrome 可执行文件路径。
    @params profile_path：Chrome Profile 目录。
    @params port：Chrome 远程调试端口。
    @params command_line_args：Chrome 启动命令行参数。
    """
    """使用指定浏览器、Profile 和端口打开网页。"""
    options = _build_options(chrome_path, profile_path, port, command_line_args, False)
    page = _get_browser(options=options).new_tab()
    page.set.load_mode.normal()
    _load_page(page, url, 20)
    return page


def get(title: str, url: str, mode: str, load_timeout: float, use_wildcard: bool, stop_if_timeout: bool, open_page: bool, page_url: str, silent_running: bool):
    """根据网址或标题获取网页, 默认模糊匹配, 如果`'use_wildcard'`为`True`则使用通配符方式匹配, 若匹配到多个网页,返回最新打开的网页 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params title：标题
    @params url：网址
    @params mode：浏览器类型
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    @params use_wildcard：是否使用通配符方式匹配, 默认为`False`
    @params stop_if_timeout：网页加载超时时是否停止加载网页, 默认是 `False` 不停止加载
    @params open_page：匹配失败时是否打开新网页。
    @params page_url：open_page=True时，指定打开的网页地址
    @params silent_running：是否启用静默运行, 默认是 `False`, 不启用静默运行
    """
    """对应 xbot.web.get，匹配失败时可新建标签页。"""
    _validate_mode(mode)
    browser = _get_browser()
    matches = _find_tabs(browser, title, url, bool(use_wildcard))
    if matches:
        return matches[0]
    if not open_page:
        raise LookupError(f"未找到网页：title={title!r}, url={url!r}")
    target = page_url or url
    if not target:
        raise ValueError("open_page=True 时 page_url 或 url 不能为空")
    page = browser.new_tab()
    _load_page(page, target, load_timeout, bool(stop_if_timeout))
    return page


def get_page(title: str, url: str, port: int):
    """按标题或 URL 严格接管指定 CDP 端口中的网页。

    @params title：网页标题或标题匹配条件。
    @params url：网页地址或 URL 匹配条件。
    @params port：Chrome 远程调试端口。
    """
    """按标题或网址获取指定调试端口中的网页。"""
    browser = _get_existing_browser(port)
    matches = _find_tabs(browser, title or None, url or None, False)
    if not matches:
        raise LookupError(f"未找到网页：title={title!r}, url={url!r}")
    return matches[0]


def attach_tab(port: int, tab_id: str):
    """按标签页 ID 严格接管已有浏览器标签页。

    @params port：Chrome 远程调试端口。
    @params tab_id：浏览器标签页 ID。
    """
    """接管指定 CDP 端口中的标签页 ID。"""
    if not tab_id:
        raise ValueError("tab_id 不能为空")
    browser = _get_existing_browser(port)
    page = browser.get_tab(id_or_num=str(tab_id))
    if not page:
        raise LookupError(f"未找到标签页：{tab_id}")
    return page


def attach_page(port: int, title: str, url: str, use_wildcard: bool):
    """按标题或 URL 严格接管已有浏览器标签页。

    @params port：Chrome 远程调试端口。
    @params title：网页标题或标题匹配条件。
    @params url：网页地址或 URL 匹配条件。
    @params use_wildcard：是否使用通配符匹配。
    """
    """严格接管已有 Chrome，并按标题或 URL 绑定标签页。"""
    browser = _get_existing_browser(port)
    matches = _find_tabs(browser, title or None, url or None, bool(use_wildcard))
    if not matches:
        raise LookupError(f"未找到标签页：title={title!r}, url={url!r}")
    return matches[0]


def attach_active_page(port: int):
    """严格接管已有浏览器的当前标签页。

    @params port：Chrome 远程调试端口。
    """
    """严格接管已有 Chrome 的当前标签页。"""
    return _get_existing_browser(port).latest_tab


def get_page_by_title(title: str):
    """根据标题获取已打开的网页。

    @params title：网页标题或标题匹配条件。
    """
    return get_page(title, "", None)


def get_page_by_url(url: str):
    """根据 URL 获取已打开的网页。

    @params url：网页地址或 URL 匹配条件。
    """
    return get_page("", url, None)


def get_active(mode: str, load_timeout: float, stop_if_timeout: bool, silent_running: bool):
    """获取当前选中或激活的网页 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params mode：浏览器类型
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    @params stop_if_timeout：网页加载超时时是否停止加载网页, 默认是 `False` 不停止加载
    @params silent_running：是否启用静默运行, 默认是 `False`, 不启用静默运行
    """
    """对应 xbot.web.get_active。"""
    _validate_mode(mode)
    return _get_browser().latest_tab


def get_active_page():
    """获取默认浏览器的当前网页。

    """
    return _get_browser().latest_tab


def get_all(mode: str, title: str, url: str, use_wildcard: bool, silent_running: bool):
    """获取已打开的网页对象列表, 默认获取所有网页, 可根据标题或网址筛选, 默认模糊匹配, 如果`'use_wildcard'`为`True`则使用通配符方式匹配 *`'auto'` 自动选择浏览器类型 *`'cef'` 影刀浏览器, *`'chrome'` Google Chrome浏览器 *`'edge'` Microsoft Edge浏览器 *`'ie'` Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params mode：浏览器类型
    @params title：标题
    @params url：网址
    @params use_wildcard：是否使用通配符方式匹配, 默认为`False`
    @params silent_running：是否启用静默运行, 默认是 `False`, 不启用静默运行
    """
    """对应 xbot.web.get_all。"""
    _validate_mode(mode)
    return _find_tabs(_get_browser(), title, url, bool(use_wildcard))


def get_all_pages():
    """获取默认浏览器的全部网页。

    """
    return list(_get_browser().get_tabs())


def close_all(mode: str, task_kill: bool, ignore_beforeunload: bool):
    """关闭当前浏览器的全部网页并按参数决定是否强制结束进程。

    @params mode：浏览器类型。
    @params task_kill：是否强制结束浏览器进程。
    @params ignore_beforeunload：是否忽略离开页面确认。
    """
    _validate_mode(mode)
    _get_browser().quit(force=bool(task_kill))


def get_url(page):
    """获取网址

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    return str(page.url)


def get_title(page):
    """获取网页标题

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    return str(page.title)


def get_text(page):
    """获取网页文本内容

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    body = page("t:body")
    if not body:
        raise LookupError("当前网页不存在 body 元素")
    return str(body.text)


def get_html(page):
    """获取网页html

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    return str(page.html)


def activate(page):
    """激活网页

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    if hasattr(page, "activate"):
        page.activate()
    else:
        page.set.activate()


def navigate(page, url: str, load_timeout: float):
    """跳转至新网址

    @params page：DrissionPage 页面对象。
    @params url：新网页地址
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    _load_page(page, url, load_timeout)


def go_back(page, load_timeout: float):
    """网页回退

    @params page：DrissionPage 页面对象。
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    page.back()
    _wait_loaded(page, load_timeout)


def go_forward(page, load_timeout: float):
    """网页前进

    @params page：DrissionPage 页面对象。
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    page.forward()
    _wait_loaded(page, load_timeout)


def reload(page, ignore_cache: bool, load_timeout: float):
    """网页重新加载

    @params page：DrissionPage 页面对象。
    @params ignore_cache：是否忽略缓存，默认不忽略
    @params load_timeout：等待加载超时时间, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    page.refresh(ignore_cache=bool(ignore_cache))
    _wait_loaded(page, load_timeout)


def stop_load(page):
    """网页停止加载

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    page.stop_loading()


def is_load_completed(page):
    """判断网页是否加载完成

    @params page：DrissionPage 页面对象。
    """
    page = _resolve_page(page)
    return not bool(page.states.is_loading)


def wait_load_completed(page, timeout: float):
    """等待网页加载完成

    @params page：DrissionPage 页面对象。
    @params timeout：等待超时时间，单位为秒。
    """
    page = _resolve_page(page)
    _wait_loaded(page, timeout)


def close(page, ignore_beforeunload: bool):
    """关闭网页

    @params page：DrissionPage 页面对象。
    @params ignore_beforeunload：是否忽略关闭前的`确认离开页面`对话框, 默认False, 仅适用于 Chrome、Edge、360 安全浏览器和其它自定义浏览器
    """
    page = _resolve_page(page)
    page.close()


def execute_javascript(page, code: str, argument, execution_world: str):
    """执行Javascript脚本 ```python \"\"\" function (element, args) { // element为null // args表示输入的参数 return args; } \"\"\" ```

    @params page：DrissionPage 页面对象。
    @params code：要执行的JS脚本，必须为javascript函数形式，如:
    @params argument：要传入到JS函数中的参数，必须为字符串，如果需要传入其他类型可以先将其转为JSON字符串形式
    @params execution_world：运行环境，支持值"ISOLATED"(插件环境) 或"MAIN"(网页环境)
    """
    page = _resolve_page(page)
    return _execute_javascript(page, code, argument, execution_world)


def scroll_to(page, location: str, behavior: str, top: float, left: float):
    """鼠标滚动网页 *`'bottom'` 滚动到底部 *`'top'`, 滚动到顶部 *`'point'`, 滚动到指定位置 *`'oneScreen'`, 滚动一屏 *`'instant'`, 瞬间滚动 *`'smooth'`, 平滑滚动

    @params page：DrissionPage 页面对象。
    @params location：网页要滚动到的位置, 默认滚动到底部
    @params behavior：网页滚动效果, 默认瞬间滚动
    @params top：滚动到指定位置的纵坐标
    @params left：滚动到指定位置的横坐标
    """
    page = _resolve_page(page)
    _scroll(page, location, behavior, top, left)


def handle_javascript_dialog(page, dialog_result: str, text: str, wait_appear_timeout: float):
    """处理网页对话框 *`'ok'`, 确定, *`'cancel'`, 取消

    @params page：DrissionPage 页面对象。
    @params dialog_result：网页对话框处理方式
    @params text：输入网页对话框的内容, 可为None
    @params wait_appear_timeout：等待网页对话框出现, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    actions = {"ok": True, "accept": True, "cancel": False, "dismiss": False}
    action = str(dialog_result).strip().lower()
    if action not in actions:
        raise ValueError("dialog_result 只支持 ok/accept/cancel/dismiss")
    result = page.handle_alert(
        accept=actions[action],
        send=text or None,
        timeout=_positive_timeout(wait_appear_timeout),
    )
    if result is False:
        raise TimeoutError("等待 JavaScript 对话框超时")
    return result


def get_javascript_dialog_text(page, wait_appear_timeout: float):
    """获取网页对话框内容

    @params page：DrissionPage 页面对象。
    @params wait_appear_timeout：等待网页对话框出现, 默认超时时间20s, 如果网页超时未加载完成则抛出`UIAError`异常
    """
    page = _resolve_page(page)
    result = page.handle_alert(
        accept=None,
        timeout=_positive_timeout(wait_appear_timeout),
    )
    if result is False:
        raise TimeoutError("等待 JavaScript 对话框超时")
    return str(result)


def start_monitor_network(page, url: str, use_wildcard: bool, resource_type: str):
    """监听网页请求,根据输入的资源路径Url,筛选网页请求结果 可以使用|连接，代表保留多种资源类型如"Fetch|Script"

    @params page：DrissionPage 页面对象。
    @params url：资源路径Url,为空代表不进行url匹配
    @params use_wildcard：是否使用通配符方式匹配, 默认为`False`模糊匹配, 如果为`True`则使用通配符方式匹配
    @params resource_type：要保留的网页请求类型, 包括
    """
    from . import db_network

    return db_network.start_monitor_network(
        _resolve_page(page), url, use_wildcard, resource_type
    )


def stop_monitor_network(page):
    """停止监听网页请求

    @params page：DrissionPage 页面对象。
    """
    from . import db_network

    return db_network.stop_monitor_network(_resolve_page(page))


def get_responses(page, url: str, use_wildcard: bool, resource_type: str):
    """根据输入的资源路径Url,筛选网页请求结果,列表项键包括'url'、type'、'headers'、'body'、'base64Encoded'、'status'、'requestHeaders'、'requestBody'、'method', 集合中的值可以通过比如 item['body'] 的方式获取 可以使用|连接，代表保留多种资源类型如"Fetch|Script"

    @params page：DrissionPage 页面对象。
    @params url：资源路径Url
    @params use_wildcard：是否使用通配符方式匹配, 默认为`False`模糊匹配, 如果为`True`则使用通配符方式匹配
    @params resource_type：要保留的网页请求类型, 包括
    """
    from . import db_network

    return db_network.get_responses(
        _resolve_page(page), url, use_wildcard, resource_type
    )


def wait_appear(page, selector_or_element: str, timeout: float):
    """等待元素出现

    @params page：DrissionPage 页面对象。
    @params selector_or_element：要等待的目标元素, 支持以下格式:
    @params timeout：等待网页元素出现超时时间, 默认超时时间20s
    """
    page = _resolve_page(page)
    return bool(
        page.wait.ele_displayed(
            selector_or_element,
            timeout=_positive_timeout(timeout),
            raise_err=False,
        )
    )


def wait_disappear(page, selector_or_element: str, timeout: float):
    """等待元素消失

    @params page：DrissionPage 页面对象。
    @params selector_or_element：要等待的目标元素, 支持以下格式:
    @params timeout：等待网页元素消失超时时间, 默认超时时间20s
    """
    page = _resolve_page(page)
    return bool(
        page.wait.ele_hidden(
            selector_or_element,
            timeout=_positive_timeout(timeout),
            raise_err=False,
        )
    )


def find(page, selector: str, timeout: float):
    """在当前网页中获取与选择器匹配的网页元素对象, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params selector：要查找的选择器, 支持以下格式:
    @params timeout：获取目标网页元素对象超时时间, 默认超时时间20s
    """
    from . import db_element

    return db_element.find(page, None, selector, timeout)


def find_by_css(page, css_selector: str, timeout: float):
    """在当前网页中获取符合CSS选择器的网页元素对象, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params css_selector：CSS选择器 (`str`)
    @params timeout：以CSS选择器获取网页元素对象超时时间, 默认超时时间20s
    """
    from . import db_element

    return db_element.find_by_css(page, None, css_selector, timeout)


def find_by_xpath(page, xpath_selector: str, timeout: float):
    """在当前网页中获取符合Xpath选择器的网页元素对象, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params xpath_selector：Xpath选择器 (`str`)
    @params timeout：以Xpath选择器获取网页元素对象超时时间, 默认超时时间20s
    """
    from . import db_element

    return db_element.find_by_xpath(page, None, xpath_selector, timeout)


def find_all(page, selector: str, timeout: float):
    """在当前网页中获取与选择器匹配的相似网页元素列表, 如果没有相似元素则返回一个空列表

    @params page：DrissionPage 页面对象。
    @params selector：要查找的选择器, 支持以下格式:
    @params timeout：获取网页相似元素列表超时时间, 默认超时时间20s
    """
    from . import db_element

    return db_element.find_all(page, None, selector, timeout)


def find_all_by_css(page, css_selector: str, timeout: float):
    """在当前网页中获取符合CSS选择器的网页元素列表, 如果没有相似元素则返回一个空列表

    @params page：DrissionPage 页面对象。
    @params css_selector：CSS选择器 (`str`)
    @params timeout：获取网页相似元素列表超时时间, 默认超时时间20s
    """
    from . import db_element

    return db_element.find_all_by_css(page, None, css_selector, timeout)


def find_all_by_xpath(page, xpath_selector: str, timeout: float):
    """在当前网页中获取符合Xpath选择器的网页元素列表, 如果没有相似元素则返回一个空列表

    @params page：DrissionPage 页面对象。
    @params xpath_selector：Xpath选择器 (`str`)
    @params timeout：获取网页相似元素列表超时时间, 默认超时时间20s,
    """
    from . import db_element

    return db_element.find_all_by_xpath(page, None, xpath_selector, timeout)


def is_element_displayed(page, selector: str):
    """网页元素是否可见

    @params page：DrissionPage 页面对象。
    @params selector：要查找的选择器, 支持以下格式:
    """
    from . import db_element

    return db_element.is_displayed(page, selector)


def extract_table(page, table_selector: str, exclude_thead: bool, timeout: float):
    """获取选择器对应表格数据

    @params page：DrissionPage 页面对象。
    @params table_selector：表格选择器, 支持以下格式:
    @params exclude_thead：表格数据抓取多页时，只保留第一页抓取结果的表头。默认 Fasle，结果保留每页抓取的结果的表头（仅对表格元素生效）
    @params timeout：在网页上查找和目标元素相似的元素列表超时时间, 默认超时时间20s
    """
    from . import db_element

    table = find(page, table_selector, timeout)
    return db_element.get_basetable_value(page, table, exclude_thead)


def download_url(page, url: str, file_folder: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float):
    """通过 URL 下载文件。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params file_folder：文件保存目录。
    @params file_name：保存文件名。
    @params overwrite：同名文件是否覆盖。
    @params wait_complete：是否等待下载任务完成。
    @params wait_complete_timeout：等待下载完成的超时时间，单位为秒。
    """
    from . import db_file

    return db_file.download_url(
        page,
        url,
        file_folder,
        file_name,
        overwrite,
        wait_complete,
        wait_complete_timeout,
    )


def dowload_url(page, url: str, file_folder: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float, simulative: bool, clipboard_input: bool, dialog_timeout: float, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float):
    """根据下载地址下载文件

    @params page：DrissionPage 页面对象。
    @params url：下载地址
    @params file_folder：保存下载文件的文件夹
    @params file_name：保存文件名, 为None时, 使用下载资源默认文件名, 若无默认文件名则自动为下载资源生成不重复的文件名
    @params overwrite：指定当保存文件夹下已存在同名文件时要执行的操作, True: 覆盖; False: 自动添加后缀; 默认值为`True`
    @params wait_complete：是否等待下载完成，默认为False
    @params wait_complete_timeout：等待下载完成超时时间，单位(秒)
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`False`
    @params clipboard_input：是否使用剪切板输入文件路径
    @params dialog_timeout：点击上传按钮后，等待文件选择框的最大时间,单位（秒）
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔，默认为50ms
    @params focus_timeout：点击文件选择输入框获取焦点的等待时间，单位（毫秒）
    """
    """保留影刀 XML 中的历史拼写。"""
    return download_url(
        page,
        url,
        file_folder,
        file_name,
        overwrite,
        wait_complete,
        wait_complete_timeout,
    )


def screenshot(page, folder_path: str, file_name: str, full_size: bool, piece_height: int, height: int):
    """对网页做截图操作

    @params page：DrissionPage 页面对象。
    @params folder_path：保存到的目标文件夹
    @params file_name：保存到的目标文件，若空，自动生成, 注意文件名不能包含下列任何字符: \\ / : * ? " < > |
    @params full_size：是否截取完整网页，True截取完整网页，False截取可视区域，默认为True
    @params piece_height：指定单次截图的高度(相对于缩放100%)，可根据机器性能来调整每次截图高度，以提高截图的效率，建议每次不要超过5000
    @params height：设置最大截图的高度，用于网页过长，导致截图失败的情况。默认值为25000
    """
    from . import db_file

    return db_file.screenshot_page(page, folder_path, file_name, full_size)


def screenshot_to_clipboard(page, full_size: bool, piece_height: int, height: int):
    """对网页做截图操作并保存到剪贴板中

    @params page：DrissionPage 页面对象。
    @params full_size：是否截取完整网页，True截取完整网页，False截取可视区域，默认为True
    @params piece_height：指定单次截图的高度(相对于缩放100%)，可根据机器性能来调整每次截图高度，以提高截图的效率，建议每次不要超过5000
    @params height：设置最大截图的高度，用于网页过长，导致截图失败的情况。默认值为25000
    """
    from . import db_file

    return db_file.screenshot_page_to_clipboard(page, full_size)
