"""把测试通过的 DrissionPage 模块安全同步到影刀代码项目。"""

from __future__ import annotations

import argparse
import logging
import os
import tempfile
from dataclasses import dataclass
from pathlib import Path
from typing import Sequence

LOGGER = logging.getLogger(__name__)
TARGET_ENV_NAME = "SHADOWBOT_XBOT_ROBOT_DIR"
RUNTIME_MODULE_NAMES = (
    "db_browser.py",
    "db_element.py",
    "db_cookie.py",
    "db_file.py",
    "db_network.py",
)
SOURCE_ROOT = Path(__file__).resolve().parents[1]
FUTURE_IMPORT = "from __future__ import annotations"
RUNTIME_HEADER = """# 使用提醒:
# 1. xbot包提供软件自动化、数据表格、Excel、日志、AI等功能
# 2. package包提供访问全局变量、资源文件等影刀项目数据
# 3. 当此模块作为流程独立运行时执行main函数
# 4. 可视化流程中可以通过\"调用模块\"指令使用公开函数
# 5. 此文件由 skills/yingdao 源码同步，请勿在运行目录直接维护业务逻辑

import xbot
from xbot import print, sleep
from . import package
from .package import variables as glv


def main(args):
    pass


"""


@dataclass(frozen=True)
class RuntimeChange:
    """单个影刀运行模块的同步状态。"""

    name: str
    target_path: Path
    content: str
    status: str


def _remove_future_import(source: str) -> str:
    """移除运行模块中不能位于影刀官方头部之后的 future 导入。"""
    lines = source.replace("\r\n", "\n").splitlines()
    for index, line in enumerate(lines):
        if not line.strip():
            continue
        if line.strip() == FUTURE_IMPORT:
            del lines[index]
        break
    return "\n".join(lines).lstrip("\n")


def render_runtime_module(source: str) -> str:
    """生成包含影刀官方模块结构的可运行源码。"""
    body = _remove_future_import(source).rstrip()
    return f"{RUNTIME_HEADER}{body}\n"


def _source_module_paths() -> list[Path]:
    """返回需要同步的五个源码模块。"""
    paths = [SOURCE_ROOT / name for name in RUNTIME_MODULE_NAMES]
    missing = [str(path) for path in paths if not path.is_file()]
    if missing:
        raise FileNotFoundError(f"缺少源码模块：{', '.join(missing)}")
    return paths


def resolve_target_path() -> Path:
    """从环境变量获取影刀运行目录。"""
    raw_path = os.environ.get(TARGET_ENV_NAME, "").strip()
    if not raw_path:
        raise RuntimeError(f"请先设置环境变量 {TARGET_ENV_NAME}")
    return Path(raw_path).expanduser().resolve()


def validate_target_path(target: Path) -> None:
    """验证目标确实是影刀 xbot_robot 代码项目。"""
    if not target.is_dir():
        raise NotADirectoryError(f"影刀运行目录不存在：{target}")
    if target.name.casefold() != "xbot_robot":
        raise ValueError(f"目标目录必须名为 xbot_robot：{target}")
    required_files = (target / "package.py", target / "package.json")
    missing = [str(path) for path in required_files if not path.is_file()]
    if missing:
        raise ValueError(f"目标不是完整影刀代码项目，缺少：{', '.join(missing)}")


def collect_changes(target: Path) -> list[RuntimeChange]:
    """比较源码真源和影刀运行目录。"""
    changes: list[RuntimeChange] = []
    for source_path in _source_module_paths():
        target_path = target / source_path.name
        content = render_runtime_module(source_path.read_text(encoding="utf-8"))
        if not target_path.exists():
            status = "missing"
        elif target_path.read_text(encoding="utf-8") == content:
            status = "current"
        else:
            status = "different"
        changes.append(RuntimeChange(source_path.name, target_path, content, status))
    return changes


def _write_runtime_module(change: RuntimeChange) -> None:
    """使用同目录临时文件原子替换单个运行模块。"""
    temporary_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            newline="\n",
            prefix=f".{change.name}.",
            suffix=".tmp",
            dir=change.target_path.parent,
            delete=False,
        ) as temporary_file:
            temporary_file.write(change.content)
            temporary_path = Path(temporary_file.name)
        temporary_path.replace(change.target_path)
    except Exception:
        if temporary_path is not None and temporary_path.exists():
            temporary_path.unlink()
        raise


def synchronize(
    target: Path,
    apply_changes: bool,
    studio_closed: bool,
) -> list[RuntimeChange]:
    """展示同步差异，并在明确确认后写入运行目录。"""
    validate_target_path(target)
    changes = collect_changes(target)
    pending = [change for change in changes if change.status != "current"]

    for change in changes:
        status_text = {
            "current": "已同步",
            "different": "待更新",
            "missing": "待新增",
        }[change.status]
        LOGGER.info("%s：%s", status_text, change.target_path)

    if not apply_changes:
        LOGGER.info("仅检查差异，未写入任何文件；待同步模块数：%d", len(pending))
        return changes
    if not studio_closed:
        raise RuntimeError(
            "写入前必须关闭 ShadowBot Studio，并传入 --confirm-studio-closed"
        )

    for change in pending:
        _write_runtime_module(change)
        LOGGER.info("同步完成：%s", change.target_path)
    return changes


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--apply",
        action="store_true",
        help="实际写入运行目录；默认仅展示差异",
    )
    parser.add_argument(
        "--confirm-studio-closed",
        action="store_true",
        help="确认 ShadowBot Studio 已关闭",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """同步脚本命令行入口。"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    args = _build_parser().parse_args(argv)
    try:
        target = resolve_target_path()
        synchronize(target, args.apply, args.confirm_studio_closed)
    except (OSError, RuntimeError, ValueError) as exc:
        LOGGER.error("同步失败：%s", exc)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
