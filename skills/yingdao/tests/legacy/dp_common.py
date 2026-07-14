from __future__ import annotations

from typing import Any


def resolve_required_element(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """
    解析并返回必需的网页元素。

    @param page: DrissionPage 网页对象
    @param xpath: XPath 或 DrissionPage 定位符
    @param web_ele: 影刀传入的网页元素对象
    @param dp_ele: 已获取的 DrissionPage 元素对象
    @param timeout: 查找元素超时时间，单位秒
    @return: 网页元素对象
    """
    if dp_ele is not None:
        return dp_ele
    if web_ele is not None:
        return web_ele
    if not xpath:
        raise ValueError("xpath、web_ele、dp_ele 至少需要提供一个")

    element = page(xpath, timeout=float(timeout))
    if not element:
        raise LookupError(f"未找到网页元素：{xpath}")
    return element
