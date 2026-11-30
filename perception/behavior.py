"""行为识别规则模块：分心行为判定（打电话 / 抽烟 / 闭眼 / 视线偏离 / 哈欠 / 乘客交谈）。

设计原则与 fatigue_metric.py 一致：确定性、可解释、无第三方依赖。
输入是上游视觉模型（YOLO / dlib / MediaPipe）给出的结构化结果，
本模块只做规则判定并输出可解释证据，不做图像推理。

阈值来源：
- 手机通话：手部靠近耳部 + 手机目标框，持续 ≥ 1.5s（参考 NHTSA 分心驾驶定义）
- 抽烟：手部靠近嘴部 + 香烟/烟雾目标框，持续 ≥ 1.0s
- 视线偏离：头部姿态角 yaw 或 pitch 超出 ±25°，持续 ≥ 2s
- 闭眼：沿用 PERCLOS 判定，窗口内闭眼帧 ≥ 30%
- 哈欠：窗口内 ≥ 2 次
- 乘客交谈：检测到面部朝向副驾 + 唇部运动，持续 ≥ 2s
"""

from __future__ import annotations

from typing import Iterable

# EAR_THRESHOLD 从 fatigue_metric 引用 → fatigue_metric 又从 config.settings 读 → 三层单一来源
from perception.fatigue_metric import EAR_THRESHOLD
import config as _config

# ---------- 行为判定阈值：全部从 config.settings 读 ----------
PHONE_MIN_DURATION: float = _config.settings.PHONE_MIN_DURATION
SMOKE_MIN_DURATION: float = _config.settings.SMOKE_MIN_DURATION
GAZE_OFF_MIN_DURATION: float = _config.settings.GAZE_OFF_MIN_DURATION
TALK_PASSENGER_MIN_DURATION: float = _config.settings.TALK_PASSENGER_MIN_DURATION
CLOSED_RATIO_THRESHOLD: float = _config.settings.CLOSED_RATIO_THRESHOLD
YAWN_FREQ_THRESHOLD: float = float(_config.settings.YAWN_FREQ_THRESHOLD)
GAZE_OFF_RATIO_THRESHOLD: float = _config.settings.GAZE_OFF_RATIO_THRESHOLD


def detect_behavior(
    ear_series: Iterable[float] = (),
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
    """综合多源信号判定分心行为。

    Args:
        ear_series: 逐帧 EAR 序列，用于闭眼判定。
        phone_detected: 视觉模型是否检测到手机目标。
        phone_duration_sec: 手机目标持续时长（秒）。
        smoke_detected: 视觉模型是否检测到香烟/烟雾目标。
        smoke_duration_sec: 香烟目标持续时长（秒）。
        gaze_off_ratio: 视线偏离视野的帧占比（0~1）。
        gaze_off_duration_sec: 视线偏离最短持续时长（秒）。
        passenger_talking: 是否检测到驾驶员转向乘客并伴随唇部运动。
        passenger_talk_duration_sec: 该行为持续时长（秒）。
        yawn_freq: 评估窗口内打哈欠次数。

    Returns:
        dict: name / dangerous / confidence / evidence / behaviors。
    """
    series = list(ear_series)
    behaviors = []

    closed_ratio = (
        sum(1 for v in series if v < EAR_THRESHOLD) / len(series)
        if series else 0.0
    )

    # 1) 打电话
    if phone_detected and phone_duration_sec >= PHONE_MIN_DURATION:
        behaviors.append({
            "name": "打电话",
            "dangerous": True,
            "confidence": 0.88,
            "evidence": f"手机目标框持续 {phone_duration_sec:.1f}s（≥{PHONE_MIN_DURATION}s），手部靠近耳部区域",
        })

    # 2) 抽烟
    if smoke_detected and smoke_duration_sec >= SMOKE_MIN_DURATION:
        behaviors.append({
            "name": "抽烟",
            "dangerous": True,
            "confidence": 0.82,
            "evidence": f"香烟/烟雾目标持续 {smoke_duration_sec:.1f}s（≥{SMOKE_MIN_DURATION}s），手部靠近嘴部",
        })

    # 3) 长时间闭眼
    if closed_ratio >= CLOSED_RATIO_THRESHOLD:
        behaviors.append({
            "name": "长时间闭眼",
            "dangerous": True,
            "confidence": 0.92,
            "evidence": f"窗口内闭眼帧占比 {closed_ratio:.0%}（≥{CLOSED_RATIO_THRESHOLD:.0%}）",
        })

    # 4) 视线偏离
    if gaze_off_ratio >= GAZE_OFF_RATIO_THRESHOLD or gaze_off_duration_sec >= GAZE_OFF_MIN_DURATION:
        source = (
            f"持续{gaze_off_duration_sec:.1f}s"
            if gaze_off_duration_sec >= GAZE_OFF_MIN_DURATION
            else f"帧占比{gaze_off_ratio:.0%}"
        )
        behaviors.append({
            "name": "视线偏离",
            "dangerous": True,
            "confidence": 0.75,
            "evidence": f"视线偏离检测{source}（帧占比阈值≥{GAZE_OFF_RATIO_THRESHOLD:.0%}或时长≥{GAZE_OFF_MIN_DURATION}s）",
        })

    # 5) 与乘客交谈
    if passenger_talking and passenger_talk_duration_sec >= TALK_PASSENGER_MIN_DURATION:
        behaviors.append({
            "name": "与乘客交谈",
            "dangerous": False,
            "confidence": 0.70,
            "evidence": f"驾驶员朝向副驾并伴随唇部运动，持续 {passenger_talk_duration_sec:.1f}s（≥{TALK_PASSENGER_MIN_DURATION}s）",
        })

    # 6) 频繁哈欠
    if yawn_freq >= YAWN_FREQ_THRESHOLD:
        behaviors.append({
            "name": "频繁哈欠",
            "dangerous": False,
            "confidence": 0.80,
            "evidence": f"窗口内打哈欠 {int(yawn_freq)} 次（≥{YAWN_FREQ_THRESHOLD} 次）",
        })

    if not behaviors:
        return {
            "name": "无异常行为",
            "dangerous": False,
            "confidence": 0.90,
            "evidence": "未检测到分心目标，视线与眼部状态正常",
            "behaviors": [],
        }

    dangerous = any(b["dangerous"] for b in behaviors)
    primary = next((b for b in behaviors if b["dangerous"]), behaviors[0])
    return {
        "name": primary["name"] + (" 等" if len(behaviors) > 1 else ""),
        "dangerous": dangerous,
        "confidence": round(max(b["confidence"] for b in behaviors), 2),
        "evidence": "；".join(b["evidence"] for b in behaviors),
        "behaviors": behaviors,
    }


if __name__ == "__main__":
    print(detect_behavior(
        ear_series=[0.30] * 10 + [0.10] * 5,
        phone_detected=True,
        phone_duration_sec=2.0,
        smoke_detected=True,
        smoke_duration_sec=1.2,
        passenger_talking=True,
        passenger_talk_duration_sec=2.5,
    ))
