# 影刀 DrissionPage 指令模块

## 调用方式

每个影刀指令直接调用对应 `db_*.py` 模块函数，不使用统一的 `main.py`、
`operation` 分发器或 `dp_*` 转发层。公开函数参数不使用类型注解和默认值，
同文件内的私有实现保留完整类型注解。

例如打开网页：

```python
from yingdao.db_browser import open_page

web_page = open_page("www.baidu.com")
```

该调用使用 DrissionPage 默认配置，不需要在影刀中填写 Chrome 路径、Profile 或端口。
需要指定浏览器配置时，调用独立的高级函数：

```python
from yingdao.db_browser import open_page_with_options

web_page = open_page_with_options(
    "https://www.baidu.com",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"H:\Chrome Data\User Data\Profile 1",
    9333,
    ["--disable-gpu", "--window-size=1280,900"],
)
```

`profile_path` 可以直接传入 `Default` 或 `Profile 1` 等具体 Profile 目录。
拆分为两个函数是为了避免影刀把多个默认参数错误识别成必填输入框。

同一个 Profile 不应同时被多个 Chrome 进程占用。复用同一浏览器时使用相同端口；不同 Profile
并发时需要使用不同端口。

## 获取已打开的网页对象

三个入口对应影刀指令中的三种匹配方式：

```python
from yingdao.db_browser import get_active_page, get_page_by_title, get_page_by_url

# 匹配当前选中的网页，不需要输入参数
web_page = get_active_page()

# 根据标题匹配
web_page = get_page_by_title("百度一下")

# 根据网址匹配
web_page = get_page_by_url("baidu.com")
```

需要从指定调试端口获取网页时，继续使用 `get_page(title, url, port)`。

获取默认浏览器中的全部标签页：

```python
from yingdao.db_browser import get_all_pages

web_pages = get_all_pages()
```

## 稳定优先的组合接口

没有逐个复刻影刀 Web 接口，而是合并为少量稳定入口：

```python
from yingdao.db_browser import handle_javascript_dialog
from yingdao.db_element import (
    double_click_element,
    get_element_html,
    get_element_text,
    hover_element,
    select_option,
    set_checkbox,
)
from yingdao.db_file import screenshot_element, screenshot_page

text = get_element_text(web_page, element)
html = get_element_html(web_page, element)
double_click_element(web_page, element)
hover_element(web_page, element)
set_checkbox(web_page, element, True)
select_option(web_page, select_element, "广东省", "text")
dialog_text = handle_javascript_dialog(web_page, "accept", "", 20)
page_image = screenshot_page(web_page, r"C:\screens", "page.png", True)
element_image = screenshot_element(
    web_page,
    element,
    r"C:\screens",
    "element.png",
)
```

`select_option()` 的 `match_type` 支持 `text`、`value`、`index`，`option` 可以传入单值或列表。
`handle_javascript_dialog()` 的 `action` 支持 `accept`、`dismiss`、`get_text`。

剪贴板输入、截图到剪贴板和系统上传/保存对话框依赖全局桌面状态，并发时容易互相干扰，当前不作为公开接口。

## 浏览器模块运行文件

部署浏览器指令时，以下文件放在同一 Python 包目录中：

- `__init__.py`：Python 包标记。
- `db_browser.py`：影刀公开的浏览器指令。
- `db_cookie.py`：影刀公开的 Cookie 指令。
- `db_element.py`：影刀公开的元素指令。
- `db_file.py`：影刀公开的上传下载指令。
- `db_network.py`：影刀公开的网络监听指令。

调用链只有一层：`影刀 -> db_* -> DrissionPage`。

影刀运行目录中的代码模块需要保留官方结构：

```python
import xbot
from xbot import print, sleep
from . import package
from .package import variables as glv


def main(args):
    pass
```

`main(args)` 仅用于直接运行代码模块。通过“调用模块”选择 `open_page`、
`get_active_page` 等公开函数时，不经过 `main(args)`，也不使用统一分发器。

`xbot.print(web_page)` 可以显示 `MixTab` 的对象信息。影刀可视化“打印日志”对单个
`MixTab` 存在兼容问题，因此应先调用 `get_title()` 或 `get_url()` 再打印。

浏览器加载调用同时兼容影刀常见的 DrissionPage `4.1.1.4` 和 `4.2+`：旧版使用
`show_errmsg`，新版使用 `raise_err`，无需修改影刀内置版本。

调用示例：

```python
from yingdao.db_browser import get_title, navigate
from yingdao.db_element import click_element, find_element, input_text

navigate(web_page, "https://example.com")
keyword = find_element(web_page, "#keyword", 10)
input_text(web_page, keyword, "搜索内容")
click_element(web_page, "#submit")
title = get_title(web_page)
```

## 其他文件

- `common_date.py`：独立的影刀常用日期模块，不是浏览器模块依赖。
- `code.activities.xml`：影刀 API 索引和重构参考，不参与运行。
- `code.activities_web.xml`：影刀 Web API 索引和覆盖审计依据，不参与运行。
- `tests/`：自动化测试，不需要部署到影刀。
- `tests/manual_browser_smoke.py`：需要真实浏览器的手动冒烟脚本。
- `tests/legacy/`：早期实验脚本和旧分发器，仅作历史参考。
- `VISUAL_COMMANDS.md`：可视化样板和高频指令的 Studio 输入输出清单。
- `scripts/sync_shadowbot.py`：只同步五个 Python 运行模块的安全同步工具。

## 同步到影刀项目

先设置影刀运行目录环境变量，再执行只读差异检查：

```powershell
$env:SHADOWBOT_XBOT_ROBOT_DIR = "C:\path\to\your\xbot_robot"
python -m skills.yingdao.scripts.sync_shadowbot
```

确认差异并关闭 ShadowBot Studio 后，才执行实际同步：

```powershell
python -m skills.yingdao.scripts.sync_shadowbot --apply --confirm-studio-closed
```

同步工具不会修改 `package.json`、`.pybx`、`.flow.json` 或 `module1.py`。

## 运行测试

在项目根目录执行：

```powershell
python -m unittest discover -s skills\yingdao\tests -p "test_*.py"
```
