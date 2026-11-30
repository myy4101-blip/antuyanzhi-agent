# 贡献指南

欢迎为安途智眼驾驶员安全智能体项目贡献代码。

## 开发环境

```bash
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python -m pytest tests/
```

## 代码规范

- Python 遵循 PEP 8，函数与模块必须有文档字符串。
- 疲劳阈值等安全相关参数变更，必须附带实测依据与测试用例。
- 新增 Agent 提示词请放入 `agent/prompts/`，包含角色边界、工具、输出格式与测试用例。

## 提交规范

```
feat: 新增功能
fix: 修复问题
docs: 文档更新
test: 测试相关
```

## 注意事项

- 不要提交模型权重、数据集、人脸图像、合同等敏感或大文件（见 `.gitignore`）。
- 涉及驾驶员安全的判定逻辑，禁止无依据放宽阈值。
