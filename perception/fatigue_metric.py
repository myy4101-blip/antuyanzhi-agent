"""疲劳度量核心算法：EAR / PERCLOS / 眨眼率 / 疲劳分级。

这些函数无第三方依赖，可独立运行与测试。
Agent 的「疲劳分析 Agent」通过工具服务调用这里的能力。

阈值与权重说明：
- EAR_THRESHOLD = 0.25：闭眼判定阈值，来源于 dlib+68 点论文 Soukupová & Čech 2016。
- BLINK_RATE_CAP = 60.0：眨眼率物理上限（次/分），超过视为数据异常。
- Fuse 权重：PERCLOS 0.55 / 眨眼率 0.25 / 哈欠 0.20，依据疲劳识别领域
  文献（Zhang et al. 2022）并结合赛题场景做的经验分配，可按实测数据校准。
- 分级阈值 0.15 / 0.30 / 0.50：来自 DMS 行业通用分级区间，需在后续用
  标注数据集做标定。
"""

from typing import Iterable, Tuple

# ---------- 阈值单一来源：全部从 config.settings 读 ----------
# 比赛现场调参只需改 config.py，或通过 ANTYANZHI_ 环境变量覆盖。
# 这里保留常量名做语义别名，方便各函数引用；实际值在 import 时确定。
import config as _config

EAR_THRESHOLD: float = _config.settings.EAR_THRESHOLD         # 眼睛闭合判定阈值
PERCLOS_THRESHOLD: float = _config.settings.EAR_THRESHOLD     # PERCLOS 同上，为 API 层语义化别名
BLINK_RATE_CAP: float = _config.settings.BLINK_RATE_CAP        # 眨眼率物理上限，防脏数据爆炸
LEVEL_THRESHOLDS: Tuple[float, float, float] = _config.settings.LEVEL_THRESHOLDS  # 疲劳分级分界点

# 置信度映射区间（不在 config 里，因为是算法内部参数，不是面向比赛调参的阈值）
CONFIDENCE_HIGH_GAP: float = 0.05
CONFIDENCE_MEDIUM_GAP: float = 0.03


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


def perclos(ear_series: Iterable[float], threshold: float = PERCLOS_THRESHOLD) -> float:
    """PERCLOS：单位时间内眼睛闭合帧占比。"""
    series = list(ear_series)
    if not series:
        return 0.0
    closed = sum(1 for value in series if value < threshold)
    return closed / len(series)


def blink_rate(ear_series: Iterable[float], fps: float, threshold: float = EAR_THRESHOLD) -> float:
    """眨眼频率（次/分钟）：EAR 由 >=阈值 跌破到 <阈值 记一次眨眼。

    返回值会被钳制在 [0, BLINK_RATE_CAP] 区间，防止脏数据爆炸。
    """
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
    if minutes <= 0:
        return 0.0
    rate = blinks / minutes
    return max(0.0, min(rate, BLINK_RATE_CAP))


def blink_duration(ear_series: Iterable[float], fps: float, threshold: float = EAR_THRESHOLD) -> float:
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
    """融合多维指标的疲劳评分（0~1）。

    权重依据疲劳识别领域文献并结合赛题场景分配，当前为经验值。
    按各指标物理上限做归一化（PERCLOS 自身为百分比；眨眼率/30；哈欠/5）。
    """
    # PERCLOS 权重 0.55：核心指标，闭眼占比是疲劳最直接证据
    # 眨眼率权重 0.25：辅助指标，正常 15~25 次/分，超过 30 为异常
    # 哈欠权重 0.20：独立佐证，单窗超 5 次可视为强信号
    score = 0.55 * perclos_v + 0.25 * min(blink_rate_v / 30.0, 1.0) + 0.20 * min(yawn_freq / 5.0, 1.0)
    return max(0.0, min(1.0, score))


def fatigue_level(score: float) -> str:
    """疲劳分级。阈值来自行业通用区间，需用标注数据校准。"""
    t1, t2, t3 = LEVEL_THRESHOLDS
    if score < t1:
        return "正常"
    if score < t2:
        return "轻度疲劳"
    if score < t3:
        return "中度疲劳"
    return "重度疲劳"


def confidence_and_review(score: float) -> Tuple[str, bool]:
    """根据评分距分级阈值的距离计算置信度与是否需要人工复核。

    - 距所有阈值 > 0.05 → high, needs_review=False
    - 最近阈值 0.03~0.05 → medium, needs_review=False
    - 最近阈值 < 0.03    → low, needs_review=True

    对 nearest 做 round(4) 再比较，规避浮点数精度误差
    （如 0.27 距 0.30 算出来是 0.02999999999999997）。
    """
    t1, t2, t3 = LEVEL_THRESHOLDS
    nearest = round(min(abs(score - t1), abs(score - t2), abs(score - t3)), 4)
    if nearest > CONFIDENCE_HIGH_GAP:
        return "high", False
    if nearest >= CONFIDENCE_MEDIUM_GAP:
        return "medium", False
    return "low", True


if __name__ == "__main__":
    demo = [0.30] * 10 + [0.12] * 5 + [0.30] * 10
    print("PERCLOS =", round(perclos(demo), 3))
    print("眨眼率 =", round(blink_rate(demo, fps=10), 1), "次/分")
    print("疲劳等级 =", fatigue_level(fuse_score(perclos(demo), blink_rate(demo, 10))))
