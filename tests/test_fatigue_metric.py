import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from perception.fatigue_metric import perclos, blink_rate, fatigue_level, fuse_score, blink_duration


def test_perclos_empty():
    assert perclos([]) == 0.0


def test_perclos_basic():
    series = [0.30] * 10 + [0.12] * 5 + [0.30] * 5  # 5/20 闭眼
    assert abs(perclos(series) - 0.25) < 1e-6


def test_perclos_custom_threshold():
    series = [0.20, 0.20, 0.30, 0.30]
    assert abs(perclos(series, threshold=0.25) - 0.5) < 1e-6


def test_blink_rate():
    series = [0.30, 0.10, 0.30, 0.10]  # 2 次眨眼
    rate = blink_rate(series, fps=4)   # 1 秒 => 2 次/分
    assert abs(rate - 120.0) < 1e-6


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
