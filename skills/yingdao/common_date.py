import logging
from typing import Any, MutableMapping

import xbot_visual

logger = logging.getLogger(__name__)


def _get_required_text(args: MutableMapping[str, Any], name: str, default: str) -> str:
    """读取并校验文本参数。"""
    value = args.get(name, default)
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"参数 {name} 必须是非空字符串")
    return value


def main(args: MutableMapping[str, Any]) -> None:
    """
    按传入的日期格式返回所选的常用日期。

    输入参数：
    - humanized_string：常用日期名称，默认“今日日期”
    - formatting_string：Arrow 日期格式，例如 YYYY-MM-DD
    - without_zeros：是否去掉月、日前面的零

    输出参数：
    - formatted_string：格式化后的日期字符串
    """
    if args is None:
        raise ValueError("args 不能为空")

    humanized_string = _get_required_text(args, "humanized_string", "今日日期")
    formatting_string = _get_required_text(args, "formatting_string", "YYYY-MM-DD")
    without_zeros = args.get("without_zeros", False)
    if not isinstance(without_zeros, bool):
        raise TypeError("参数 without_zeros 必须是布尔值")

    try:
        formatted_string = xbot_visual.process.run(
            process="xbot_extensions.shadowbot_datatime.process2",
            package=__name__,
            inputs={
                "humanized_string": humanized_string,
                "formatting_string": formatting_string,
                "without_zeros": without_zeros,
            },
            outputs=["formatted_string"],
            _block=("常用日期-Denny", 1, "常用日期"),
        )
    except Exception:
        logger.exception("获取常用日期失败")
        raise

    args["formatted_string"] = formatted_string
