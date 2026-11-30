"""HTTP 工具服务：把感知能力暴露为 AgentArts 可注册的 Function Calling 工具。

运行： python tools/api_server.py
健康检查： curl http://127.0.0.1:8000/health
接口文档： http://127.0.0.1:8000/docs

在 AgentArts 开发中心创建「自定义 API 工具」，填入本服务的公网地址，
即可让疲劳分析 Agent / 预警决策 Agent 调用 analyze_fatigue / decide_alert 等能力。
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from fastapi import FastAPI
from pydantic import BaseModel, Field

from perception.fatigue_metric import (
    perclos, blink_rate, blink_duration, fuse_score, fatigue_level,
)
from perception.behavior import detect_behavior

app = FastAPI(
    title="安途智眼 · 智能体工具服务",
    description="供 AgentArts 智能体调用的疲劳分析与预警决策工具集",
    version="1.0.0",
)


# ---------- 请求模型 ----------
class FatigueRequest(BaseModel):
    ear_series: list[float] = Field(..., description="逐帧 EAR 序列")
    fps: float = Field(..., gt=0, description="视频帧率")
    yawn_freq: float = Field(0.0, ge=0, description="窗口内打哈欠次数")
    window_seconds: float = Field(60.0, gt=0, description="评估窗口秒数")


class BehaviorRequest(BaseModel):
    ear_series: list[float] = []
    phone_detected: bool = False
    phone_duration_sec: float = 0.0
    gaze_off_ratio: float = Field(0.0, ge=0, le=1)
    yawn_freq: float = 0.0


class AlertRequest(BaseModel):
    level: str
    dangerous_behavior: bool = False


# ---------- 工具 1：疲劳分析 ----------
@app.post("/analyze_fatigue")
def analyze_fatigue(req: FatigueRequest) -> dict:
    """计算疲劳等级、评分与可解释证据（对应 fatigue_agent 的工具）。"""
    if not req.ear_series:
        return {"ok": False, "reason": "数据不足：EAR 序列为空，无法判定"}
    pc = perclos(req.ear_series)
    br = blink_rate(req.ear_series, req.fps)
    bd = blink_duration(req.ear_series, req.fps)
    score = fuse_score(pc, br, req.yawn_freq)
    level = fatigue_level(score)
    return {
        "ok": True,
        "level": level,
        "score": round(score, 3),
        "confidence": "低" if min(abs(score - b) for b in (0.15, 0.30, 0.50)) < 0.03 else "高",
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


# ---------- 工具 2：行为识别 ----------
@app.post("/detect_behavior")
def detect_behavior_tool(req: BehaviorRequest) -> dict:
    """识别打电话 / 闭眼 / 视线偏离等分心行为（对应 behavior_agent 的工具）。"""
    return detect_behavior(
        ear_series=req.ear_series,
        phone_detected=req.phone_detected,
        phone_duration_sec=req.phone_duration_sec,
        gaze_off_ratio=req.gaze_off_ratio,
        yawn_freq=req.yawn_freq,
    )


# ---------- 工具 3：预警决策 ----------
@app.post("/decide_alert")
def decide_alert(req: AlertRequest) -> dict:
    """按疲劳等级与分心行为匹配分级处置策略（对应 alert_agent 的工具）。"""
    strategies = {
        "正常": {"action": "none", "message": "状态正常，持续监测"},
        "轻度疲劳": {"action": "voice", "message": "语音提醒：请注意休息"},
        "中度疲劳": {"action": "voice+vibrate+service_area", "message": "声光+震动预警，并推荐就近服务区"},
        "重度疲劳": {"action": "alarm+fleet_report", "message": "强制靠边休息，声光告警并上报车队调度中心"},
    }
    result = dict(strategies.get(req.level, {"action": "manual_review", "message": "等级无法识别，转人工复核"}))
    if req.dangerous_behavior and result["action"] == "none":
        result = {"action": "voice", "message": "检测到分心行为，语音提醒驾驶员"}
    result["reason"] = f"依据 DMS 分级处置规范（level={req.level}, dangerous={req.dangerous_behavior}）"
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


# ---------- 健康检查 ----------
@app.get("/health")
def health() -> dict:
    return {"status": "ok", "service": "antu-yanzhi-tools", "version": "1.0.0"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=int(os.getenv("PORT", "8000")))
