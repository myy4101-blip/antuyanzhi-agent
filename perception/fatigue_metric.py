"""疲劳度量核心算法：EAR / PERCLOS / 眨眼率 / 疲劳分级。

这些函数无第三方依赖，可独立运行与测试。
Agent 的「疲劳分析 Agent」通过工具服务调用这里的能力。
"""

from typing import Iterable


def ear(eye_landmarks: Iterable[float]) -> float:
    """眼睛纵横比 Eye Aspect Ratio。

    传入一只眼睛的 6 个关键点，按 dlib 68 点顺序的 p1..p6 排列：
    [x1,y1, x2,y2, x3,y3, x4,y4, x5,y5, x6,y6]
    EAR = (|p2-p6| + |p3-p5|) / (2 * |p1-p4|)
    """
    pts = list(eye_landmarks)
    if len(pts) != 12:
        raise ValueError("EAR 需要 6 个关键点，共 12 个坐标值")
    import math
    p1, p2, p3, p4, p5, p6 = [(pts[i], pts[i + 1]) for i in range(0, 12, 2)]
    vertical = math.dist(p2, p6) + math.dist(p3, p5)
    horizontal = math.dist(p1, p4)
    if horizontal == 0:
        return 0.0
    return vertical / (2.0 * horizontal)


def perclos(ear_series: Iterable[float], threshold: float = 0.25) -> float:
    """PERCLOS：单位时间内眼睛闭合帧占比。"""
    series = list(ear_series)
    if not series:
        return 0.0
    closed = sum(1 for value in series if value < threshold)
    return closed / len(series)


def blink_rate(ear_series: Iterable[float], fps: float, threshold: float = 0.25) -> float:
    """眨眼频率（次/分钟）：EAR 由 >=阈值 跌破到 <阈值 记一次眨眼。"""
    series = list(ear_series)
    if len(series) < 2 or fps <= 0:
        return 0.0
    blinks = 0
    was_open = series[0] >= threshold
    for value in series[1:]:
        is_open = value >= threshold
        if was_open and not is_open:
            blinks += 1
        was_open = is_open
    minutes = len(series) / fps / 60.0
    return blinks / minutes if minutes > 0 else 0.0


def blink_duration(ear_series: Iterable[float], fps: float, threshold: float = 0.25) -> float:
    """最长连续闭眼时长（秒）。"""
    longest = current = 0
    for value in ear_series:
        if value < threshold:
            current += 1
            longest = max(longest, current)
        else:
            current = 0
    return longest / fps if fps > 0 else 0.0


def fuse_score(perclos_v: float, blink_rate_v: float, yawn_freq: float = 0.0) -> float:
    """融合多维指标的疲劳评分（0~1），权重可按实测数据调整。"""
    return min(1.0, 0.55 * perclos_v + 0.25 * min(blink_rate_v / 30.0, 1.0) + 0.20 * min(yawn_freq / 5.0, 1.0))


def fatigue_level(score: float) -> str:
    """疲劳分级。阈值为示例初始值，需用标注数据校准。"""
    if score < 0.15:
        return "正常"
    if score < 0.30:
        return "轻度疲劳"
    if score < 0.50:
        return "中度疲劳"
    return "重度疲劳"


if __name__ == "__main__":
    demo = [0.30] * 10 + [0.12] * 5 + [0.30] * 10
    print("PERCLOS =", round(perclos(demo), 3))
    print("眨眼率 =", round(blink_rate(demo, fps=10), 1), "次/分")
    print("疲劳等级 =", fatigue_level(fuse_score(perclos(demo), blink_rate(demo, 10))))
