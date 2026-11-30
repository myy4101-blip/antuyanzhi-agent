"""HTTP 工具服务：把感知能力暴露为 AgentArts 可注册的 Function Calling 工具。

运行： python tools/api_server.py
健康检查： curl http://127.0.0.1:8000/health
接口文档： http://127.0.0.1:8000/docs

在 AgentArts 开发中心创建「自定义 API 工具」，填入本服务的公网地址，
即可让疲劳分析 Agent / 预警决策 Agent 调用 analyze_fatigue / decide_alert 等能力。
"""

from __future__ import annotations

import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from pydantic import BaseModel, Field
from typing import List

from perception.fatigue_metric import (
    perclos, blink_rate, blink_duration, fuse_score, fatigue_level,
    confidence_and_review,
)
from perception.behavior import detect_behavior

# ---------- 日志 ----------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s - %(message)s",
)
logger = logging.getLogger("api_server")

app = FastAPI(
    title="安途智眼 · 智能体工具服务",
    description="供 AgentArts 智能体调用的疲劳分析与预警决策工具集",
    version="1.1.0",
)


# ---------- 请求模型 ----------
class FatigueRequest(BaseModel):
    ear_series: List[float] = Field(..., description="逐帧 EAR 序列")
    fps: float = Field(..., gt=0, description="视频帧率")
    yawn_freq: float = Field(0.0, ge=0, description="窗口内打哈欠次数")
    window_seconds: float = Field(60.0, gt=0, description="评估窗口秒数")


class BehaviorRequest(BaseModel):
    ear_series: List[float] = []
    phone_detected: bool = False
    phone_duration_sec: float = 0.0
    smoke_detected: bool = False
    smoke_duration_sec: float = 0.0
    gaze_off_ratio: float = Field(0.0, ge=0, le=1)
    gaze_off_duration_sec: float = 0.0
    passenger_talking: bool = False
    passenger_talk_duration_sec: float = 0.0
    yawn_freq: float = 0.0


class AlertRequest(BaseModel):
    level: str
    dangerous_behavior: bool = False
    needs_review: bool = False


class TrackTargetRequest(BaseModel):
    track_id: str = Field(..., description="DeepSORT 目标追踪 ID")
    object_type: str = Field(..., description="目标类型：phone / cigarette / person")
    current_sec: float = Field(..., ge=0, description="当前持续秒数")


# ---------- 工具 1：疲劳分析 ----------
@app.post("/analyze_fatigue")
def analyze_fatigue(req: FatigueRequest) -> dict:
    """计算疲劳等级、评分与可解释证据（对应 fatigue_agent 的工具）。"""
    logger.info("analyze_fatigue: series_len=%d, fps=%.1f, window=%.1f",
                len(req.ear_series), req.fps, req.window_seconds)

    # 输入校验：序列非空 + 长度与窗口帧率大致匹配
    if not req.ear_series:
        logger.warning("analyze_fatigue: EAR 序列为空，返回数据不足")
        return {"ok": False, "reason": "数据不足：EAR 序列为空，无法判定"}

    expected_min_len = int(req.fps * req.window_seconds * 0.5)
    if len(req.ear_series) < expected_min_len:
        logger.warning("analyze_fatigue: 序列长度 %d 小于窗口预期 %d 的一半，数据质量堪忧",
                       len(req.ear_series), expected_min_len)

    pc = perclos(req.ear_series)
    br = blink_rate(req.ear_series, req.fps)
    bd = blink_duration(req.ear_series, req.fps)
    score = fuse_score(pc, br, req.yawn_freq)
    level = fatigue_level(score)
    confidence, needs_review = confidence_and_review(score)

    result = {
        "ok": True,
        "level": level,
        "score": round(score, 3),
        "confidence": confidence,
        "needs_review": needs_review,
        "metrics": {
            "perclos": round(pc, 3),
            "blink_rate_per_min": round(br, 1),
            "max_eye_closed_sec": round(bd, 2),
            "yawn_freq": req.yawn_freq,
        },
        "evidence": (
            f"{int(req.window_seconds)}秒窗口：PERCLOS={pc:.1%}，眨眼率={br:.1f}次/分，"
            f"最长闭眼={bd:.1f}秒，哈欠={int(req.yawn_freq)}次，综合判定为{level}。"
        ),
    }
    logger.info("analyze_fatigue result: level=%s, score=%.3f, confidence=%s",
                level, score, confidence)
    return result


# ---------- 工具 2：行为识别 ----------
@app.post("/detect_behavior")
def detect_behavior_tool(req: BehaviorRequest) -> dict:
    """识别打电话 / 抽烟 / 闭眼 / 视线偏离 / 乘客交谈 / 频繁哈欠等分心行为。"""
    logger.info("detect_behavior: phone=%s(%.1fs), smoke=%s(%.1fs), gaze_ratio=%.2f, passenger=%s",
                req.phone_detected, req.phone_duration_sec,
                req.smoke_detected, req.smoke_duration_sec,
                req.gaze_off_ratio, req.passenger_talking)
    return detect_behavior(
        ear_series=req.ear_series,
        phone_detected=req.phone_detected,
        phone_duration_sec=req.phone_duration_sec,
        smoke_detected=req.smoke_detected,
        smoke_duration_sec=req.smoke_duration_sec,
        gaze_off_ratio=req.gaze_off_ratio,
        gaze_off_duration_sec=req.gaze_off_duration_sec,
        passenger_talking=req.passenger_talking,
        passenger_talk_duration_sec=req.passenger_talk_duration_sec,
        yawn_freq=req.yawn_freq,
    )


# ---------- 工具 3：预警决策 ----------
@app.post("/decide_alert")
def decide_alert(req: AlertRequest) -> dict:
    """按疲劳等级与分心行为匹配分级处置策略（对应 alert_agent 的工具）。"""
    logger.info("decide_alert: level=%s, dangerous=%s, needs_review=%s",
                req.level, req.dangerous_behavior, req.needs_review)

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

    result = strategies.get(req.level, {
        "action": "manual_review",
        "message": "等级无法识别，转人工复核",
        "urgency": "low",
        "notify_fleet": False,
    })

    # 行为维度叠加：正常但有危险行为 → 升级为语音提醒
    if req.dangerous_behavior and result["action"] == "none":
        result = dict(result)  # 拷贝，不污染原字典
        result["action"] = "voice"
        result["message"] = "检测到分心行为，语音提醒驾驶员"
        result["urgency"] = "medium"

    # needs_review 时强制降一级处置 + 标注
    if req.needs_review:
        result = dict(result)
        if result["action"] == "alarm+fleet_report":
            result["action"] = "voice+vibrate+service_area"
            result["message"] = "声光+震动预警，并推荐就近服务区"
            result["urgency"] = "medium"
            result["notify_fleet"] = False
        result["message"] = "(待人工复核) " + result["message"]

    result["reason"] = (
        f"依据 DMS 分级处置规范（level={req.level}, dangerous_behavior={req.dangerous_behavior}, "
        f"needs_review={req.needs_review}）"
    )
    logger.info("decide_alert result: action=%s, notify_fleet=%s", result["action"], result["notify_fleet"])
    return result


# ---------- 工具 4：附近服务区 ----------
@app.get("/query_service_area")
def query_service_area(location: str = "当前位置") -> dict:
    """查询附近服务区（示例数据，接入真实地图 API 后替换）。"""
    return {
        "location": location,
        "areas": [
            {"name": "示例服务区 A", "distance_km": 12, "eta_min": 10, "facilities": ["停车位", "餐饮", "洗手间"]},
            {"name": "示例服务区 B", "distance_km": 28, "eta_min": 22, "facilities": ["停车位", "加油", "休息室"]},
        ],
        "note": "示例数据；部署时替换为高德/百度地图服务区查询 API",
    }


# ---------- 工具 5：目标追踪确认（track_target 桩，对应 behavior_agent prompt） ----------
@app.post("/track_target")
def track_target(req: TrackTargetRequest) -> dict:
    """DeepSORT 目标追踪确认接口（桩实现）。

    真实部署时替换为 DeepSORT / ByteTrack 调用；当前用持续时长做 mock 返回。
    """
    # 规则：持续时长 ≥ 阈值才确认，防止单帧误判
    min_duration_map = {
        "phone": 1.5,
        "cigarette": 1.0,
        "person": 2.0,
    }
    min_keep = min_duration_map.get(req.object_type, 1.5)
    confirmed = req.current_sec >= min_keep
    return {
        "track_id": req.track_id,
        "object_type": req.object_type,
        "current_sec": req.current_sec,
        "confirmed": confirmed,
        "required_min_sec": min_keep,
        "note": "桩实现；接入 DeepSORT 后替换为真实追踪结果",
    }


# ---------- 健康检查 ----------
@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "antu-yanzhi-tools", "version": "1.1.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
