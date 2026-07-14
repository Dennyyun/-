# 影刀可视化指令配置清单

## 使用约定

- 底层实现使用 `db_browser`、`db_element`、`db_cookie`、`db_file`、`db_network`。
- 网页对象和元素对象的输出类型设置为“任意类型”，并直接传给下一条 DrissionPage 指令。
- 不要把单个网页对象直接交给影刀“打印日志”；调试时使用代码模块里的 `xbot.print`，或先获取标题、网址。
- Python 公开函数没有默认参数，表中的默认值需要在可视化子流程输入端设置。
- 所有子流程使用“调用模块”调用明确函数，不增加统一 `operation` 分发器。

## 第一批三个样板

### 打开网页

- 模块与函数：`db_browser.open_page`
- 输入：`url`，字符串，必填。
- 输出：`web_page`，任意类型。
- 验收：输出应为 `MixTab`，可以直接传给“获取网页标题”。

### 获取已打开网页对象

- 输入：`match_type`，字符串，取值为 `current`、`title`、`url`，默认 `current`。
- 输入：`match_value`，字符串，默认空字符串。
- 输入：`port`，整数或空值，默认空值。
- 输出：`web_page`，任意类型。

分支规则：

- `port` 非空时调用 `db_browser.get_page(title, url, port)`。
- `port` 为空且 `match_type=current` 时调用 `db_browser.get_active_page()`。
- `port` 为空且 `match_type=title` 时调用 `db_browser.get_page_by_title(match_value)`。
- `port` 为空且 `match_type=url` 时调用 `db_browser.get_page_by_url(match_value)`。
- `title` 模式把 `match_value` 传给 `title`，`url` 模式把它传给 `url`，另一项传空字符串。

### 获取网页标题

- 模块与函数：`db_browser.get_title`
- 输入：`page`，任意类型，必填。
- 输出：`title`，字符串。
- 验收：可以把 `title` 交给影刀“打印日志”。

## 高频指令

| 指令名称 | 模块与函数 | 输入及可视化默认值 | 输出 |
| --- | --- | --- | --- |
| 打开网页 | `db_browser.open_page` | `url` 必填 | `web_page`：任意类型 |
| 高级打开网页 | `db_browser.open_page_with_options` | `url` 必填；`chrome_path=""`；`profile_path=""`；`port=""`；`command_line_args=""` | `web_page`：任意类型 |
| 获取已打开网页对象 | 按上述分支调用四个获取函数 | `match_type="current"`；`match_value=""`；`port=""` | `web_page`：任意类型 |
| 跳转网页 | `db_browser.navigate` | `page`；`url` | 无 |
| 获取网页标题 | `db_browser.get_title` | `page` | `title`：字符串 |
| 获取网页地址 | `db_browser.get_url` | `page` | `url`：字符串 |
| 等待网页加载完成 | `db_browser.wait_load_completed` | `page`；`timeout=20` | 无 |
| 关闭网页 | `db_browser.close` | `page` | 无 |
| 执行 JavaScript | `db_browser.execute_javascript` | `page`；`code`；`argument=None`；`execution_world="MAIN"` | `result`：任意类型 |
| 查找元素 | `db_element.find_element` | `page`；`locator`；`timeout=20` | `element`：任意类型 |
| 查找多个元素 | `db_element.find_elements` | `page`；`locator`；`timeout=20` | `elements`：列表 |
| 等待元素出现 | `db_element.wait_appear` | `page`；`element`；`timeout=20` | `appeared`：布尔值 |
| 等待元素消失 | `db_element.wait_disappear` | `page`；`element`；`timeout=20` | `disappeared`：布尔值 |
| 点击元素 | `db_element.click_element` | `page`；`element` | 无 |
| 双击元素 | `db_element.double_click_element` | `page`；`element` | 无 |
| 输入文本 | `db_element.input_text` | `page`；`element`；`text` | 无 |
| 获取元素文本 | `db_element.get_element_text` | `page`；`element` | `text`：字符串 |
| 获取 Cookie 列表 | `db_cookie.get_cookies` | `page`；`url=""`；`name=""`；`domain=""`；`path=""`；`secure=None`；`session=None` | `cookies`：列表 |
| 设置 Cookie | `db_cookie.set_cookie` | `page`；`url`；`name`；`value`；`session_cookie=True`；`expires=100`；`domain=""`；`path=""`；`http_only=False`；`secure=False` | 无 |
| 删除 Cookie | `db_cookie.remove_cookie` | `page`；`url=""`；`name`；`domain=""`；`path=""` | 无 |
| 上传文件 | `db_file.upload` | `page`；`element`；`file_names`；`by_js=False` | 无 |
| 下载文件 | `db_file.download` | `page`；`element`；`file_folder`；`file_name=""`；`overwrite=True`；`wait_complete=True`；`wait_complete_timeout=300`；`by_js=False` | `file_path`：字符串 |
| 网页截图 | `db_file.screenshot_page` | `page`；`folder_path`；`file_name=""`；`full_page=True` | `file_path`：字符串 |
| 开始监听网络 | `db_network.start_monitor_network` | `page`；`url=""`；`use_wildcard=False`；`resource_type="All"` | 无 |
| 获取网络响应 | `db_network.get_responses` | `page`；`url=""`；`use_wildcard=False`；`resource_type="All"` | `responses`：列表 |
| 停止监听网络 | `db_network.stop_monitor_network` | `page` | 无 |

## 并发约束

- 单流程或低并发可以使用 `open_page(url)`。
- 并发任务使用 `open_page_with_options()`，每个任务分配不同的端口和 Profile 目录。
- 不允许多个 Chrome 进程同时占用同一个 Profile。
- 每个并发任务使用独立的下载和截图目录。
- 剪贴板输入、截图到剪贴板、系统上传/保存对话框不纳入指令集。

## Studio 创建顺序

1. 在影刀项目中创建 `db_element`、`db_cookie`、`db_file`、`db_network` 四个代码模块。
2. 先创建“打开网页”“获取已打开网页对象”“获取网页标题”三个可视化子流程。
3. 验证 `MixTab` 可以在三个流程间直接传递，日志只打印标题字符串。
4. 样板通过后，按高频指令表创建其余子流程。
5. 可视化流程启用影刀错误处理，不把 Python 异常转换为空结果。
