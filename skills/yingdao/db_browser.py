from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from DrissionPage import Chromium, ChromiumOptions, __version__ as DRISSIONPAGE_VERSION

DEFAULT_ADDRESS = "127.0.0.1:9222"


def _normalize_url(url: str) -> str:
    """为普通网址补充协议，同时保留浏览器内部协议。"""
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url 必须是非空字符串")
    normalized = url.strip()
    if "://" in normalized or normalized.startswith(("about:", "data:", "file:")):
        return normalized
    return f"https://{normalized}"


def _normalize_port(port: object) -> int | None:
    """规范化影刀输入的浏览器端口。"""
    if port in (None, ""):
        return None
    if isinstance(port, bool):
        raise TypeError("port 必须是整数")
    try:
        normalized = int(port)
    except (TypeError, ValueError) as exc:
        raise TypeError("port 必须是整数") from exc
    if not 1 <= normalized <= 65535:
        raise ValueError("port 必须在 1 到 65535 之间")
    return normalized


def _normalize_command_line_args(
    command_line_args: str | Sequence[str] | None,
) -> list[str]:
    """把影刀命令行参数转换为 Chrome 参数列表。"""
    if command_line_args is None or command_line_args == "":
        return []
    if isinstance(command_line_args, str):
        return shlex.split(command_line_args, posix=True)
    if isinstance(command_line_args, Sequence):
        arguments = list(command_line_args)
        if any(not isinstance(argument, str) for argument in arguments):
            raise TypeError("command_line_args 中的每一项都必须是字符串")
        return arguments
    raise TypeError("command_line_args 必须是字符串、字符串列表或 None")


def _set_command_line_argument(options: ChromiumOptions, argument: str) -> None:
    """向 ChromiumOptions 写入单个 Chrome 命令行参数。"""
    argument = argument.strip()
    if not argument:
        raise ValueError("Chrome 命令行参数不能为空")
    if not argument.startswith("--"):
        raise ValueError(f"Chrome 命令行参数必须以 -- 开头：{argument}")
    if "=" not in argument:
        options.set_argument(argument)
        return

    name, value = argument.split("=", 1)
    options.set_argument(name, value.strip("\"'"))


def _resolve_profile(profile_path: str) -> tuple[str, str]:
    """解析 Chrome 用户数据根目录和 Profile 名称。"""
    if not profile_path:
        return "", ""

    path = Path(profile_path).expanduser().resolve()
    name = path.name
    if name == "Default" or name.startswith("Profile "):
        return str(path.parent), name
    return str(path), ""


def _build_chromium_options(
    chrome_path: str,
    profile_path: str,
    port: int | None,
    command_line_args: str | Sequence[str] | None,
) -> ChromiumOptions:
    """构建用于启动或接管 Chrome 的 DrissionPage 配置。"""
    options = ChromiumOptions()
    for argument in _normalize_command_line_args(command_line_args):
        _set_command_line_argument(options, argument)

    if chrome_path:
        options.set_browser_path(chrome_path)

    user_data_path, profile_directory = _resolve_profile(profile_path)
    if user_data_path:
        options.set_user_data_path(user_data_path)
    if profile_directory:
        options.set_argument("--profile-directory", profile_directory)

    options.headless(False)
    if port is None:
        options.set_address(DEFAULT_ADDRESS)
    else:
        options.set_local_port(port)
    return options


def _open_page(
    url: str,
    chrome_path: str,
    profile_path: str,
    port: object,
    command_line_args: str | Sequence[str] | None,
) -> Any:
    """使用指定 Chrome 配置打开网页。"""
    options = _build_chromium_options(
        chrome_path,
        profile_path,
        _normalize_port(port),
        command_line_args,
    )
    browser = Chromium(options)
    tab = browser.new_tab()
    tab.set.load_mode.normal()
    _load_page(tab, _normalize_url(url), 20.0)
    return tab


def _open_default_page(url: str) -> Any:
    """使用 DrissionPage 默认配置打开网页。"""
    browser = Chromium()
    tab = browser.latest_tab
    tab.set.load_mode.normal()
    _load_page(tab, _normalize_url(url), 20.0)
    return tab


def _get_browser(port: object) -> Any:
    """使用默认配置或指定端口获取浏览器对象。"""
    normalized_port = _normalize_port(port)
    if normalized_port is None:
        return Chromium()
    return Chromium(f"127.0.0.1:{normalized_port}")


def _get_page(title: str, url: str, port: object) -> Any:
    """获取已经打开的网页。"""
    browser = _get_browser(port)
    if not title and not url:
        return browser.latest_tab
    try:
        return browser.get_tab(title=title or None, url=url or None)
    except RuntimeError as exc:
        raise LookupError(f"未找到已打开的网页：title={title!r}, url={url!r}") from exc


def _get_all_pages() -> list[Any]:
    """获取默认浏览器中的全部网页标签页。"""
    return list(_get_browser(None).get_tabs())


def _supports_raise_err(version: str) -> bool:
    """判断当前 DrissionPage 的 get() 是否支持 raise_err。"""
    parts = version.split(".", 2)
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise RuntimeError(f"无法识别 DrissionPage 版本：{version}")
    return (int(parts[0]), int(parts[1])) >= (4, 2)


def _load_page(page: Any, url: str, timeout: float) -> None:
    """兼容 DrissionPage 4.1.1.4 和 4.2+ 的网页加载参数。"""
    if _supports_raise_err(DRISSIONPAGE_VERSION):
        page.get(url, timeout=timeout, raise_err=True)
        return

    loaded = page.get(url, timeout=timeout, show_errmsg=True)
    if loaded is False:
        raise RuntimeError(f"网页加载失败：{url}")


def _navigate(page: Any, url: str) -> None:
    _load_page(page, _normalize_url(url), 20.0)


def _get_text(page: Any) -> str:
    body = page("t:body")
    if not body:
        raise LookupError("当前网页不存在 body 元素")
    return str(body.text)


def _wait_load_completed(page: Any, timeout: object) -> None:
    normalized_timeout = float(timeout)
    if normalized_timeout <= 0:
        raise ValueError("timeout 必须大于 0")
    if not page.wait.doc_loaded(timeout=normalized_timeout, raise_err=False):
        raise TimeoutError(f"等待网页加载完成超时：{timeout} 秒")


def _execute_javascript(
    page: Any,
    code: str,
    argument: Any,
    execution_world: str,
) -> Any:
    if execution_world not in {"ISOLATED", "MAIN"}:
        raise ValueError("execution_world 只支持 ISOLATED 或 MAIN")
    wrapped_code = f"""
    function (argument) {{
        const action = ({code});
        return action(null, argument);
    }}
    """
    if argument is None:
        return page.run_js(wrapped_code)
    return page.run_js(wrapped_code, argument)


def _scroll_to(
    page: Any,
    location: str,
    behavior: str,
    top: object,
    left: object,
) -> None:
    if location not in {"bottom", "top", "point", "oneScreen"}:
        raise ValueError("location 只支持 bottom、top、point、oneScreen")
    if behavior not in {"instant", "smooth"}:
        raise ValueError("behavior 只支持 instant 或 smooth")
    script = """
    function (location, top, left, behavior) {
        let targetTop = top;
        let targetLeft = left;
        if (location === 'bottom') {
            targetTop = document.documentElement.scrollHeight;
        } else if (location === 'top') {
            targetTop = 0;
            targetLeft = 0;
        } else if (location === 'oneScreen') {
            targetTop = window.scrollY + window.innerHeight;
            targetLeft = window.scrollX;
        }
        window.scrollTo({top: targetTop, left: targetLeft, behavior: behavior});
    }
    """
    page.run_js(script, location, float(top), float(left), behavior)


def _handle_javascript_dialog(
    page: Any,
    action: str,
    text: str,
    timeout: object,
) -> str:
    """处理或读取 JavaScript 对话框。"""
    actions = {
        "accept": True,
        "ok": True,
        "确认": True,
        "dismiss": False,
        "cancel": False,
        "取消": False,
        "get_text": None,
        "text": None,
        "获取文本": None,
    }
    normalized_action = str(action).strip().lower()
    if normalized_action not in actions:
        raise ValueError("action 只支持 accept、dismiss 或 get_text")
    normalized_timeout = float(timeout)
    if normalized_timeout <= 0:
        raise ValueError("timeout 必须大于 0")
    result = page.handle_alert(
        accept=actions[normalized_action],
        send=text or None,
        timeout=normalized_timeout,
    )
    if result is False:
        raise TimeoutError(f"等待 JavaScript 对话框超时：{timeout} 秒")
    return str(result)


def open_page(url):
    """使用 DrissionPage 默认配置打开网页。"""
    return _open_default_page(url)


def open_page_with_options(url, chrome_path, profile_path, port, command_line_args):
    """使用指定 Chrome、Profile 和端口打开网页。"""
    return _open_page(url, chrome_path, profile_path, port, command_line_args)


def get_page(title, url, port):
    """使用标题、网址和端口获取已经打开的网页。"""
    return _get_page(title, url, port)


def get_page_by_title(title):
    """根据标题匹配已经打开的网页。"""
    return _get_page(title, "", None)


def get_page_by_url(url):
    """根据网址匹配已经打开的网页。"""
    return _get_page("", url, None)


def get_active_page():
    """获取当前选中或最后激活的网页。"""
    return _get_page("", "", None)


def get_all_pages():
    """获取默认浏览器中的全部网页对象。"""
    return _get_all_pages()


def navigate(page, url):
    """跳转网页。"""
    _navigate(page, url)


def get_url(page):
    """获取当前网页地址。"""
    return str(page.url)


def get_title(page):
    """获取当前网页标题。"""
    return str(page.title)


def get_text(page):
    """获取当前网页正文。"""
    return _get_text(page)


def get_html(page):
    """获取当前网页 HTML。"""
    return str(page.html)


def activate(page):
    """激活网页标签页。"""
    page.activate()


def go_back(page):
    """网页后退。"""
    page.back()
    _wait_load_completed(page, 20.0)


def go_forward(page):
    """网页前进。"""
    page.forward()
    _wait_load_completed(page, 20.0)


def reload(page, ignore_cache):
    """刷新网页。"""
    page.refresh(ignore_cache=bool(ignore_cache))
    _wait_load_completed(page, 20.0)


def stop_load(page):
    """停止加载网页。"""
    page.stop_loading()


def is_load_completed(page):
    """判断网页是否加载完成。"""
    return not bool(page.states.is_loading)


def wait_load_completed(page, timeout):
    """等待网页加载完成。"""
    _wait_load_completed(page, timeout)


def close(page):
    """关闭网页标签页。"""
    page.close()


def execute_javascript(page, code, argument, execution_world):
    """执行 JavaScript。"""
    return _execute_javascript(page, code, argument, execution_world)


def scroll_to(page, location, behavior, top, left):
    """滚动网页。"""
    _scroll_to(page, location, behavior, top, left)


def handle_javascript_dialog(page, action, text, timeout):
    """确认、取消或读取 JavaScript 对话框。"""
    return _handle_javascript_dialog(page, action, text, timeout)
