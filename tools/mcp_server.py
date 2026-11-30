"""MCP 工具服务：把疲劳分析能力暴露给 AgentArts 中的智能体调用。

运行： python tools/mcp_server.py
在 AgentArts 中把本服务注册为自定义工具后，主控 Agent 即可调用 analyze_fatigue。
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.fastmcp import FastMCP
from perception.fatigue_metric import (
    perclos, blink_rate, blink_duration, fuse_score, fatigue_level,
)

mcp = FastMCP("antu-yanzhi")


@mcp.tool()
def analyze_fatigue(
    ear_series: list[float],
    fps: float,
    yawn_freq: float = 0.0,
    window_seconds: float = 60.0,
) -> dict:
    """分析驾驶员疲劳状态。

    Args:
        ear_series: 逐帧眼睛纵横比(EAR)序列。
        fps: 视频帧率。
        yawn_freq: 窗口内打哈欠次数。
        window_seconds: 评估窗口秒数。

    Returns:
        含疲劳等级、评分与可解释证据的字典。
    """
    if not ear_series or fps <= 0:
        return {"ok": False, "reason": "数据不足，请提供有效的 EAR 序列与帧率"}
    pc = perclos(ear_series)
    br = blink_rate(ear_series, fps)
    bd = blink_duration(ear_series, fps)
    score = fuse_score(pc, br, yawn_freq)
    level = fatigue_level(score)
    return {
        "ok": True,
        "level": level,
        "score": round(score, 3),
        "metrics": {
            "perclos": round(pc, 3),
            "blink_rate_per_min": round(br, 1),
            "max_eye_closed_sec": round(bd, 2),
            "yawn_freq": yawn_freq,
        },
        "evidence": (
            f"{int(window_seconds)}秒窗口内 PERCLOS={pc:.1%}，"
            f"眨眼率={br:.1f}次/分，最长闭眼{bd:.1f}秒，"
            f"打哈欠{int(yawn_freq)}次，综合判定为{level}。"
        ),
    }


@mcp.tool()
def decide_alert(level: str) -> dict:
    """根据疲劳等级匹配预警处置策略。"""
    strategies = {
        "正常": {"action": "none", "message": "状态正常，持续监测"},
        "轻度疲劳": {"action": "voice", "message": "语音提醒：请注意休息"},
        "中度疲劳": {"action": "voice+vibrate+service_area", "message": "声光+震动预警，并推荐就近服务区"},
        "重度疲劳": {"action": "alarm+fleet_report", "message": "强制靠边休息并上报车队调度中心"},
    }
    return strategies.get(level, {"action": "unknown", "message": "等级无法识别，转人工复核"})


if __name__ == "__main__":
    mcp.run(transport="stdio")
