import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from perception.fatigue_metric import (
    perclos, blink_rate, fatigue_level, fuse_score, blink_duration,
    confidence_and_review, BLINK_RATE_CAP,
)


def test_perclos_empty():
    assert perclos([]) == 0.0


def test_perclos_basic():
    series = [0.30] * 10 + [0.12] * 5 + [0.30] * 5  # 5/20 闭眼
    assert abs(perclos(series) - 0.25) < 1e-6


def test_perclos_custom_threshold():
    series = [0.20, 0.20, 0.30, 0.30]
    assert abs(perclos(series, threshold=0.25) - 0.5) < 1e-6


def test_blink_rate():
    # 合理帧率 + 合理眨眼数：10 帧, fps=10, 2 次眨眼, 1 秒 → 120 次/分
    # 但被 BLINK_RATE_CAP=60 钳制
    series = [0.30, 0.10] * 5
    rate = blink_rate(series, fps=10)
    assert rate == BLINK_RATE_CAP  # 被上限钳制


def test_blink_rate_normal():
    # 60 秒窗口, fps=10, 600 帧, 10 次眨眼 → 10 次/分 (合理范围)
    series = []
    for i in range(10):
        series += [0.30] * 55 + [0.10] * 5  # 每次眨眼 5 帧
    rate = blink_rate(series, fps=10)
    assert abs(rate - 10.0) < 1.0  # ≈ 10 次/分


def test_blink_rate_cap():
    """验证脏数据被钳制到 BLINK_RATE_CAP。"""
    rate = blink_rate([0.30, 0.10] * 100, fps=1)
    assert rate <= BLINK_RATE_CAP


def test_confidence_three_tiers():
    assert confidence_and_review(0.05) == ("high", False)   # 距所有阈值都远
    assert confidence_and_review(0.22) == ("high", False)   # 距 0.15=0.07, 距 0.30=0.08
    assert confidence_and_review(0.26)[0] == "medium"       # 距 0.30=0.04 在 0.03~0.05
    assert confidence_and_review(0.28)[0] == "low"           # 距 0.30=0.02 < 0.03
    assert confidence_and_review(0.49)[0] == "low"           # 距 0.50=0.01 < 0.03


def test_fuse_score_negative_safe():
    """保护 fuse_score 不返回负值。"""
    assert fuse_score(0.0, 0.0, 0.0) == 0.0


def test_blink_duration():
    series = [0.30, 0.10, 0.10, 0.10, 0.30]
    assert abs(blink_duration(series, fps=10) - 0.3) < 1e-6


def test_fatigue_levels():
    assert fatigue_level(0.10) == "正常"
    assert fatigue_level(0.20) == "轻度疲劳"
    assert fatigue_level(0.40) == "中度疲劳"
    assert fatigue_level(0.70) == "重度疲劳"


def test_fuse_score_clamped():
    assert fuse_score(1.0, 100.0, 10.0) <= 1.0
