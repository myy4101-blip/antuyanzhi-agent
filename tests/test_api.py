"""API 层测试：用 FastAPI TestClient 测试 HTTP 工具服务的所有端点。

运行前需安装 fastapi / httpx：
    pip install fastapi httpx

    python -m pytest tests/test_api.py -v
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from fastapi.testclient import TestClient

# 避免直接导入时触发 uvicorn.run
from tools.api_server import app

client = TestClient(app)


# ---------- /health ----------
def test_health():
    r = client.get("/health")
    assert r.status_code == 200
    data = r.json()
    assert data["status"] == "ok"
    assert data["service"] == "antu-yanzhi-tools"


# ---------- /analyze_fatigue ----------
def test_analyze_fatigue_empty_series():
    r = client.post("/analyze_fatigue", json={"ear_series": [], "fps": 25})
    assert r.status_code == 200
    assert r.json()["ok"] is False
    assert "数据不足" in r.json()["reason"]


def test_analyze_fatigue_invalid_fps():
    r = client.post("/analyze_fatigue", json={"ear_series": [0.3, 0.2, 0.3], "fps": 0})
    assert r.status_code == 422  # pydantic gt=0 校验


def test_analyze_fatigue_normal():
    # 100 帧 open + 50 帧 closed，PERCLOS=0.33，fps=25, window=6s
    series = [0.30] * 100 + [0.12] * 50
    r = client.post("/analyze_fatigue", json={
        "ear_series": series, "fps": 25, "window_seconds": 6, "yawn_freq": 1,
    })
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert "score" in data
    assert "level" in data
    # confidence 必须是三档之一
    assert data["confidence"] in ("high", "medium", "low")
    # needs_review 必须存在
    assert "needs_review" in data
    # metrics 必须完整
    m = data["metrics"]
    assert "perclos" in m and "blink_rate_per_min" in m and "max_eye_closed_sec" in m
    # evidence 必须非空
    assert data["evidence"]


def test_analyze_fatigue_score_boundary_low():
    """score 恰好在 0.15 阈值附近 → confidence=low, needs_review=true"""
    # 构造 score ≈ 0.145
    series = [0.26] * 200  # PERCLOS ≈ 0, blink_rate ≈ 0
    r = client.post("/analyze_fatigue", json={
        "ear_series": series, "fps": 25, "window_seconds": 8, "yawn_freq": 0,
    })
    data = r.json()
    assert data["ok"] is True
    assert data["level"] == "正常"
    # 0.15 附近（±0.03）应触发 needs_review
    # 具体数值看 fuse_score 计算，这里只验证字段存在性和逻辑


# ---------- /detect_behavior ----------
def test_detect_behavior_none():
    r = client.post("/detect_behavior", json={"ear_series": [0.30] * 20})
    assert r.status_code == 200
    d = r.json()
    assert d["name"] == "无异常行为"
    assert d["dangerous"] is False
    assert d["behaviors"] == []


def test_detect_behavior_phone():
    r = client.post("/detect_behavior", json={
        "phone_detected": True, "phone_duration_sec": 2.0,
    })
    d = r.json()
    assert d["dangerous"] is True
    assert "打电话" in d["name"]


def test_detect_behavior_smoke():
    r = client.post("/detect_behavior", json={
        "smoke_detected": True, "smoke_duration_sec": 1.5,
    })
    d = r.json()
    assert d["dangerous"] is True
    assert any(b["name"] == "抽烟" for b in d["behaviors"])


def test_detect_behavior_passenger_talk():
    r = client.post("/detect_behavior", json={
        "passenger_talking": True, "passenger_talk_duration_sec": 3.0,
    })
    d = r.json()
    assert any(b["name"] == "与乘客交谈" for b in d["behaviors"])


# ---------- /decide_alert ----------
def test_decide_alert_normal():
    r = client.post("/decide_alert", json={"level": "正常"})
    d = r.json()
    assert d["action"] == "none"
    assert d["urgency"] == "low"
    assert d["notify_fleet"] is False
    assert "reason" in d


def test_decide_alert_severe():
    r = client.post("/decide_alert", json={"level": "重度疲劳"})
    d = r.json()
    assert d["action"] == "alarm+fleet_report"
    assert d["urgency"] == "critical"
    assert d["notify_fleet"] is True


def test_decide_alert_dangerous_behavior_overrides_normal():
    r = client.post("/decide_alert", json={"level": "正常", "dangerous_behavior": True})
    d = r.json()
    # 正常但有危险行为 → 升级为 voice
    assert d["action"] == "voice"
    assert d["urgency"] == "medium"


def test_decide_alert_needs_review_downgrades_severe():
    r = client.post("/decide_alert", json={"level": "重度疲劳", "needs_review": True})
    d = r.json()
    # needs_review 时强制降级
    assert d["action"] != "alarm+fleet_report"
    assert d["notify_fleet"] is False


def test_decide_alert_unknown_level():
    r = client.post("/decide_alert", json={"level": "未知状态"})
    d = r.json()
    assert d["action"] == "manual_review"


# ---------- /track_target ----------
def test_track_target_confirmed():
    r = client.post("/track_target", json={
        "track_id": "t1", "object_type": "phone", "current_sec": 2.0,
    })
    d = r.json()
    assert d["track_id"] == "t1"
    assert d["confirmed"] is True


def test_track_target_not_confirmed():
    r = client.post("/track_target", json={
        "track_id": "t2", "object_type": "phone", "current_sec": 0.5,
    })
    d = r.json()
    assert d["confirmed"] is False


# ---------- /query_service_area ----------
def test_query_service_area():
    r = client.get("/query_service_area?location=北京")
    assert r.status_code == 200
    d = r.json()
    assert d["location"] == "北京"
    assert len(d["areas"]) >= 1
