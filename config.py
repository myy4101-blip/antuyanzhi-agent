"""统一配置入口：阈值、权重、运行参数集中管理。

比赛现场调参时只需改这里，不用翻遍各模块。
运行环境变量可覆盖默认值（ANTYANZHI_ 前缀）。
"""

import os


class Settings:
    """全局配置。读取 ANTYANZHI_ 前缀的环境变量覆盖默认值。"""

    # ---------- 感知阈值 ----------
    # 眼睛闭合判定阈值（EAR < 此值视为闭眼）
    EAR_THRESHOLD: float = float(os.getenv("ANTYANZHI_EAR_THRESHOLD", "0.25"))

    # 眨眼率物理上限（次/分），防止脏数据爆炸
    BLINK_RATE_CAP: float = float(os.getenv("ANTYANZHI_BLINK_RATE_CAP", "60.0"))

    # 疲劳分级阈值（正常/轻度/中度/重度 分界点）
    LEVEL_THRESHOLDS = (0.15, 0.30, 0.50)  # 类型: Tuple[float, float, float]

    # ---------- 行为识别阈值 ----------
    PHONE_MIN_DURATION: float = 1.5
    SMOKE_MIN_DURATION: float = 1.0
    GAZE_OFF_MIN_DURATION: float = 2.0
    GAZE_OFF_RATIO_THRESHOLD: float = 0.40
    CLOSED_RATIO_THRESHOLD: float = 0.30
    YAWN_FREQ_THRESHOLD: int = 2
    TALK_PASSENGER_MIN_DURATION: float = 2.0

    # ---------- API 服务 ----------
    API_HOST: str = os.getenv("ANTYANZHI_API_HOST", "0.0.0.0")
    API_PORT: int = int(os.getenv("ANTYANZHI_API_PORT", "8000"))

    # ---------- 融合评分权重 ----------
    # PERCLOS 权重
    W_PERCLOS: float = 0.55
    # 眨眼率权重（归一化分母 = 30 次/分）
    W_BLINK: float = 0.25
    BLINK_NORM_DIV: float = 30.0
    # 哈欠权重（归一化分母 = 5 次）
    W_YAWN: float = 0.20
    YAWN_NORM_DIV: float = 5.0

    def __repr__(self) -> str:
        return f"Settings(EAR={self.EAR_THRESHOLD}, level_th={self.LEVEL_THRESHOLDS})"


settings = Settings()
