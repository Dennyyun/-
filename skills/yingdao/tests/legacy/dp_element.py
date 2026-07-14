from __future__ import annotations

from typing import Any

from . import dp_common


def _get_search_owner(page: Any, web_ele: Any = None, dp_ele: Any = None) -> Any:
    """返回用于执行子元素查找的页面或元素对象。"""
    if dp_ele is not None:
        return dp_ele
    if web_ele is not None:
        return web_ele
    return page


def _prefix_locator(locator: str, prefix: str) -> str:
    """为 CSS 或 XPath 选择器补充 DrissionPage 定位前缀。"""
    if not locator:
        raise ValueError("定位表达式不能为空")
    return locator if locator.startswith(f"{prefix}:") else f"{prefix}:{locator}"


def find_element(
    page: Any,
    locator: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """使用 DrissionPage 4.2+ 调用语法查找单个元素。"""
    if not locator:
        raise ValueError("locator 不能为空")
    owner = _get_search_owner(page, web_ele=web_ele, dp_ele=dp_ele)
    element = owner(locator, timeout=float(timeout))
    if not element:
        raise LookupError(f"未找到网页元素：{locator}")
    return element


def find_elements(
    page: Any,
    locator: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> list[Any]:
    """查找页面或指定元素下的全部匹配元素。"""
    if not locator:
        raise ValueError("locator 不能为空")
    owner = _get_search_owner(page, web_ele=web_ele, dp_ele=dp_ele)
    return list(owner.eles(locator, timeout=float(timeout)))


def find_by_css(
    page: Any,
    css_selector: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """使用 CSS 选择器查找单个元素。"""
    return find_element(
        page,
        _prefix_locator(css_selector, "css"),
        web_ele=web_ele,
        dp_ele=dp_ele,
        timeout=timeout,
    )


def find_all_by_css(
    page: Any,
    css_selector: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> list[Any]:
    """使用 CSS 选择器查找全部匹配元素。"""
    return find_elements(
        page,
        _prefix_locator(css_selector, "css"),
        web_ele=web_ele,
        dp_ele=dp_ele,
        timeout=timeout,
    )


def find_by_xpath(
    page: Any,
    xpath_selector: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """使用 XPath 选择器查找单个元素。"""
    return find_element(
        page,
        _prefix_locator(xpath_selector, "xpath"),
        web_ele=web_ele,
        dp_ele=dp_ele,
        timeout=timeout,
    )


def find_all_by_xpath(
    page: Any,
    xpath_selector: str,
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> list[Any]:
    """使用 XPath 选择器查找全部匹配元素。"""
    return find_elements(
        page,
        _prefix_locator(xpath_selector, "xpath"),
        web_ele=web_ele,
        dp_ele=dp_ele,
        timeout=timeout,
    )


def wait_appear(
    page: Any,
    locator: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 20,
) -> bool:
    """等待元素显示，超时返回 False。"""
    target = dp_ele if dp_ele is not None else web_ele
    if target is None:
        if not locator:
            raise ValueError("locator、web_ele、dp_ele 至少需要提供一个")
        target = locator
    return bool(
        page.wait.ele_displayed(target, timeout=float(timeout), raise_err=False)
    )


def wait_disappear(
    page: Any,
    locator: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 20,
) -> bool:
    """等待元素隐藏或从页面中移除，超时返回 False。"""
    target = dp_ele if dp_ele is not None else web_ele
    if target is None:
        if not locator:
            raise ValueError("locator、web_ele、dp_ele 至少需要提供一个")
        target = locator
    return bool(page.wait.ele_hidden(target, timeout=float(timeout), raise_err=False))


def get_value(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """获取元素 value 属性。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    return element.value


def get_attribute(
    page: Any,
    name: str,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """获取元素的指定属性。"""
    if not name:
        raise ValueError("属性名称不能为空")
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    return element.attr(name)


def get_all_attributes(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> list[tuple[str, Any]]:
    """按影刀接口格式返回元素全部属性。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    return list(element.attrs.items())


def is_checked(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> bool:
    """返回复选框或单选框是否已选中。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    return bool(element.states.is_checked)


def is_enabled(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> bool:
    """返回元素是否可用。"""
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    return bool(element.states.is_enabled)


def is_displayed(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> bool:
    """返回元素是否显示；未找到元素时返回 False。"""
    element = dp_ele if dp_ele is not None else web_ele
    if element is None:
        if not xpath:
            raise ValueError("xpath、web_ele、dp_ele 至少需要提供一个")
        element = page(xpath, timeout=float(timeout))
        if not element:
            return False
    return bool(element.states.is_displayed)


def input_text(
    page: Any,
    text: str,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> None:
    """
    在网页文本框中输入内容。

    @param page: DrissionPage 网页对象
    @param text: 需要输入的文本
    @param xpath: XPath 或 DrissionPage 定位符
    @param web_ele: 影刀传入的网页元素对象
    @param dp_ele: 已获取的 DrissionPage 元素对象
    @param timeout: 查找元素超时时间，单位秒
    @return: None
    """
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    element.input(text, clear=True)


def input_password(
    page: Any,
    password: str,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> None:
    """
    在网页密码框中输入密码，不记录密码内容。

    @param page: DrissionPage 网页对象
    @param password: 需要输入的密码
    @param xpath: XPath 或 DrissionPage 定位符
    @param web_ele: 影刀传入的网页元素对象
    @param dp_ele: 已获取的 DrissionPage 元素对象
    @param timeout: 查找元素超时时间，单位秒
    @return: None
    """
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    element.input(password, clear=True)


def click_element(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> None:
    """
    点击网页元素。

    @param page: DrissionPage 网页对象
    @param xpath: XPath 或 DrissionPage 定位符
    @param web_ele: 影刀传入的网页元素对象
    @param dp_ele: 已获取的 DrissionPage 元素对象
    @param timeout: 查找元素超时时间，单位秒
    @return: None
    """
    element = dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
    element.click()


def wait_element(
    page: Any,
    xpath: str = "",
    web_ele: Any = None,
    dp_ele: Any = None,
    timeout: float = 10,
) -> Any:
    """
    等待网页元素出现并返回元素对象。

    @param page: DrissionPage 网页对象
    @param xpath: XPath 或 DrissionPage 定位符
    @param web_ele: 影刀传入的网页元素对象
    @param dp_ele: 已获取的 DrissionPage 元素对象
    @param timeout: 等待超时时间，单位秒
    @return: 网页元素对象
    """
    return dp_common.resolve_required_element(
        page, xpath=xpath, web_ele=web_ele, dp_ele=dp_ele, timeout=timeout
    )
