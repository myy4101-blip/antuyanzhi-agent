"""行为识别规则模块：分心行为判定（打电话 / 闭眼 / 视线偏离 / 哈欠）。

设计原则与 fatigue_metric.py 一致：确定性、可解释、无第三方依赖。
输入是上游视觉模型（YOLO / dlib / MediaPipe）给出的结构化结果，
本模块只做规则判定并输出可解释证据，不做图像推理。
"""

from typing import Iterable

EAR_THRESHOLD = 0.25


def detect_behavior(
    ear_series: Iterable[float] = (),
    phone_detected: bool = False,
    phone_duration_sec: float = 0.0,
    gaze_off_ratio: float = 0.0,
    yawn_freq: float = 0.0,
) -> dict:
    """综合多源信号判定分心行为。

    Args:
        ear_series: 逐帧 EAR 序列，用于闭眼判定。
        phone_detected: 视觉模型是否检测到手机目标。
        phone_duration_sec: 手机目标持续时长（秒）。
        gaze_off_ratio: 视线偏离视野的帧占比（0~1）。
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

    if phone_detected and phone_duration_sec >= 1.5:
        behaviors.append({
            "name": "打电话",
            "dangerous": True,
            "confidence": 0.88,
            "evidence": f"手机目标框持续 {phone_duration_sec:.1f}s（≥1.5s），手部靠近耳部区域",
        })

    if closed_ratio >= 0.3:
        behaviors.append({
            "name": "长时间闭眼",
            "dangerous": True,
            "confidence": 0.92,
            "evidence": f"窗口内闭眼帧占比 {closed_ratio:.0%}（≥30%）",
        })

    if gaze_off_ratio >= 0.4:
        behaviors.append({
            "name": "视线偏离",
            "dangerous": True,
            "confidence": 0.75,
            "evidence": f"视线偏离帧占比 {gaze_off_ratio:.0%}（≥40%）",
        })

    if yawn_freq >= 2:
        behaviors.append({
            "name": "频繁哈欠",
            "dangerous": False,
            "confidence": 0.80,
            "evidence": f"窗口内打哈欠 {int(yawn_freq)} 次（≥2 次）",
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
    ))
