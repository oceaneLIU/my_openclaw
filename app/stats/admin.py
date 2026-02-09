"""
简易管理后台接口
查看数据统计，无需复杂的管理界面
"""

import logging
from typing import Optional
from fastapi import APIRouter, Query, HTTPException
from fastapi.responses import HTMLResponse

from app.config import settings
from app.stats.tracker import stats_tracker

logger = logging.getLogger(__name__)

admin_router = APIRouter()

# 简单的密码保护（生产环境建议用更安全的方式）
ADMIN_PASSWORD = "openclaw2024"


def verify_password(password: str) -> bool:
    """验证管理密码"""
    return password == ADMIN_PASSWORD


@admin_router.get("/stats")
async def get_stats(password: str = Query(..., description="管理密码")):
    """
    获取数据统计（JSON格式）
    
    访问方式：/admin/stats?password=xxx
    """
    if not verify_password(password):
        raise HTTPException(status_code=403, detail="密码错误")
    
    return await stats_tracker.get_daily_report()


@admin_router.get("/dashboard", response_class=HTMLResponse)
async def dashboard(password: str = Query(..., description="管理密码")):
    """
    简易数据看板（HTML页面）
    
    访问方式：/admin/dashboard?password=xxx
    """
    if not verify_password(password):
        raise HTTPException(status_code=403, detail="密码错误")
    
    report = await stats_tracker.get_daily_report()
    users = report["users"]
    messages = report["messages"]
    features = report["features"]
    
    html = f"""
    <!DOCTYPE html>
    <html>
    <head>
        <title>OpenClaw 数据看板</title>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <style>
            body {{
                font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
                max-width: 800px;
                margin: 0 auto;
                padding: 20px;
                background: #f5f5f5;
            }}
            h1 {{
                color: #333;
                border-bottom: 2px solid #07c160;
                padding-bottom: 10px;
            }}
            .card {{
                background: white;
                border-radius: 10px;
                padding: 20px;
                margin: 15px 0;
                box-shadow: 0 2px 10px rgba(0,0,0,0.1);
            }}
            .card h2 {{
                margin-top: 0;
                color: #07c160;
            }}
            .metric {{
                display: inline-block;
                margin: 10px 20px 10px 0;
            }}
            .metric .value {{
                font-size: 32px;
                font-weight: bold;
                color: #333;
            }}
            .metric .label {{
                font-size: 14px;
                color: #666;
            }}
            .highlight {{
                color: #07c160;
            }}
            table {{
                width: 100%;
                border-collapse: collapse;
            }}
            td, th {{
                padding: 8px 12px;
                text-align: left;
                border-bottom: 1px solid #eee;
            }}
            .refresh {{
                color: #999;
                font-size: 12px;
            }}
        </style>
    </head>
    <body>
        <h1>📊 OpenClaw 数据看板</h1>
        <p class="refresh">数据时间：{report['date']} | <a href="javascript:location.reload()">刷新</a></p>
        
        <div class="card">
            <h2>👥 用户数据</h2>
            <div class="metric">
                <div class="value highlight">{users['total_users']}</div>
                <div class="label">总用户数</div>
            </div>
            <div class="metric">
                <div class="value">{users['new_today']}</div>
                <div class="label">今日新增</div>
            </div>
            <div class="metric">
                <div class="value">{users['active_today']}</div>
                <div class="label">今日活跃</div>
            </div>
            <div class="metric">
                <div class="value">{users['retention_rate']}</div>
                <div class="label">次日留存率</div>
            </div>
        </div>
        
        <div class="card">
            <h2>💬 消息数据</h2>
            <div class="metric">
                <div class="value highlight">{messages['total_today']}</div>
                <div class="label">今日消息数</div>
            </div>
            <table>
                <tr><th>任务类型</th><th>数量</th></tr>
                <tr><td>智能对话</td><td>{messages['by_task_type'].get('chat', 0)}</td></tr>
                <tr><td>祝福生成</td><td>{messages['by_task_type'].get('greeting', 0)}</td></tr>
                <tr><td>PDF处理</td><td>{messages['by_task_type'].get('pdf_split', 0)}</td></tr>
                <tr><td>聊天分析</td><td>{messages['by_task_type'].get('chat_analyze', 0)}</td></tr>
            </table>
        </div>
        
        <div class="card">
            <h2>🎯 功能使用</h2>
            <table>
                <tr><th>功能</th><th>使用次数</th></tr>
                <tr><td>祝福语生成</td><td>{features.get('greeting', 0)}</td></tr>
                <tr><td>PDF处理</td><td>{features.get('pdf', 0)}</td></tr>
                <tr><td>聊天分析</td><td>{features.get('chat_analyze', 0)}</td></tr>
                <tr><td>查看记忆</td><td>{features.get('memory_view', 0)}</td></tr>
                <tr><td>分享</td><td>{features.get('share', 0)}</td></tr>
            </table>
        </div>
        
        <div class="card">
            <h2>🎯 春节目标进度</h2>
            <div class="metric">
                <div class="value">{users['total_users']} / 500</div>
                <div class="label">用户目标</div>
            </div>
            <div style="background:#eee;border-radius:10px;height:20px;margin:10px 0;">
                <div style="background:#07c160;border-radius:10px;height:20px;width:{min(100, users['total_users']/5)}%;"></div>
            </div>
        </div>
    </body>
    </html>
    """
    
    return html


@admin_router.get("/feedbacks")
async def get_feedbacks(
    password: str = Query(..., description="管理密码"),
    limit: int = Query(50, description="数量限制")
):
    """获取用户反馈列表"""
    if not verify_password(password):
        raise HTTPException(status_code=403, detail="密码错误")
    
    feedbacks = await stats_tracker.get_recent_feedbacks(limit)
    return {"feedbacks": feedbacks, "count": len(feedbacks)}
