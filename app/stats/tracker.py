"""
数据追踪器
统计用户量、消息量、留存率等关键指标
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from collections import defaultdict
import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)


class StatsTracker:
    """数据统计追踪器"""
    
    KEY_PREFIX = "stats:"
    
    def __init__(self):
        self._redis: Optional[redis.Redis] = None
    
    async def _get_redis(self) -> redis.Redis:
        if self._redis is None:
            self._redis = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                password=settings.redis_password or None,
                db=settings.redis_db,
                decode_responses=True
            )
        return self._redis
    
    def _today(self) -> str:
        return datetime.now().strftime("%Y-%m-%d")
    
    def _hour(self) -> str:
        return datetime.now().strftime("%Y-%m-%d-%H")
    
    # ============ 用户统计 ============
    
    async def track_new_user(self, openid: str):
        """记录新用户"""
        r = await self._get_redis()
        today = self._today()
        
        # 总用户数
        await r.sadd(f"{self.KEY_PREFIX}users:all", openid)
        # 今日新增
        await r.sadd(f"{self.KEY_PREFIX}users:new:{today}", openid)
        # 设置30天过期
        await r.expire(f"{self.KEY_PREFIX}users:new:{today}", 86400 * 30)
    
    async def track_active_user(self, openid: str):
        """记录活跃用户"""
        r = await self._get_redis()
        today = self._today()
        
        # 今日活跃
        await r.sadd(f"{self.KEY_PREFIX}users:active:{today}", openid)
        await r.expire(f"{self.KEY_PREFIX}users:active:{today}", 86400 * 30)
        
        # 记录用户活跃日期（用于计算留存）
        await r.sadd(f"{self.KEY_PREFIX}user:{openid}:active_days", today)
    
    async def get_user_stats(self) -> Dict[str, Any]:
        """获取用户统计"""
        r = await self._get_redis()
        today = self._today()
        yesterday = (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d")
        
        total_users = await r.scard(f"{self.KEY_PREFIX}users:all")
        new_today = await r.scard(f"{self.KEY_PREFIX}users:new:{today}")
        active_today = await r.scard(f"{self.KEY_PREFIX}users:active:{today}")
        active_yesterday = await r.scard(f"{self.KEY_PREFIX}users:active:{yesterday}")
        
        # 计算次日留存（昨天的新用户中，今天还活跃的比例）
        yesterday_new = await r.smembers(f"{self.KEY_PREFIX}users:new:{yesterday}")
        today_active = await r.smembers(f"{self.KEY_PREFIX}users:active:{today}")
        
        if yesterday_new:
            retained = len(set(yesterday_new) & set(today_active))
            retention_rate = retained / len(yesterday_new) * 100
        else:
            retention_rate = 0
        
        return {
            "total_users": total_users,
            "new_today": new_today,
            "active_today": active_today,
            "active_yesterday": active_yesterday,
            "retention_rate": f"{retention_rate:.1f}%"
        }
    
    # ============ 消息统计 ============
    
    async def track_message(self, msg_type: str, task_type: str = "chat"):
        """记录消息"""
        r = await self._get_redis()
        today = self._today()
        hour = self._hour()
        
        # 今日消息总数
        await r.incr(f"{self.KEY_PREFIX}messages:{today}")
        # 小时级消息数（用于看趋势）
        await r.incr(f"{self.KEY_PREFIX}messages:hourly:{hour}")
        await r.expire(f"{self.KEY_PREFIX}messages:hourly:{hour}", 86400 * 7)
        
        # 按类型统计
        await r.incr(f"{self.KEY_PREFIX}messages:{today}:type:{msg_type}")
        await r.incr(f"{self.KEY_PREFIX}messages:{today}:task:{task_type}")
    
    async def get_message_stats(self) -> Dict[str, Any]:
        """获取消息统计"""
        r = await self._get_redis()
        today = self._today()
        
        total_today = await r.get(f"{self.KEY_PREFIX}messages:{today}") or 0
        
        # 获取任务类型分布
        task_types = ["chat", "greeting", "pdf_split", "chat_analyze"]
        task_stats = {}
        for task in task_types:
            count = await r.get(f"{self.KEY_PREFIX}messages:{today}:task:{task}") or 0
            task_stats[task] = int(count)
        
        return {
            "total_today": int(total_today),
            "by_task_type": task_stats
        }
    
    # ============ 功能使用统计 ============
    
    async def track_feature_use(self, feature: str, openid: str = None):
        """记录功能使用"""
        r = await self._get_redis()
        today = self._today()
        
        await r.incr(f"{self.KEY_PREFIX}feature:{feature}:{today}")
        
        if openid:
            await r.sadd(f"{self.KEY_PREFIX}feature:{feature}:users:{today}", openid)
    
    async def get_feature_stats(self) -> Dict[str, int]:
        """获取功能使用统计"""
        r = await self._get_redis()
        today = self._today()
        
        features = ["greeting", "pdf", "chat_analyze", "memory_view", "share"]
        stats = {}
        for f in features:
            count = await r.get(f"{self.KEY_PREFIX}feature:{f}:{today}") or 0
            stats[f] = int(count)
        
        return stats
    
    # ============ 分享追踪 ============
    
    async def track_share(self, openid: str, share_type: str = "general"):
        """记录分享行为"""
        r = await self._get_redis()
        today = self._today()
        
        await r.incr(f"{self.KEY_PREFIX}shares:{today}")
        await r.sadd(f"{self.KEY_PREFIX}shares:users:{today}", openid)
        await r.incr(f"{self.KEY_PREFIX}shares:{share_type}:{today}")
    
    # ============ 反馈统计 ============
    
    async def track_feedback(self, openid: str, feedback_type: str, content: str):
        """记录用户反馈"""
        r = await self._get_redis()
        
        feedback = {
            "openid": openid,
            "type": feedback_type,
            "content": content,
            "time": datetime.now().isoformat()
        }
        
        # 存入列表
        await r.lpush(f"{self.KEY_PREFIX}feedbacks", json.dumps(feedback, ensure_ascii=False))
        # 只保留最近500条
        await r.ltrim(f"{self.KEY_PREFIX}feedbacks", 0, 499)
    
    async def get_recent_feedbacks(self, limit: int = 50) -> List[Dict]:
        """获取最近的反馈"""
        r = await self._get_redis()
        
        feedbacks = await r.lrange(f"{self.KEY_PREFIX}feedbacks", 0, limit - 1)
        return [json.loads(f) for f in feedbacks]
    
    # ============ 汇总报告 ============
    
    async def get_daily_report(self) -> Dict[str, Any]:
        """获取每日报告"""
        user_stats = await self.get_user_stats()
        message_stats = await self.get_message_stats()
        feature_stats = await self.get_feature_stats()
        
        return {
            "date": self._today(),
            "users": user_stats,
            "messages": message_stats,
            "features": feature_stats,
            "generated_at": datetime.now().isoformat()
        }


# 全局实例
stats_tracker = StatsTracker()
