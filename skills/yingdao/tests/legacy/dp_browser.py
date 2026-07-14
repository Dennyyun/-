from __future__ import annotations

import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from DrissionPage import Chromium, ChromiumOptions

DEFAULT_ADDRESS = "127.0.0.1:9222"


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


def _resolve_profile(
    profile_path: str,
    user_data_path: str,
    profile_directory: str,
) -> tuple[str, str]:
    """解析 Chrome 用户数据根目录和 Profile 名称。"""
    if profile_path and user_data_path:
        raise ValueError("profile_path 和 user_data_path 不能同时设置")

    resolved_user_data_path = user_data_path
    resolved_profile_directory = profile_directory
    if profile_path:
        path = Path(profile_path).expanduser().resolve()
        name = path.name
        is_profile_directory = name == "Default" or name.startswith("Profile ")
        if is_profile_directory:
            if profile_directory and profile_directory != name:
                raise ValueError("profile_path 与 profile_directory 指向不同 Profile")
            resolved_user_data_path = str(path.parent)
            resolved_profile_directory = name
        else:
            resolved_user_data_path = str(path)

    if resolved_profile_directory and not resolved_user_data_path:
        raise ValueError("设置 profile_directory 时必须同时设置用户数据目录")
    return resolved_user_data_path, resolved_profile_directory


def _build_chromium_options(
    *,
    address: str,
    port: int | None,
    chrome_path: str,
    profile_path: str,
    user_data_path: str,
    profile_directory: str,
    command_line_args: str | Sequence[str] | None,
    headless: bool,
) -> ChromiumOptions:
    """构建用于启动或接管 Chrome 的 DrissionPage 配置。"""
    if port is not None:
        if isinstance(port, bool) or not isinstance(port, int):
            raise TypeError("port 必须是整数或 None")
        if not 1 <= port <= 65535:
            raise ValueError("port 必须在 1 到 65535 之间")
    elif not isinstance(address, str) or not address.strip():
        raise ValueError("address 必须是非空字符串")
    if not isinstance(headless, bool):
        raise TypeError("headless 必须是布尔值")

    options = ChromiumOptions()
    for argument in _normalize_command_line_args(command_line_args):
        _set_command_line_argument(options, argument)

    if chrome_path:
        options.set_browser_path(chrome_path)

    resolved_user_data_path, resolved_profile_directory = _resolve_profile(
        profile_path, user_data_path, profile_directory
    )
    if resolved_user_data_path:
        options.set_user_data_path(resolved_user_data_path)
    if resolved_profile_directory:
        options.set_argument("--profile-directory", resolved_profile_directory)

    options.headless(headless)
    if port is not None:
        options.set_local_port(port)
    else:
        options.set_address(address)
    return options


def open_page(
    url: str,
    *,
    address: str = DEFAULT_ADDRESS,
    port: int | None = None,
    chrome_path: str = "",
    profile_path: str = "",
    user_data_path: str = "",
    profile_directory: str = "",
    command_line_args: str | Sequence[str] | None = None,
    headless: bool = False,
    wait_load_complete: bool = True,
    load_timeout: float = 20.0,
    raise_on_load_error: bool = True,
) -> Any:
    """
    使用指定 Chrome 配置打开网页并返回页面对象。

    @param url: 需要打开的网址
    @param address: 浏览器 CDP 地址，port 为空时生效
    @param port: 本机 Chrome 调试端口
    @param chrome_path: Chrome 可执行文件完整路径
    @param profile_path: 用户数据根目录或具体 Profile 目录
    @param user_data_path: Chrome 用户数据根目录
    @param profile_directory: Profile 名称，例如 Default、Profile 1
    @param command_line_args: Chrome 命令行参数或参数列表
    @param headless: 是否使用无头模式
    @param wait_load_complete: 是否等待网页加载完成
    @param load_timeout: 网页加载超时时间
    @param raise_on_load_error: 加载失败或超时时是否抛出异常
    @return: DrissionPage 网页对象
    """
    if not isinstance(url, str) or not url.strip():
        raise ValueError("url 必须是非空字符串")
    if isinstance(load_timeout, bool) or not isinstance(load_timeout, (int, float)):
        raise TypeError("load_timeout 必须是数字")
    if load_timeout <= 0:
        raise ValueError("load_timeout 必须大于 0")
    if not isinstance(wait_load_complete, bool):
        raise TypeError("wait_load_complete 必须是布尔值")
    if not isinstance(raise_on_load_error, bool):
        raise TypeError("raise_on_load_error 必须是布尔值")

    options = _build_chromium_options(
        address=address,
        port=port,
        chrome_path=chrome_path,
        profile_path=profile_path,
        user_data_path=user_data_path,
        profile_directory=profile_directory,
        command_line_args=command_line_args,
        headless=headless,
    )
    browser = Chromium(options)
    tab = browser.new_tab()
    if wait_load_complete:
        tab.set.load_mode.normal()
    else:
        tab.set.load_mode.none()
    tab.get(
        url,
        timeout=float(load_timeout),
        raise_err=raise_on_load_error,
    )
    return tab


def get_page(
    title: str = "",
    url: str = "",
    address: str = DEFAULT_ADDRESS,
) -> Any:
    """
    获取已经打开的网页。

    @param title: 网页标题筛选条件，为空时不按标题筛选
    @param url: 网页地址筛选条件，为空时不按地址筛选
    @param address: 浏览器 CDP 地址
    @return: DrissionPage 网页对象
    """
    browser = Chromium(address)
    if not title and not url:
        return browser.latest_tab

    try:
        return browser.get_tab(title=title or None, url=url or None)
    except RuntimeError as exc:
        raise LookupError(f"未找到已打开的网页：title={title!r}, url={url!r}") from exc


def navigate(page: Any, url: str, load_timeout: float = 20.0) -> None:
    """
    跳转网页。

    @param page: DrissionPage 网页对象
    @param url: 需要跳转的网址
    @return: None
    """
    page.get(url, timeout=float(load_timeout), raise_err=True)


def get_url(page: Any) -> str:
    """获取当前网页地址。"""
    return str(page.url)


def get_title(page: Any) -> str:
    """获取当前网页标题。"""
    return str(page.title)


def get_text(page: Any) -> str:
    """获取当前网页正文文本。"""
    body = page("t:body")
    if not body:
        raise LookupError("当前网页不存在 body 元素")
    return str(body.text)


def get_html(page: Any) -> str:
    """获取当前网页完整 HTML。"""
    return str(page.html)


def activate(page: Any) -> None:
    """激活当前网页标签页。"""
    page.activate()


def go_back(page: Any, load_timeout: float = 20.0) -> None:
    """网页后退并等待加载完成。"""
    page.back()
    wait_load_completed(page, load_timeout)


def go_forward(page: Any, load_timeout: float = 20.0) -> None:
    """网页前进并等待加载完成。"""
    page.forward()
    wait_load_completed(page, load_timeout)


def reload(page: Any, ignore_cache: bool = False, load_timeout: float = 20.0) -> None:
    """刷新网页并等待加载完成。"""
    page.refresh(ignore_cache=ignore_cache)
    wait_load_completed(page, load_timeout)


def stop_load(page: Any) -> None:
    """停止加载当前网页。"""
    page.stop_loading()


def is_load_completed(page: Any) -> bool:
    """判断当前网页是否已完成加载。"""
    return not bool(page.states.is_loading)


def wait_load_completed(page: Any, timeout: float = 20.0) -> None:
    """等待当前网页加载完成，超时时抛出异常。"""
    if not page.wait.doc_loaded(timeout=float(timeout), raise_err=False):
        raise TimeoutError(f"等待网页加载完成超时：{timeout} 秒")


def close(page: Any) -> None:
    """关闭当前网页标签页。"""
    page.close()


def execute_javascript(
    page: Any,
    code: str,
    argument: Any = None,
    execution_world: str = "ISOLATED",
) -> Any:
    """执行影刀函数形式的 JavaScript，并返回运行结果。"""
    if execution_world not in {"ISOLATED", "MAIN"}:
        raise ValueError("execution_world 只支持 ISOLATED 或 MAIN")

    # DrissionPage 的 run_js 不接受 None 参数，因此通过包装函数补出影刀的 element=null。
    wrapped_code = f"""
    function (argument) {{
        const action = ({code});
        return action(null, argument);
    }}
    """
    if argument is None:
        return page.run_js(wrapped_code)
    return page.run_js(wrapped_code, argument)


def scroll_to(
    page: Any,
    location: str = "bottom",
    behavior: str = "smooth",
    top: float = 0,
    left: float = 0,
) -> None:
    """将网页滚动到顶部、底部、指定坐标或下一屏。"""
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
