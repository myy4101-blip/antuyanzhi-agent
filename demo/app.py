"""可视化 Demo 骨架：实时画面 + 对话 + 预警仪表盘。

说明：这是最小可运行骨架，用占位数据演示交互流程。
接入真实 AgentArts 发布后的 API 与摄像头画面时，替换 fetch_state / ask_agent 两个函数。
运行： python demo/app.py  → 打开 http://localhost:8000
"""

from __future__ import annotations

import json
import uvicorn
from fastapi import FastAPI
from fastapi.responses import HTMLResponse

app = FastAPI(title="安途智眼 · 驾驶员安全智能体 Demo")

PAGE = """<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>安途智眼 · 驾驶员安全智能体</title>
<style>
 body{margin:0;font-family:-apple-system,'PingFang SC','Microsoft YaHei',sans-serif;background:#f5f7fa;color:#1f2430}
 header{background:#0c447c;color:#fff;padding:16px 24px;font-size:20px}
 .wrap{display:grid;grid-template-columns:1.3fr 1fr;gap:16px;padding:16px;max-width:1200px;margin:auto}
 .panel{background:#fff;border:1px solid #e4e8ef;border-radius:12px;padding:16px}
 .cam{aspect-ratio:16/9;background:#1f2430;border-radius:8px;display:flex;align-items:center;justify-content:center;color:#8a93a2}
 .gauge{margin-top:14px;padding:12px;background:#e6f1fb;border-radius:8px}
 .level{font-size:22px;font-weight:600;color:#185fa5}
 .msgs{height:260px;overflow:auto;border:1px solid #e4e8ef;border-radius:8px;padding:10px;font-size:14px}
 .msg{margin:8px 0;padding:8px 10px;border-radius:8px;line-height:1.5}
 .user{background:#e6f1fb} .agent{background:#eeedfe}
 input,button{padding:10px;border:1px solid #ccd3de;border-radius:8px;font-size:14px}
 input{width:76%} button{width:22%;background:#185fa5;color:#fff;border:none;cursor:pointer}
 .flow{margin-top:12px;font-size:13px;color:#5b6472}
 .node{display:inline-block;padding:4px 10px;border:1px solid #ccd3de;border-radius:999px;margin:3px}
 .node.on{background:#e1f5ee;border-color:#0f6e56;color:#0f6e56}
</style></head><body>
<header>安途智眼 · 驾驶员安全智能体　<span style="font-size:13px;opacity:.8">agentArts 多智能体协同 Demo</span></header>
<div class="wrap">
 <div class="panel">
   <div class="cam">实时驾驶画面（接入摄像头 / 视频流）</div>
   <div class="gauge">当前状态：<span class="level" id="level">中度疲劳</span>
     <div id="metrics" style="font-size:13px;color:#5b6472;margin-top:6px"></div></div>
   <div class="flow">智能体协作：
     <span class="node" id="n0">主控</span>→
     <span class="node" id="n1">疲劳分析</span>｜
     <span class="node" id="n2">行为识别</span>→
     <span class="node" id="n3">预警决策</span>→
     <span class="node" id="n4">健康关怀</span></div>
 </div>
 <div class="panel">
   <div class="msgs" id="msgs"><div class="msg agent">您好，我是安途智眼安全主控智能体。请输入指令，例如「分析当前驾驶状态」。</div></div>
   <div style="margin-top:10px"><input id="q" placeholder="输入指令，如：分析当前驾驶状态"><button onclick="ask()">发送</button></div>
 </div>
</div>
<script>
 const state={level:"中度疲劳",perclos:0.42,blink_rate:6,yawn:2};
 document.getElementById('metrics').textContent=
   `PERCLOS ${state.perclos}　眨眼率 ${state.blink_rate}次/分　哈欠 ${state.yawn}次`;
 function add(cls,t){const d=document.getElementById('msgs');const m=document.createElement('div');m.className='msg '+cls;m.innerHTML=t;d.appendChild(m);d.scrollTop=d.scrollHeight;}
 async function ask(){
   const q=document.getElementById('q').value.trim();if(!q)return;
   add('user',q);document.getElementById('q').value='';
   for(let i=0;i<5;i++){document.getElementById('n'+i).classList.add('on');await new Promise(r=>setTimeout(r,260));}
   setTimeout(()=>add('agent',
     '<b>疲劳分析 Agent</b>：综合判定为<b>中度疲劳</b>。理由：60秒窗口内 PERCLOS=42%，眨眼率6次/分，打哈欠2次。<br>'+
     '<b>预警决策 Agent</b>：触发声光+震动预警，并推荐就近服务区。<br>'+
     '<b>健康关怀 Agent</b>：前方12公里有服务区，建议休息15分钟。'),400);
 }
</script></body></html>"""


@app.get("/", response_class=HTMLResponse)
def index():
    return PAGE


@app.get("/api/state")
def api_state():
    """对接真实系统时，替换为从感知服务读取的实时状态。"""
    return {"level": "中度疲劳", "perclos": 0.42, "blink_rate": 6, "yawn": 2}


@app.post("/api/ask")
def ask_agent(payload: dict):
    """对接真实系统时，替换为调用 AgentArts 已发布的 Agent API。"""
    question = payload.get("question", "")
    return {"answer": f"（Demo 占位）已收到指令：{question}。接入 AgentArts 后返回真实多智能体协同结果。"}


if __name__ == "__main__":
    uvicorn.run(app, host="127.0.0.1", port=8000)
