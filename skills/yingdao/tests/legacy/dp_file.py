from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

from . import dp_common


def _normalize_file_names(file_names: str | Sequence[str]) -> str | list[str]:
    """校验并规范化待上传文件路径。"""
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


def upload(
    page: Any,
    file_names: str | Sequence[str],
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
    by_js: bool = False,
) -> None:
    """通过 DrissionPage 4.2+ 推荐的 click.to_upload() 上传文件。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    element.click.to_upload(_normalize_file_names(file_names), by_js=by_js)


def _get_download_path(mission: Any, wait_result: Any = None) -> str:
    """从下载任务提取完整文件路径。"""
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


def _finish_download(mission: Any, wait_complete: bool, timeout: float) -> str:
    """按影刀参数决定是否等待下载完成。"""
    if mission is False or mission is None:
        raise TimeoutError("等待浏览器下载任务开始超时")
    if not wait_complete:
        return _get_download_path(mission)

    result = mission.wait(show=False, timeout=timeout, cancel_if_timeout=True)
    if result is False:
        raise TimeoutError(f"等待文件下载完成超时：{timeout} 秒")
    return _get_download_path(mission, result)


def download_url(
    page: Any,
    url: str,
    file_folder: str,
    file_name: str = "",
    overwrite: bool = True,
    wait_complete: bool = False,
    wait_complete_timeout: float = 60,
) -> str:
    """使用浏览器上下文下载指定 URL。"""
    mission = page.download.by_browser(
        url,
        save_path=file_folder,
        rename=file_name or None,
        timeout=wait_complete_timeout,
        file_exists="overwrite" if overwrite else "rename",
    )
    return _finish_download(mission, wait_complete, wait_complete_timeout)


def download(
    page: Any,
    file_folder: str,
    file_name: str = "",
    overwrite: bool = True,
    wait_complete: bool = True,
    wait_complete_timeout: float = 300,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
    by_js: bool = False,
) -> str:
    """点击指定元素并获取浏览器下载任务。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    mission = element.click.to_download(
        save_path=file_folder,
        rename=file_name or None,
        by_js=by_js,
        timeout=wait_complete_timeout,
        file_exists="overwrite" if overwrite else "rename",
    )
    return _finish_download(mission, wait_complete, wait_complete_timeout)
