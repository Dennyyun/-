from __future__ import annotations

import time
import re
from typing import Any

from DrissionPage import __version__ as DRISSIONPAGE_VERSION


def _page_context(page: Any) -> Any:
    from .db_browser import _resolve_page

    return _resolve_page(page)


def _positive_timeout(value: object) -> float:
    timeout = float(value)
    if timeout <= 0:
        raise ValueError("timeout 必须大于 0")
    return timeout


def _owner(page: Any, element: Any = None) -> Any:
    return _page_context(page) if element in (None, "") else _resolve_element(page, element)


def _prefix(locator: str, kind: str) -> str:
    if not isinstance(locator, str) or not locator.strip():
        raise ValueError("定位表达式不能为空")
    return locator if locator.startswith(f"{kind}:") else f"{kind}:{locator}"


def _resolve_element(page: Any, element: Any, timeout: float = 10.0) -> Any:
    if element is None or element == "":
        raise ValueError("element 不能为空")
    if not isinstance(element, str):
        return element
    page = _page_context(page)
    found = page(element, timeout=timeout)
    if not found:
        raise LookupError(f"未找到网页元素：{element}")
    return found


def _find(owner: Any, locator: str, timeout: object) -> Any:
    element = owner.ele(locator, timeout=_positive_timeout(timeout))
    if not element:
        raise LookupError(f"未找到网页元素：{locator}")
    return element


def _find_all(owner: Any, locator: str, timeout: object) -> list[Any]:
    if not isinstance(locator, str) or not locator.strip():
        raise ValueError("定位表达式不能为空")
    return list(owner.eles(locator, timeout=_positive_timeout(timeout)))


def _supports_checked_argument(version: str) -> bool:
    parts = version.split(".", 2)
    return len(parts) >= 2 and all(part.isdigit() for part in parts[:2]) and (
        int(parts[0]), int(parts[1])
    ) >= (4, 2)


def _click(target: Any, button: str, simulative: bool) -> None:
    button = str(button).strip().lower()
    if button == "left":
        target.click.left(by_js=not bool(simulative))
    elif button == "right":
        target.click.right()
    elif button == "middle":
        target.click.middle(get_tab=False)
    else:
        raise ValueError("button 只支持 left、right 或 middle")


def _sleep_after(delay: object) -> None:
    seconds = float(delay)
    if seconds < 0:
        raise ValueError("delay_after 不能小于 0")
    if seconds:
        time.sleep(seconds)


def _input_with_check(
    target: Any,
    text: Any,
    append: bool,
    by_js: bool,
    input_check: bool,
    retry_times: object,
    check_value: Any,
) -> None:
    retries = 0 if append else int(retry_times)
    if retries < 0:
        raise ValueError("retry_times 不能小于 0")
    expected = str(check_value) if check_value not in (None, "") else str(text)
    for attempt in range(retries + 1):
        target.input(text, clear=not append, by_js=by_js)
        if not input_check or str(target.value) == expected:
            return
        if attempt == retries:
            raise RuntimeError(
                f"输入检查失败：期望 {expected!r}，实际 {target.value!r}"
            )


def _selector(target: Any) -> Any:
    selector = target.select
    if selector is False or selector is None:
        raise TypeError("目标元素不是 select 下拉框")
    return selector


def _options(target: Any) -> list[Any]:
    return list(target.eles("t:option", timeout=1))


def _match_option(target: Any, item: str, mode: str) -> Any:
    options = _options(target)
    normalized = str(mode).strip().lower()
    for option in options:
        text = str(option.text)
        value = str(option.attr("value") or "")
        if normalized in {"exact", "text", "精准"} and text == str(item):
            return option
        if normalized in {"value", "值"} and value == str(item):
            return option
        if normalized in {"fuzzy", "模糊"} and str(item) in text:
            return option
        if normalized in {"regex", "正则"} and re.search(str(item), text):
            return option
    raise LookupError(f"未找到下拉框选项：{item!r}")


def _select_items(target: Any, items: list[str], mode: str, append: bool) -> None:
    selector = _selector(target)
    if not append:
        selector.clear()
    normalized = str(mode).strip().lower()
    for item in items:
        if normalized in {"exact", "text", "精准"}:
            result = selector.by_text(item)
        elif normalized in {"value", "值"}:
            result = selector.by_value(item)
        elif normalized in {"fuzzy", "模糊", "regex", "正则"}:
            result = selector.by_option(_match_option(target, item, normalized))
        else:
            raise ValueError("mode 只支持 fuzzy、exact/text、regex 或 value")
        if result is False:
            raise LookupError(f"未找到下拉框选项：{item!r}")


def _table_rows(target: Any, exclude_thead: bool) -> list[list[str]]:
    rows: list[list[str]] = []
    for row in target.eles("t:tr", timeout=2):
        if exclude_thead and row.parent("t:thead", timeout=0):
            continue
        cells = row.eles("css:th,td", timeout=1)
        rows.append([str(cell.text) for cell in cells])
    return rows


def find(page, element, selector: str, timeout: float):
    """在当前元素中获取与选择器匹配的网页元素对象, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params selector：要查找的选择器, 支持以下格式:
    @params timeout：查找并返回与当前选择器匹配网页元素的元素对象, 默认超时时间20s
    """
    """对应 WebBrowser/WebElement.find。"""
    return _find(_owner(page, element), selector, timeout)


def find_element(page, locator: str, timeout: float):
    """查找单个网页元素。

    @params page：DrissionPage 页面对象。
    @params locator：元素定位表达式。
    @params timeout：等待超时时间，单位为秒。
    """
    return _find(_page_context(page), locator, timeout)


def find_by_css(page, element, css_selector: str, timeout: float):
    """在当前元素中获取符合CSS选择器的网页元素, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params css_selector：CSS选择器 (`str`)
    @params timeout：查找并返回当前网页满足CSS选择器的网页元素对象, 默认超时时间20s
    """
    return _find(_owner(page, element), _prefix(css_selector, "css"), timeout)


def find_all_by_css(page, element, css_selector: str, timeout: float):
    """在当前元素中获取符合CSS选择器的网页元素列表

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params css_selector：CSS选择器 (`str`)
    @params timeout：查找并返回满足CSS选择器条件的全部网页元素列表的超时时间, 默认超时时间20s
    """
    return _find_all(_owner(page, element), _prefix(css_selector, "css"), timeout)


def find_by_xpath(page, element, xpath_selector: str, timeout: float):
    """在当前元素中获取符合xpath选择器的网页元素, 如果找到多个或者未找到相似控件则抛出 `UIAError` 异常

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params xpath_selector：xpath选择器 (`str`)
    @params timeout：查找并返回当前网页满足Xpath选择器的网页元素对象, 默认超时时间20s
    """
    return _find(_owner(page, element), _prefix(xpath_selector, "xpath"), timeout)


def find_all_by_xpath(page, element, xpath_selector: str, timeout: float):
    """在当前元素中获取符合Xpath选择器的网页元素列表

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params xpath_selector：Xpath选择器 (`str`)
    @params timeout：查找并返回满足Xpath选择器条件的全部网页元素列表的超时时间, 默认超时时间20s
    """
    return _find_all(_owner(page, element), _prefix(xpath_selector, "xpath"), timeout)


def find_all(page, element, selector: str, timeout: float):
    """在当前元素中获取与选择器匹配的相似网页元素列表

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params selector：要查找的选择器, 支持以下格式:
    @params timeout：查找并返回与当前选择器匹配的全部网页元素列表的超时时间, 默认超时时间20s
    """
    return _find_all(_owner(page, element), selector, timeout)


def find_elements(page, locator: str, timeout: float):
    """查找全部网页元素。

    @params page：DrissionPage 页面对象。
    @params locator：元素定位表达式。
    @params timeout：等待超时时间，单位为秒。
    """
    return _find_all(_page_context(page), locator, timeout)


def parent(page, element):
    """获取当前元素的父元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    result = _resolve_element(page, element).parent()
    if not result:
        raise LookupError("目标元素没有父元素")
    return result


def children(page, element):
    """获取当前元素的所有子元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return list(_resolve_element(page, element).children())


def child_at(page, element, index: int):
    """获取指定位置的子元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params index：子元素的位置索引，从0开始计数
    """
    normalized = int(index)
    if normalized < 0:
        raise ValueError("index 不能小于 0")
    result = _resolve_element(page, element).child(index=normalized + 1)
    if not result:
        raise IndexError(f"子元素序号越界：{index}")
    return result


def next_sibling(page, element):
    """获取下一个并列的兄弟元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    result = _resolve_element(page, element).next()
    if not result:
        raise LookupError("目标元素没有下一个兄弟元素")
    return result


def click(page, element, button: str, simulative: bool, keys: str, delay_after: float, move_mouse: bool, anchor):
    """单击当前网页元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params button：点击时的具体鼠标按键, 如鼠标左键、右键等, 默认是左键
    @params simulative：是否模拟人工点击, 模拟人工时鼠标回有明显的移动轨迹移动到目标元素上再进行点击, 不模拟时会瞬间移动到目标元素上并进行点击, 默认值为`True`
    @params keys：单击网页元素时的键盘辅助按钮, 如`Alt`键、`Ctrl`键等, 可以为空默认值为空
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    @params move_mouse：是否显示鼠标移动轨迹, 默认为`False`，不显示鼠标移动轨迹
    @params anchor：锚点, 鼠标点击元素的位置以及偏移量元组, 可为 `None`, 默认值为 `None` 为 `None` 时默认点击目标中心且无偏移量, 参数结构如下:
    """
    target = _resolve_element(page, element)
    if move_mouse:
        target.hover()
    _click(target, button, simulative)
    _sleep_after(delay_after)


def click_element(page, element):
    """点击网页元素。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    _resolve_element(page, element).click.left()


def dblclick(page, element, simulative: bool, delay_after: float, move_mouse: bool, anchor):
    """双击当前网页元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params simulative：是否模拟人工双击, 模拟人工时鼠标回有明显的移动轨迹移动到目标元素上再进行双击, 不模拟时会瞬间移动到目标元素上并进行双击, 默认值为`True`
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    @params move_mouse：是否显示鼠标移动轨迹, 默认为`False`，不显示鼠标移动轨迹
    @params anchor：锚点, 鼠标双击元素的位置以及偏移量元组, 可为 `None`, 默认值为 `None` 为 `None` 时默认双击目标中心且无偏移量, 参数结构如下:
    """
    target = _resolve_element(page, element)
    if move_mouse:
        target.hover()
    target.click.multi(2)
    _sleep_after(delay_after)


def double_click_element(page, element):
    """双击网页元素。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    _resolve_element(page, element).click.multi(2)


def input(page, element, text: str, simulative: bool, cdp_input: bool, driver_input: bool, append: bool, contains_hotkey: bool, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float, delay_after: float, click_before_input: bool, anchor, input_check: bool, retry_times: int, check_value: str):
    """填写网页输入框

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params text：需要填写到网页输入框元素中的文本内容, 可包含快捷键
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`True`
    @params cdp_input：极速直写输入: 是否使用极速直写输入, 与网页对象的[运行时不抢占鼠标键盘]功能一致, 但只对单个指令生效; 默认值为`False`
    @params driver_input：是否使用驱动输入, 该参数只有在非静默模式下生效，默认值为`False`
    @params append：是否是追加输入, 追加输入时不会覆盖输入框中原有的内容, 会在原有内容的末尾追加新的内容, 非追加输入时输入内容会覆盖掉输入框中原有内容, 默认值为`False`
    @params contains_hotkey：输入内容是否包含快捷键, 该参数只在模拟人工输入时生效, 默认值为`False`
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔(对影刀浏览器该参数无效)，默认为50ms
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    @params click_before_input：输入前是否点击元素。
    @params anchor：锚点, 鼠标点击元素的位置以及偏移量元组, 示例: anchor=('topLeft', 100, 100), 可为 `None`, 默认值为 `None` 为 `None` 时默认点击目标中心且无偏移量, 参数结构如下:
    @params input_check：是否开启输入验证功能, 开启后会在每次输入完成后对输入结果进行验证, 如果校验失败则重新输入, 直到校验成功或者重试次数用完为止, 默认值为`False`
    @params retry_times：输入验证失败后的重试次数, 该参数只在`input_check`参数值为`True`时生效, 默认值为3次;追加输入时不支持重试, 该值会被强制设置为0
    @params check_value：输入验证的内容, 该参数只在`input_check`参数值为`True`时生效, 默认值为空字符串, 追加输入场景或输入内容包含快捷键时该值不可为空
    """
    target = _resolve_element(page, element)
    if click_before_input:
        target.click.left()
    _input_with_check(
        target,
        text,
        bool(append),
        bool(cdp_input) or not bool(simulative),
        bool(input_check),
        retry_times,
        check_value,
    )
    _sleep_after(delay_after)


def input_text(page, element, text: str):
    """向网页输入框填写文本。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params text：要输入的文本。
    """
    _resolve_element(page, element).input(text, clear=True)


def input_password(page, element, password):
    """向网页输入密码。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params password：要输入的密码。
    """
    _resolve_element(page, element).input(password, clear=True)


def clipboard_input(page, element, text: str, append: bool, focus_timeout: float, delay_after: float, send_key_delay: float, click_before_input: bool, anchor, input_check: bool, retry_times: int, check_value: str):
    """通过剪切板填写网页输入框(可有效避免输入法问题)

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params text：需要填写到网页输入框元素中的文本内容
    @params append：是否是追加输入, 追加输入时不会覆盖输入框中原有的内容, 会在原有内容的末尾追加新的内容, 非追加输入时输入内容会覆盖掉输入框中原有内容, 默认值为`False`
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    @params send_key_delay：ctrldown + 延时 + a/v + 延时 + ctrlup 默认时间为50ms
    @params click_before_input：输入前是否点击元素。
    @params anchor：锚点, 鼠标点击元素的位置以及偏移量元组, 可为 `None`, 默认值为 `None` 为 `None` 时默认点击目标中心且无偏移量, 参数结构如下:
    @params input_check：是否开启输入校验功能, 开启后会在每次输入完成后对输入结果进行校验, 如果校验失败则重新输入, 直到校验成功或者重试次数用完为止, 默认值为`False`
    @params retry_times：输入校验失败后的重试次数, 该参数只在`input_check`参数值为`True`时生效, 默认值为3次, 追加输入时不支持重试, 该值会被强制设置为0
    @params check_value：输入校验的内容, 该参数只在`input_check`参数值为`True`时生效, 默认值为空字符串, 追加输入场景该值不可为空
    """
    target = _resolve_element(page, element)
    if click_before_input:
        target.click.left()
    _input_with_check(
        target,
        text,
        bool(append),
        False,
        bool(input_check),
        retry_times,
        check_value,
    )
    _sleep_after(delay_after)


def focus(page, element):
    """选中(激活)当前元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    _resolve_element(page, element).run_js("this.focus();")


def hover(page, element, simulative: bool, delay_after: float, anchor):
    """鼠标悬停在当前网页元素上

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params simulative：是否模拟人工悬停, 模拟人工悬停时会有明显的鼠标移动轨迹, 非模拟时鼠标会瞬间移动目标元素上
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    @params anchor：锚点, 鼠标悬停元素的位置以及偏移量元组, 可为 `None`, 默认值为 `None` 为 `None` 时默认点击目标中心且无偏移量, 参数结构如下:
    """
    _resolve_element(page, element).hover()
    _sleep_after(delay_after)


def hover_element(page, element):
    """将鼠标悬停在网页元素上。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    _resolve_element(page, element).hover()


def get_text(page, element):
    """获取当前网页元素的文本内容

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return str(_resolve_element(page, element).text)


def get_element_text(page, element):
    """获取网页元素文本。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return get_text(page, element)


def get_html(page, element):
    """获取当前网页元素的HTML内容

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return str(_resolve_element(page, element).html)


def get_element_html(page, element):
    """获取网页元素 HTML。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return get_html(page, element)


def get_value(page, element):
    """获取当前网页元素的值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return _resolve_element(page, element).value


def set_value(page, element, value: str):
    """设置当前网页元素的文本值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params value：需要设置到网页元素上的文本值
    """
    _resolve_element(page, element).set.value(value)


def check(page, element, mode: str, delay_after: float):
    """设置网页复选框

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params mode：设置网页复选框的结果, 默认为选中
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    """
    normalized = str(mode).strip().lower()
    states = {"check": True, "uncheck": False, "选中": True, "取消选中": False}
    if normalized not in states:
        raise ValueError("mode 只支持 check 或 uncheck")
    set_checkbox(page, element, states[normalized])
    _sleep_after(delay_after)


def set_checkbox(page, element, checked: bool):
    """设置复选框选中状态。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params checked：是否选中复选框。
    """
    if not isinstance(checked, bool):
        raise TypeError("checked 必须是布尔值")
    target = _resolve_element(page, element)
    if _supports_checked_argument(DRISSIONPAGE_VERSION):
        target.check(checked=checked)
    else:
        target.check(uncheck=not checked)


def select(page, element, item: str, mode: str, delay_after: float):
    """按选项内容设置单选网页下拉框元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params item：要设置的网页下拉框元素的某一项的文本内容
    @params mode：查找项的匹配模式, 默认是模糊匹配
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    """
    _select_items(_resolve_element(page, element), [str(item)], mode, True)
    _sleep_after(delay_after)


def select_multiple(page, element, items, mode: str, append: bool, delay_after: float):
    """按选项内容设置多选网页下拉框元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params items：下拉框选项文本列表。
    @params mode：查找项的匹配模式, 默认是模糊匹配
    @params append：是否追加设置, 默认值为`False`
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    """
    if not isinstance(items, (list, tuple)):
        raise TypeError("items 必须是列表")
    _select_items(_resolve_element(page, element), [str(item) for item in items], mode, bool(append))
    _sleep_after(delay_after)


def select_by_index(page, element, index: int, delay_after: float):
    """按下标设置单选网页下拉框元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params index：要设置的单选网页下拉框元素的某一项下标值, 下标值从`0`开始
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    """
    normalized = int(index)
    if normalized < 0:
        raise ValueError("index 不能小于 0")
    result = _selector(_resolve_element(page, element)).by_index(normalized + 1)
    if result is False:
        raise IndexError(f"下拉框序号越界：{index}")
    _sleep_after(delay_after)


def select_multiple_by_index(page, element, indexes, append: bool, delay_after: float):
    """按下标设置多选网页下拉框元素

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params indexes：下拉框选项下标列表。
    @params append：是否追加设置, 默认值为`False`
    @params delay_after：执行成功后延迟执行时间, 默认时间为1s
    """
    if not isinstance(indexes, (list, tuple)):
        raise TypeError("indexes 必须是列表")
    selector = _selector(_resolve_element(page, element))
    if not append:
        selector.clear()
    for index in indexes:
        normalized = int(index)
        if normalized < 0 or selector.by_index(normalized + 1) is False:
            raise IndexError(f"下拉框序号越界：{index}")
    _sleep_after(delay_after)


def select_option(page, element, option: str, match_type: str):
    """选择下拉框选项。

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params option：要选择的下拉框选项。
    @params match_type：下拉框选项匹配方式。
    """
    modes = {"text": "exact", "value": "value", "index": "index"}
    mode = modes.get(str(match_type).strip().lower())
    if mode == "index":
        select_by_index(page, element, int(option) - 1, 0)
    elif mode:
        select(page, element, option, mode, 0)
    else:
        raise ValueError("match_type 只支持 text、value 或 index")
    return True


def get_select_options(page, element):
    """获取网页下拉框当前选中的值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return [
        (str(option.text), str(option.attr("value") or ""))
        for option in _options(_resolve_element(page, element))
        if option.states.is_selected
    ]


def get_all_select_items(page, element):
    """获取网页下拉框全部下拉选项

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return [str(option.text) for option in _options(_resolve_element(page, element))]


def get_selected_item(page, element):
    """获取网页下拉框当前选中的项

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return [
        str(option.text)
        for option in _options(_resolve_element(page, element))
        if option.states.is_selected
    ]


def set_attribute(page, element, name: str, value: str):
    """设置网页元素属性值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params name：元素属性名称
    @params value：要设置的元素值。
    """
    if not name:
        raise ValueError("属性名称不能为空")
    _resolve_element(page, element).set.attr(name, value)


def get_attribute(page, element, name: str):
    """获取网页元素属性值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params name：元素属性名称, 指定'absoluteUrl': 获取元素获取网页链接地址，并智能识别并补充地址前缀（http:// 或 https://）
    """
    if not name:
        raise ValueError("属性名称不能为空")
    return _resolve_element(page, element).attr(name)


def get_all_attributes(page, element):
    """获取网页元素的全部属性值

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return list(_resolve_element(page, element).attrs.items())


def get_bounding(page, element, to96dpi: bool, relative_to: str):
    """获取网页元素相对于屏幕或浏览器客户区左上角的位置

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params to96dpi：是否需要将边框属性转换成dpi为96的对应属性值
    @params relative_to：获取元素相对于屏幕或所在窗口的位置信息, 默认相对于屏幕
    """
    target = _resolve_element(page, element)
    relative = str(relative_to).strip().lower()
    if relative == "screen":
        left, top = target.rect.screen_location
    elif relative in {"viewport", "window"}:
        left, top = target.rect.viewport_location
    elif relative in {"page", "document"}:
        left, top = target.rect.location
    else:
        raise ValueError("relative_to 只支持 screen、viewport 或 page")
    width, height = target.rect.size
    scale = 1.0
    if to96dpi:
        scale = float(target.run_js("return window.devicePixelRatio || 1;"))
    return (left / scale, top / scale, width / scale, height / scale)


def extract_table(page, element):
    """获取当前元素所属表格的内容列表

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return _table_rows(_resolve_element(page, element), False)


def get_basetable_value(page, element, exclude_thead: bool):
    """获取批量数据抓取整个表格的内容列表

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params exclude_thead：表格数据抓取多页时，只保留第一页抓取结果的表头。默认 False，结果保留每页抓取的结果的表头（仅对表格元素生效）
    """
    return _table_rows(_resolve_element(page, element), bool(exclude_thead))


def screenshot(page, element, folder_path: str, filename: str):
    """对目标元素进行截图, 并将图片进行保存

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params folder_path：元素截图后图片需要保存的路径
    @params filename：截图后图片保存后的名称, 可为空, 为空时会根据当前时间自动生成文件名称, 注意文件名不能包含下列任何字符: \\ / : * ? " < > |
    """
    from . import db_file

    return db_file.screenshot_element(page, element, folder_path, filename)


def screenshot_to_clipboard(page, element):
    """对目标元素进行截图, 并将图片添加到剪切板中

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    from . import db_file

    return db_file.screenshot_element_to_clipboard(page, element)


def is_checked(page, element):
    """判断网页复选框元素是否被选中

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return bool(_resolve_element(page, element).states.is_checked)


def is_enabled(page, element):
    """判断网页元素是否可用

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    return bool(_resolve_element(page, element).states.is_enabled)


def is_displayed(page, element):
    """判断网页元素是否可见

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    """
    if isinstance(element, str):
        page = _page_context(page)
        found = page(element, timeout=1)
        return bool(found and found.states.is_displayed)
    return bool(_resolve_element(page, element).states.is_displayed)


def execute_javascript(page, element, code: str, argument, execution_world: str):
    """在当前元素上执行Javascript脚本 ```python \"\"\" function (element, args) { // element表示当前元素(HTML元素) // args表示输入的参数 return args; } \"\"\" ```

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params code：要执行的JS脚本，必须为javascript函数形式，如:
    @params argument：要传入到JS函数中的参数，必须为字符串，如果需要传入其他类型可以先将其转为JSON字符串形式
    @params execution_world：运行环境，支持值"ISOLATED"(插件环境) 或"MAIN"(网页环境)，默认为"ISOLATED"
    """
    target = _resolve_element(page, element)
    if str(execution_world).upper() not in {"ISOLATED", "MAIN"}:
        raise ValueError("execution_world 只支持 ISOLATED 或 MAIN")
    script = "function(argument){const action=(" + code + ");return action(this,argument);}"
    return target.run_js(script) if argument is None else target.run_js(script, argument)


def scroll_to(page, element, location: str, behavior: str, top: float, left: float, search_up: bool):
    """在当前网页指定的元素上滚动鼠标滚轮

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params location：滚动位置, 默认滚动到底部
    @params behavior：滚动效果, 默认平滑滚动
    @params top：滚动到指定位置的纵坐标
    @params left：滚动到指定位置的横坐标
    @params search_up：若当前元素无滚动条，是否向上搜索具有滚动条元素
    """
    target = _resolve_element(page, element)
    location = str(location)
    if location == "bottom":
        target.scroll.to_bottom()
    elif location == "top":
        target.scroll.to_top()
    elif location == "point":
        target.scroll.to_location(float(left), float(top))
    elif location == "oneScreen":
        target.scroll.down(target.rect.size[1])
    else:
        raise ValueError("location 只支持 bottom、top、point、oneScreen")


def drag_to(page, element, simulative: bool, behavior: str, top: float, left: float, delay_after: float, anchor, move_speed: str):
    """拖拽网页元素到指定位置

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params simulative：是否模拟人工拖拽, 默认值为True模拟人工
    @params behavior：滚动效果, 默认平滑滚动
    @params top：相对于当前元素中心的纵向位移
    @params left：相对于当前元素中心的横向位移
    @params delay_after：操作完成后的等待时间，单位为秒。
    @params anchor：锚点, 鼠标在拖拽元素中按下的位置以及偏移量元组, 可为 `None`, 默认值为 `None` 为 `None` 时默认在元素中心按下且无偏移量, 参数结构如下:
    @params move_speed：移动鼠标到指定坐标的速度, 默认瞬间移动到目标坐标
    """
    target = _resolve_element(page, element)
    durations = {"slow": 1.5, "middle": 0.8, "fast": 0.3}
    duration = durations.get(str(move_speed).lower(), 0.8)
    target.drag(float(left), float(top), duration=duration)
    _sleep_after(delay_after)


def upload(page, element, file_names, simulative: bool, clipboard_input: bool, dialog_timeout: float, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float):
    """上传文件

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params file_names：要上传文件完整路径; 如果需要多文件上传, 输入完整路径数组，比如: ["C:\test.txt","C:\text1.txt"]
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`False`
    @params clipboard_input：是否使用剪切板输入文件路径
    @params dialog_timeout：点击上传按钮后，等待文件选择框的最大时间, 默认为20s
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔(仅模拟输入有效, 对影刀浏览器该参数无效)，默认为50ms
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    """
    from . import db_file

    return db_file.upload(page, element, file_names, not bool(simulative))


def download(page, element, file_folder: str, file_name: str, overwrite: bool, wait_complete: bool, wait_complete_timeout: float, simulative: bool, clipboard_input: bool, dialog_timeout: float, force_ime_ENG: bool, send_key_delay: float, focus_timeout: float):
    """下载文件

    @params page：DrissionPage 页面对象。
    @params element：网页元素对象或定位表达式。
    @params file_folder：保存下载文件的文件夹
    @params file_name：保存文件名, 为None时, 使用下载资源默认文件名, 若无默认文件名则自动为下载资源生成不重复的文件名
    @params overwrite：指定当保存文件夹下已存在同名文件时要执行的操作, True: 覆盖; False: 自动添加后缀; 默认值为`True`
    @params wait_complete：是否等待下载完成，默认为True
    @params wait_complete_timeout：等待下载超时时间，单位(秒)
    @params simulative：模拟输入: 通过模拟人工的方式触发输入事件; 非模拟输入(自动化接口输入): 调用元素自身实现的自动化接口输入; 默认值为`False`
    @params clipboard_input：是否使用剪切板输入文件路径
    @params dialog_timeout：点击上传按钮后，等待文件选择框的最大时间, 默认为20s
    @params force_ime_ENG：使用模拟输入时会自动切换当前输入法为英文输入状态, 以避免输入法造成的输入错误问题。存在不常见的输入法切换英文输入状态不成功的情况, 需要指定强制加载美式键盘(ENG), 确保模拟输入不受中文输入法影响, 默认值为`False`
    @params send_key_delay：两次按键之间的时间间隔，默认为50ms
    @params focus_timeout：焦点超时时间(获取焦点和输入操作的间隔), 默认为1000ms
    """
    from . import db_file

    return db_file.download(
        page,
        element,
        file_folder,
        file_name,
        overwrite,
        wait_complete,
        wait_complete_timeout,
        not bool(simulative),
    )


def wait_element(page, locator: str, timeout: float):
    """等待并返回网页元素。

    @params page：DrissionPage 页面对象。
    @params locator：元素定位表达式。
    @params timeout：等待超时时间，单位为秒。
    """
    return _find(_page_context(page), locator, timeout)
