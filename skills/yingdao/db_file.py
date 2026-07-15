from __future__ import annotations

import io
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from DrissionPage import Chromium

DEFAULT_ADDRESS = "127.0.0.1:9222"


def _page(page: Any = None) -> Any:
    if page is None:
        return Chromium(DEFAULT_ADDRESS).latest_tab
    from .db_browser import _resolve_page

    return _resolve_page(page)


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


def _resolve_element(page: Any, element: Any, timeout: float = 10.0) -> Any:
    if element is None or element == "":
        raise ValueError("element 不能为空")
    if not isinstance(element, str):
        return element
    page = _page(page)
    result = page(element, timeout=timeout)
    if not result:
        raise LookupError(f"未找到网页元素：{element}")
    return result


def _files(value: str | Sequence[str]) -> str | list[str]:
    if isinstance(value, str):
        if not value.strip():
            raise ValueError("文件路径不能为空")
        return value
    if isinstance(value, Sequence):
        result = list(value)
        if not result or any(not isinstance(item, str) or not item.strip() for item in result):
            raise ValueError("文件路径列表不能为空")
        return result
    raise TypeError("文件路径必须是字符串或字符串列表")


def _folder(path: str) -> str:
    if not isinstance(path, str) or not path.strip():
        raise ValueError("保存目录不能为空")
    result = Path(path).expanduser().resolve()
    result.mkdir(parents=True, exist_ok=True)
    return str(result)


def _mission_path(mission: Any, wait_result: Any = None) -> str:
    if isinstance(wait_result, (str, Path)) and str(wait_result):
        return str(wait_result)
    final_path = getattr(mission, "final_path", None)
    if final_path:
        return str(final_path)
    folder = getattr(mission, "folder", None)
    name = getattr(mission, "name", None)
    if folder and name:
        return str(Path(folder) / name)
    raise RuntimeError("DrissionPage 下载任务未返回文件路径")


def _finish(mission: Any, wait_complete: bool, timeout: object) -> str:
    seconds = float(timeout)
    if seconds <= 0:
        raise ValueError("等待下载超时时间必须大于 0")
    if mission in (False, None):
        raise TimeoutError("等待浏览器下载任务开始超时")
    if not wait_complete:
        return _mission_path(mission)
    result = mission.wait(show=False, timeout=seconds, cancel_if_timeout=True)
    if result is False:
        raise TimeoutError(f"等待文件下载完成超时：{timeout} 秒")
    return _mission_path(mission, result)


def _copy_png_to_clipboard(png: bytes) -> None:
    try:
        import win32clipboard  # type: ignore[import-not-found]
        from PIL import Image  # type: ignore[import-not-found]
    except ImportError as exc:
        raise RuntimeError("截图到剪贴板需要 Pillow 和 pywin32") from exc
    output = io.BytesIO()
    Image.open(io.BytesIO(png)).convert("RGB").save(output, "BMP")
    dib = output.getvalue()[14:]
    win32clipboard.OpenClipboard()
    try:
        win32clipboard.EmptyClipboard()
        win32clipboard.SetClipboardData(win32clipboard.CF_DIB, dib)
    finally:
        win32clipboard.CloseClipboard()


def upload(page, element, file_names, by_js: bool):
    """上传文件。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params file_names：要上传的文件路径或路径列表。
    @params by_js：是否通过 JavaScript 触发上传或下载。
    """
    """通过文件 input 或触发上传的元素上传文件。"""
    _resolve_element(page, element).click.to_upload(_files(file_names), by_js=bool(by_js))


def handle_upload_dialog(filenames, dialog_result: str, mode: str, simulative: bool, clipboard_input: bool, wait_appear_timeout: float, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float):
    """处理网页上传对话框 *`'auto'` 自动选择浏览器类型 *`'cef'`, 影刀浏览器, *`'chrome'`, Google Chrome浏览器 *`'ie'`, Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params filenames：要上传文件完整路径; 如果需要多文件上传, 在python模式下输入完整路径数组，比如: ["C:\test.txt","C:\text1.txt"]
    @params dialog_result：点击上传对话框中按钮
    @params mode：浏览器类型
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`True`
    @params clipboard_input：剪切板输入: 将输入内容添加到剪切板通过Ctrl+V指令将内容填写到输入框避免输入法问题
    @params wait_appear_timeout：等待上传对话框出现超时时间, 默认20s, 如果上传对话框超时未出现则抛出`UIAError`的异常
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔，默认为50ms
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    """
    """对应 xbot.web.handle_upload_dialog。"""
    _validate_mode(mode)
    if str(dialog_result).strip().lower() in {"cancel", "取消"}:
        return None
    page = _page()
    page.set.upload_files(_files(filenames))
    page.wait.upload_paths_inputted()
    return None


def download_url(page, url: str, file_folder: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float):
    """通过 URL 下载文件。

    @params page：DrissionPage 页面对象。
    @params url：网页地址或 URL 匹配条件。
    @params file_folder：文件保存目录。
    @params file_name：保存文件名。
    @params overwrite：同名文件是否覆盖。
    @params wait_complete：是否等待下载完成。
    @params wait_complete_timeout：等待下载完成的超时时间，单位为秒。
    """
    """使用 DrissionGet 的浏览器上下文下载 URL。"""
    page = _page(page)
    mission = page.download.by_browser(
        url,
        save_path=_folder(file_folder),
        rename=file_name or None,
        timeout=float(wait_complete_timeout),
        file_exists="overwrite" if overwrite else "rename",
    )
    return _finish(mission, bool(wait_complete), wait_complete_timeout)


def download(page, element, file_folder: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float, by_js: bool):
    """点击元素并下载文件。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params file_folder：文件保存目录。
    @params file_name：保存文件名。
    @params overwrite：同名文件是否覆盖。
    @params wait_complete：是否等待下载完成。
    @params wait_complete_timeout：等待下载完成的超时时间，单位为秒。
    @params by_js：是否通过 JavaScript 触发上传或下载。
    """
    """点击元素并捕获 DrissionPage 下载任务。"""
    mission = _resolve_element(page, element).click.to_download(
        save_path=_folder(file_folder),
        rename=file_name or None,
        by_js=bool(by_js),
        timeout=float(wait_complete_timeout),
    )
    return _finish(mission, bool(wait_complete), wait_complete_timeout)


def handle_save_dialog(file_folder: str, dialog_result: str, mode: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float, simulative: bool, clipboard_input: bool, wait_appear_timeout: float, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float):
    """处理网页下载对话框 *`'auto'` 自动选择浏览器类型 *`'cef'`, 影刀浏览器, *`'chrome'`, Google Chrome浏览器 *`'ie'`, Internet Explorer浏览器 *`'firefox'` FIrefox浏览器

    @params file_folder：文件保存路径
    @params dialog_result：点击下载对话框中按钮
    @params mode：浏览器类型
    @params file_name：保存文件名, 为None时, 使用下载资源默认文件名, 若无默认文件名则自动为下载资源生成不重复的文件名
    @params overwrite：指定当保存文件夹下已存在同名文件时要执行的操作, True: 覆盖; False: 自动添加后缀; 默认值为`True`
    @params wait_complete：是否等待下载完成，默认为False
    @params wait_complete_timeout：等待下载超时时间，单位(秒)
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`True`
    @params clipboard_input：是否使用剪切板输入文件路径
    @params wait_appear_timeout：等待对话框出现超时时间, 默认20s, 如果下载对话框超时未出现则抛出`UIAError`的异常
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔，默认为50ms
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    """
    """把影刀保存对话框语义映射为 Chromium 下载任务。"""
    _validate_mode(mode)
    if str(dialog_result).strip().lower() in {"cancel", "取消"}:
        return ""
    page = _page()
    page.set.download_path(_folder(file_folder))
    page.set.download_file_name(file_name or None)
    page.set.when_download_file_exists("overwrite" if overwrite else "rename")
    mission = page.wait.download_begin(timeout=float(wait_appear_timeout), cancel_it=False)
    return _finish(mission, bool(wait_complete), wait_complete_timeout)


def screenshot_page(page, folder_path: str, file_name: str, full_page: str):
    """保存网页截图。

    @params page：DrissionPage 页面对象。
    @params folder_path：截图保存目录。
    @params file_name：保存文件名。
    @params full_page：是否截取完整网页。
    """
    page = _page(page)
    result = page.get_screenshot(
        path=_folder(folder_path),
        name=file_name or None,
        full_page=bool(full_page),
    )
    if not isinstance(result, (str, Path)) or not str(result):
        raise RuntimeError("DrissionPage 未返回截图文件路径")
    return str(result)


def screenshot_element(page, element, folder_path: str, file_name: str):
    """保存元素截图。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params folder_path：截图保存目录。
    @params file_name：保存文件名。
    """
    result = _resolve_element(page, element).get_screenshot(
        path=_folder(folder_path),
        name=file_name or None,
    )
    if not isinstance(result, (str, Path)) or not str(result):
        raise RuntimeError("DrissionPage 未返回截图文件路径")
    return str(result)


def screenshot_page_to_clipboard(page, full_page: str):
    """将网页截图复制到剪贴板。

    @params page：DrissionPage 页面对象。
    @params full_page：是否截取完整网页。
    """
    page = _page(page)
    png = page.get_screenshot(as_bytes="png", full_page=bool(full_page))
    if not isinstance(png, bytes):
        raise RuntimeError("DrissionPage 未返回 PNG 截图数据")
    _copy_png_to_clipboard(png)


def screenshot_element_to_clipboard(page, element):
    """将元素截图复制到剪贴板。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    png = _resolve_element(page, element).get_screenshot(as_bytes="png")
    if not isinstance(png, bytes):
        raise RuntimeError("DrissionPage 未返回 PNG 截图数据")
    _copy_png_to_clipboard(png)
