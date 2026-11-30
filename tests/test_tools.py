"""工具层测试：行为识别规则 + HTTP 工具服务（不装依赖也能跑的部分）。"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from perception.behavior import detect_behavior


def test_behavior_none():
    r = detect_behavior(ear_series=[0.30] * 20)
    assert r["name"] == "无异常行为"
    assert r["dangerous"] is False
    assert r["behaviors"] == []


def test_behavior_phone():
    r = detect_behavior(phone_detected=True, phone_duration_sec=2.0)
    assert r["dangerous"] is True
    assert "打电话" in r["name"]
    assert "2.0s" in r["evidence"]


def test_behavior_phone_too_short():
    r = detect_behavior(phone_detected=True, phone_duration_sec=0.5)
    assert r["dangerous"] is False


def test_behavior_closed_eyes():
    r = detect_behavior(ear_series=[0.10] * 10 + [0.30] * 10)
    assert r["dangerous"] is True
    assert "闭眼" in r["name"]


def test_behavior_multiple():
    r = detect_behavior(
        ear_series=[0.10] * 10 + [0.30] * 10,
        phone_detected=True,
        phone_duration_sec=3.0,
        yawn_freq=3,
    )
    assert r["dangerous"] is True
    assert len(r["behaviors"]) >= 2
    assert "；" in r["evidence"]


def test_behavior_gaze():
    r = detect_behavior(gaze_off_ratio=0.5)
    assert r["dangerous"] is True
    assert "视线偏离" in r["name"]


if __name__ == "__main__":
    test_behavior_none()
    test_behavior_phone()
    test_behavior_phone_too_short()
    test_behavior_closed_eyes()
    test_behavior_multiple()
    test_behavior_gaze()
    print("ALL BEHAVIOR TESTS PASSED")
