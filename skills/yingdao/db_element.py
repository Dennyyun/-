from __future__ import annotations

from typing import Any

from DrissionPage import __version__ as DRISSIONPAGE_VERSION


def _search_owner(page: Any, element: Any = None) -> Any:
    return page if element is None else element


def _prefix_locator(locator: str, prefix: str) -> str:
    if not locator:
        raise ValueError("定位表达式不能为空")
    return locator if locator.startswith(f"{prefix}:") else f"{prefix}:{locator}"


def _find_element(page: Any, locator: str, timeout: object) -> Any:
    if not locator:
        raise ValueError("locator 不能为空")
    element = page(locator, timeout=float(timeout))
    if not element:
        raise LookupError(f"未找到网页元素：{locator}")
    return element


def _find_elements(page: Any, locator: str, timeout: object) -> list[Any]:
    if not locator:
        raise ValueError("locator 不能为空")
    return list(page.eles(locator, timeout=float(timeout)))


def _resolve_element(page: Any, element: Any, timeout: float = 10.0) -> Any:
    if element is None or element == "":
        raise ValueError("element 不能为空")
    if not isinstance(element, str):
        return element
    return _find_element(page, element, timeout)


def _wait_display_state(
    page: Any,
    element: Any,
    timeout: object,
    displayed: bool,
) -> bool:
    if element is None or element == "":
        raise ValueError("element 不能为空")
    waiter = page.wait.ele_displayed if displayed else page.wait.ele_hidden
    return bool(waiter(element, timeout=float(timeout), raise_err=False))


def _supports_checked_argument(version: str) -> bool:
    """判断 check() 是否使用 4.2 的 checked 参数。"""
    parts = version.split(".", 2)
    if len(parts) < 2 or not parts[0].isdigit() or not parts[1].isdigit():
        raise RuntimeError(f"无法识别 DrissionPage 版本：{version}")
    return (int(parts[0]), int(parts[1])) >= (4, 2)


def _normalize_select_index(option: Any) -> int | list[int]:
    """把单个或多个下拉框序号转换为正整数。"""
    values = option if isinstance(option, (list, tuple)) else [option]
    indexes: list[int] = []
    for value in values:
        if isinstance(value, bool):
            raise TypeError("下拉框序号必须是整数")
        try:
            index = int(value)
        except (TypeError, ValueError) as exc:
            raise TypeError("下拉框序号必须是整数") from exc
        if index < 1:
            raise ValueError("下拉框序号必须从 1 开始")
        indexes.append(index)
    return indexes if isinstance(option, (list, tuple)) else indexes[0]


def _select_option(page: Any, element: Any, option: Any, match_type: str) -> bool:
    """按文本、值或序号选择一个或多个下拉框选项。"""
    modes = {
        "text": "text",
        "文本": "text",
        "value": "value",
        "值": "value",
        "index": "index",
        "索引": "index",
    }
    normalized_mode = modes.get(str(match_type).strip().lower())
    if normalized_mode is None:
        raise ValueError("match_type 只支持 text、value 或 index")
    target = _resolve_element(page, element)
    selector = target.select
    if selector is None:
        raise TypeError("目标元素不是 select 下拉框")
    if normalized_mode == "text":
        selected = selector.by_text(option)
    elif normalized_mode == "value":
        selected = selector.by_value(option)
    else:
        selected = selector.by_index(_normalize_select_index(option))
    if selected is False:
        raise LookupError(f"未找到下拉框选项：{option!r}")
    return True


def find_element(page, locator, timeout):
    """查找单个网页元素。"""
    return _find_element(page, locator, timeout)


def find_elements(page, locator, timeout):
    """查找全部匹配元素。"""
    return _find_elements(page, locator, timeout)


def find_by_css(page, css_selector, timeout):
    """使用 CSS 查找单个元素。"""
    return _find_element(page, _prefix_locator(css_selector, "css"), timeout)


def find_all_by_css(page, css_selector, timeout):
    """使用 CSS 查找全部元素。"""
    return _find_elements(page, _prefix_locator(css_selector, "css"), timeout)


def find_by_xpath(page, xpath_selector, timeout):
    """使用 XPath 查找单个元素。"""
    return _find_element(page, _prefix_locator(xpath_selector, "xpath"), timeout)


def find_all_by_xpath(page, xpath_selector, timeout):
    """使用 XPath 查找全部元素。"""
    return _find_elements(page, _prefix_locator(xpath_selector, "xpath"), timeout)


def wait_appear(page, element, timeout):
    """等待元素显示。"""
    return _wait_display_state(page, element, timeout, True)


def wait_disappear(page, element, timeout):
    """等待元素消失。"""
    return _wait_display_state(page, element, timeout, False)


def get_value(page, element):
    """获取元素值。"""
    return _resolve_element(page, element).value


def get_element_text(page, element):
    """获取元素文本。"""
    return str(_resolve_element(page, element).text)


def get_element_html(page, element):
    """获取元素 HTML。"""
    return str(_resolve_element(page, element).html)


def get_attribute(page, element, name):
    """获取元素属性。"""
    if not name:
        raise ValueError("属性名称不能为空")
    return _resolve_element(page, element).attr(name)


def get_all_attributes(page, element):
    """获取元素全部属性。"""
    return list(_resolve_element(page, element).attrs.items())


def is_checked(page, element):
    """判断元素是否选中。"""
    return bool(_resolve_element(page, element).states.is_checked)


def is_enabled(page, element):
    """判断元素是否可用。"""
    return bool(_resolve_element(page, element).states.is_enabled)


def is_displayed(page, element):
    """判断元素是否显示。"""
    if isinstance(element, str):
        found = page(element, timeout=10.0)
        return bool(found and found.states.is_displayed)
    return bool(_resolve_element(page, element).states.is_displayed)


def input_text(page, element, text):
    """向元素输入文本。"""
    _resolve_element(page, element).input(text, clear=True)


def input_password(page, element, password):
    """向元素输入密码。"""
    _resolve_element(page, element).input(password, clear=True)


def click_element(page, element):
    """点击网页元素。"""
    _resolve_element(page, element).click()


def double_click_element(page, element):
    """双击网页元素。"""
    _resolve_element(page, element).click.multi(2)


def hover_element(page, element):
    """将鼠标悬停在网页元素上。"""
    _resolve_element(page, element).hover()


def set_checkbox(page, element, checked):
    """选中或取消选中复选框。"""
    if not isinstance(checked, bool):
        raise TypeError("checked 必须是布尔值")
    target = _resolve_element(page, element)
    if _supports_checked_argument(DRISSIONPAGE_VERSION):
        target.check(checked=checked)
    else:
        target.check(uncheck=not checked)


def select_option(page, element, option, match_type):
    """按文本、值或序号选择下拉框选项。"""
    return _select_option(page, element, option, match_type)


def wait_element(page, locator, timeout):
    """等待并返回网页元素。"""
    return _find_element(page, locator, timeout)
