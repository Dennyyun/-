from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any


def _resolve_element(page: Any, element: Any, timeout: float = 10.0) -> Any:
    if element is None or element == "":
        raise ValueError("element 不能为空")
    if not isinstance(element, str):
        return element
    found = page(element, timeout=timeout)
    if not found:
        raise LookupError(f"未找到网页元素：{element}")
    return found


def _normalize_file_names(file_names: str | Sequence[str]) -> str | list[str]:
    if isinstance(file_names, str):
        if not file_names.strip():
            raise ValueError("file_names 不能为空")
        return file_names
    if isinstance(file_names, Sequence):
        paths = list(file_names)
        if not paths or any(
            not isinstance(path, str) or not path.strip() for path in paths
        ):
            raise ValueError("file_names 必须包含至少一个非空文件路径")
        return paths
    raise TypeError("file_names 必须是字符串或字符串列表")


def _get_download_path(mission: Any, wait_result: Any = None) -> str:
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


def _finish_download(mission: Any, wait_complete: bool, timeout: object) -> str:
    normalized_timeout = float(timeout)
    if normalized_timeout <= 0:
        raise ValueError("wait_complete_timeout 必须大于 0")
    if mission is False or mission is None:
        raise TimeoutError("等待浏览器下载任务开始超时")
    if not wait_complete:
        return _get_download_path(mission)

    result = mission.wait(
        show=False,
        timeout=normalized_timeout,
        cancel_if_timeout=True,
    )
    if result is False:
        raise TimeoutError(f"等待文件下载完成超时：{timeout} 秒")
    return _get_download_path(mission, result)


def _prepare_screenshot_folder(folder_path: str) -> str:
    """校验并创建截图保存目录。"""
    if not isinstance(folder_path, str) or not folder_path.strip():
        raise ValueError("folder_path 必须是非空字符串")
    folder = Path(folder_path).expanduser().resolve()
    folder.mkdir(parents=True, exist_ok=True)
    return str(folder)


def _screenshot_result(result: Any) -> str:
    """校验 DrissionPage 返回的截图路径。"""
    if not isinstance(result, (str, Path)) or not str(result):
        raise RuntimeError("DrissionPage 未返回截图文件路径")
    return str(result)


def upload(page, element, file_names, by_js):
    """上传文件。"""
    target = _resolve_element(page, element)
    target.click.to_upload(_normalize_file_names(file_names), by_js=bool(by_js))


def download_url(
    page,
    url,
    file_folder,
    file_name,
    overwrite,
    wait_complete,
    wait_complete_timeout,
):
    """通过 URL 下载文件。"""
    mission = page.download.by_browser(
        url,
        save_path=file_folder,
        rename=file_name or None,
        timeout=float(wait_complete_timeout),
        file_exists="overwrite" if overwrite else "rename",
    )
    return _finish_download(mission, bool(wait_complete), wait_complete_timeout)


def download(
    page,
    element,
    file_folder,
    file_name,
    overwrite,
    wait_complete,
    wait_complete_timeout,
    by_js,
):
    """点击元素下载文件。"""
    target = _resolve_element(page, element)
    mission = target.click.to_download(
        save_path=file_folder,
        rename=file_name or None,
        by_js=bool(by_js),
        timeout=float(wait_complete_timeout),
        file_exists="overwrite" if overwrite else "rename",
    )
    return _finish_download(mission, bool(wait_complete), wait_complete_timeout)


def screenshot_page(page, folder_path, file_name, full_page):
    """保存网页截图并返回文件路径。"""
    result = page.get_screenshot(
        path=_prepare_screenshot_folder(folder_path),
        name=file_name or None,
        full_page=bool(full_page),
    )
    return _screenshot_result(result)


def screenshot_element(page, element, folder_path, file_name):
    """保存元素截图并返回文件路径。"""
    target = _resolve_element(page, element)
    result = target.get_screenshot(
        path=_prepare_screenshot_folder(folder_path),
        name=file_name or None,
    )
    return _screenshot_result(result)
