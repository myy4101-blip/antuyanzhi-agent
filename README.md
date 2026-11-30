# 安途智眼 · 驾驶员安全智能体

> 第十一届华为 ICT 大赛创新赛 · 赛题2：基于华为云 AgentArts 的 Agent 设计和应用

基于华为云 AgentArts，以多智能体协同实现「感知 — 判断 — 决策 — 干预 — 关怀」闭环的疲劳与危险驾驶主动防护系统。CV 能力作为可被智能体调用的工具，端侧负责隐私感知，云侧负责智能体编排与深度决策。

## 架构

```
交互层   可视化 Demo（实时画面 + 对话 + 预警）
   ↑
编排层   AgentArts 多智能体：主控 / 疲劳分析 / 行为识别 / 预警决策 / 健康关怀
   ↓
能力层   感知工具(YOLO+dlib+DeepSORT) · 疲劳计算(PERCLOS) · 华为云底座(大模型/OBS/RDS)
```

## 核心功能

- 安全主控 Agent：意图识别、任务编排、结果融合（完整提示词见 `agent/prompts/orchestrator_agent.md`）
- 疲劳分析 Agent：基于 PERCLOS / 眨眼率 / 哈欠判定疲劳等级，并给出可解释证据
- 行为识别 Agent：抽烟、打电话、闭眼、视线偏离、与乘客交谈、频繁哈欠等分心行为识别
- 预警决策 Agent：按等级匹配处置策略（声光 / 震动 / 上报车队），危险行为自动升级处置，低置信度转人工复核
- 健康关怀 Agent：休息建议、附近服务区、路线规划

每个 Agent 均有完整提示词（角色边界 / 工具 / 工作流程 / 输出格式 / 约束 / 示例 / 测试用例），见 `agent/prompts/`。
疲劳分析结果含三档置信度（high / medium / low），临界值自动标记人工复核，降低误报风险。

## 可视化 Demo（方案C）

对话 + 实时画面 + 疲劳仪表盘 + 多智能体协作流程实时高亮。

- **在线体验**：https://antu-yanzhi-agent.app.workbuddy.host/?sharecode=SFXBGNNRYS
- 纯前端零依赖：双击 `demo/index.html` 即可运行；默认演示模式，可切换 5 种场景；点击「开启摄像头」后用 MediaPipe FaceMesh 做真实人脸关键点检测，实时计算 EAR/PERCLOS 驱动编排流程。
- 详见 `demo/README.md`。

## 快速开始

```bash
git clone https://github.com/myy4101-blip/antuyanzhi-agent.git
cd antuyanzhi-agent
pip install -r requirements.txt

python tools/api_server.py      # 启动 HTTP 工具服务（推荐，含 5 个工具 + /docs）
python tools/mcp_server.py      # 或启动 MCP 工具服务（stdio）
python -m pytest tests/         # 运行测试（34 个用例）
# Demo 直接双击打开 demo/index.html 即可，无需后端
```

工具服务启动后访问 `http://127.0.0.1:8000/docs` 查看接口文档与在线调试；
部署到公网后，在 AgentArts 开发中心把这些接口注册为自定义 API 工具。

## 工具清单

| 工具 | 方式 | 路径 | 用途 |
| --- | --- | --- | --- |
| analyze_fatigue | POST | `/analyze_fatigue` | 疲劳等级 + 评分 + 三档置信度 + 可解释证据 |
| detect_behavior | POST | `/detect_behavior` | 打电话 / 抽烟 / 闭眼 / 视线偏离 / 乘客交谈 / 频繁哈欠识别 |
| decide_alert | POST | `/decide_alert` | 分级预警处置策略，含危险行为升级与人工复核降级 |
| query_service_area | GET | `/query_service_area` | 附近服务区（示例数据，可替换地图 API） |
| track_target | POST | `/track_target` | 目标追踪确认（DeepSORT 桩，防单帧误判） |
| health | GET | `/health` | 服务健康检查 |

Function Calling 参数 Schema 见 `tools/api_schema.json`；平台实际接入以 `/openapi.json` 为准。

阈值、权重、服务端口集中在 `config.py`，支持 `ANTYANZHI_` 前缀环境变量覆盖，现场调参无需改动各模块。当前 `fatigue_metric.py` / `behavior.py` 仍保留同名默认值作为独立运行的兜底，**修改阈值时请同步两处**（后续可统一为单一数据源）。

## 目录结构

| 目录 | 说明 |
| --- | --- |
| `config.py` | 阈值/权重/端口统一配置（环境变量可覆盖） |
| `perception/` | 疲劳度量算法 + 行为识别规则（无第三方依赖，可独立测试） |
| `tools/` | HTTP 工具服务 `api_server.py`、MCP 服务 `mcp_server.py`、工具 Schema |
| `agent/prompts/` | 5 个 Agent 的完整系统提示词 |
| `agent/workflows/` | AgentArts 编排定义与说明 |
| `demo/` | 可视化 Demo（index.html 纯前端 / app.py FastAPI 骨架） |
| `docs/` | 数据合规说明 |
| `tests/` | 算法 + API 测试用例（34 个，含 FastAPI TestClient 端到端测试） |

## 技术栈

华为云 AgentArts · 盘古/DeepSeek 大模型 · FunctionGraph · OBS · RDS · Python · OpenCV · YOLO · dlib · DeepSORT · MCP

## 合规说明

人脸数据在端侧完成脱敏，仅上云必要的结构化特征，不上传原始人脸；数据使用已获授权。详见 `docs/compliance.md`。

## 团队

安途智眼团队 · 指导教师 XXX

## License

MIT
