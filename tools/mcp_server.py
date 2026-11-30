"""MCP 工具服务：把疲劳分析能力暴露给 AgentArts 中的智能体调用。

运行： python tools/mcp_server.py
在 AgentArts 中把本服务注册为自定义工具后，主控 Agent 即可调用 analyze_fatigue。
"""

from __future__ import annotations

import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from mcp.server.fastmcp import FastMCP
from typing import List
from perception.fatigue_metric import (
    perclos, blink_rate, blink_duration, fuse_score, fatigue_level,
    confidence_and_review,
)
from perception.behavior import detect_behavior

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("mcp_server")

mcp = FastMCP("antu-yanzhi")


@mcp.tool()
def analyze_fatigue(
    ear_series: List[float],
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
        含疲劳等级、评分、置信度、是否需人工复核与可解释证据的字典。
    """
    if not ear_series or fps <= 0:
        return {"ok": False, "reason": "数据不足，请提供有效的 EAR 序列与帧率"}
    pc = perclos(ear_series)
    br = blink_rate(ear_series, fps)
    bd = blink_duration(ear_series, fps)
    score = fuse_score(pc, br, yawn_freq)
    level = fatigue_level(score)
    confidence, needs_review = confidence_and_review(score)
    return {
        "ok": True,
        "level": level,
        "score": round(score, 3),
        "confidence": confidence,
        "needs_review": needs_review,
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
def detect_behavior_mcp(
    ear_series: List[float] = [],
    phone_detected: bool = False,
    phone_duration_sec: float = 0.0,
    smoke_detected: bool = False,
    smoke_duration_sec: float = 0.0,
    gaze_off_ratio: float = 0.0,
    gaze_off_duration_sec: float = 0.0,
    passenger_talking: bool = False,
    passenger_talk_duration_sec: float = 0.0,
    yawn_freq: float = 0.0,
) -> dict:
    """识别打电话、抽烟、闭眼、视线偏离、乘客交谈、频繁哈欠等分心行为。

    Args:
        ear_series: 逐帧 EAR 序列，用于闭眼判定。
        phone_detected: 是否检测到手机目标。
        phone_duration_sec: 手机目标持续秒数。
        smoke_detected: 是否检测到香烟/烟雾目标。
        smoke_duration_sec: 香烟目标持续秒数。
        gaze_off_ratio: 视线偏离帧占比(0~1)。
        gaze_off_duration_sec: 视线偏离持续秒数。
        passenger_talking: 是否检测到驾驶员转向乘客并伴随唇部运动。
        passenger_talk_duration_sec: 乘客交谈持续秒数。
        yawn_freq: 窗口内打哈欠次数。

    Returns:
        含综合行为名、是否危险、证据与明细列表的字典。
    """
    return detect_behavior(
        ear_series=ear_series,
        phone_detected=phone_detected,
        phone_duration_sec=phone_duration_sec,
        smoke_detected=smoke_detected,
        smoke_duration_sec=smoke_duration_sec,
        gaze_off_ratio=gaze_off_ratio,
        gaze_off_duration_sec=gaze_off_duration_sec,
        passenger_talking=passenger_talking,
        passenger_talk_duration_sec=passenger_talk_duration_sec,
        yawn_freq=yawn_freq,
    )


@mcp.tool()
def decide_alert(level: str, dangerous_behavior: bool = False, needs_review: bool = False) -> dict:
    """根据疲劳等级与是否存在危险行为，返回分级预警处置策略。

    Args:
        level: 疲劳等级（正常 / 轻度疲劳 / 中度疲劳 / 重度疲劳）。
        dangerous_behavior: 是否检测到危险分心行为（打电话 / 抽烟等）。
        needs_review: 上游是否要求人工复核。

    Returns:
        含处置动作、紧急度、是否上报车队与理由的字典。
    """
    strategies = {
        "正常": {
            "action": "none",
            "message": "状态正常，持续监测",
            "urgency": "low",
            "notify_fleet": False,
        },
        "轻度疲劳": {
            "action": "voice",
            "message": "语音提醒：请注意休息",
            "urgency": "low",
            "notify_fleet": False,
        },
        "中度疲劳": {
            "action": "voice+vibrate+service_area",
            "message": "声光+震动预警，并推荐就近服务区",
            "urgency": "medium",
            "notify_fleet": False,
        },
        "重度疲劳": {
            "action": "alarm+fleet_report",
            "message": "强制靠边休息，声光告警并上报车队调度中心",
            "urgency": "critical",
            "notify_fleet": True,
        },
    }
    result = strategies.get(level, {
        "action": "manual_review",
        "message": "等级无法识别，转人工复核",
        "urgency": "low",
        "notify_fleet": False,
    })

    if dangerous_behavior and result["action"] == "none":
        result = dict(result)
        result["action"] = "voice"
        result["message"] = "检测到分心行为，语音提醒驾驶员"
        result["urgency"] = "medium"

    if needs_review:
        result = dict(result)
        if result["action"] == "alarm+fleet_report":
            result["action"] = "voice+vibrate+service_area"
            result["urgency"] = "medium"
            result["notify_fleet"] = False
        result["message"] = "(待人工复核) " + result["message"]

    result["reason"] = (
        f"依据 DMS 分级处置规范（level={level}, dangerous_behavior={dangerous_behavior}, "
        f"needs_review={needs_review}）"
    )
    return result


if __name__ == "__main__":
    mcp.run(transport="stdio")
