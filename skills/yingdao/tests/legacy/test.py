import logging
import time
import urllib.request
from pathlib import Path
from typing import Any

from DrissionPage import Chromium
from regex import T


def get_active():
    browser =Chromium(addr_or_opts=9222).latest_tab
    tab=browser.get(url="https://map.baidu.com/@12597630,2570052,13z")
    
    print(tab)


if __name__ == "__main__":
    get_active()