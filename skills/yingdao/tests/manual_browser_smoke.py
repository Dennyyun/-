"""手动验证真实浏览器打开和标题读取。"""

import logging

from skills.yingdao import db_browser

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

web_page = db_browser.open_page("https://www.baidu.com")
title = db_browser.get_title(web_page)
logger.info("网页标题：%s", title)
