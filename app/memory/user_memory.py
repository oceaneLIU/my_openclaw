"""
用户记忆管理
存储和管理用户画像、偏好、交互历史
"""

import json
import logging
from datetime import datetime, timedelta
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)


class PreferenceKey(str, Enum):
    """偏好类型"""
    WRITING_STYLE = "writing_style"      # 写作风格：简洁/详细/幽默
    FORMALITY = "formality"              # 正式程度：正式/随意/适中
    EMOJI_USAGE = "emoji_usage"          # emoji使用：常用/偶尔/不用
    RESPONSE_LENGTH = "response_length"  # 回复长度偏好
    LANGUAGE_STYLE = "language_style"    # 语言风格特点


@dataclass
class UserPreferences:
    """用户偏好"""
    writing_style: str = "适中"
    formality: str = "适中"
    emoji_usage: str = "偶尔"
    response_length: str = "适中"
    custom_preferences: Dict[str, Any] = field(default_factory=dict)
    
    # 置信度（0-1），表示这个偏好的可靠程度
    confidence: Dict[str, float] = field(default_factory=dict)
    
    def update(self, key: str, value: str, confidence_delta: float = 0.1):
        """更新偏好，增加置信度"""
        if hasattr(self, key):
            setattr(self, key, value)
            current_confidence = self.confidence.get(key, 0.5)
            self.confidence[key] = min(1.0, current_confidence + confidence_delta)
        else:
            self.custom_preferences[key] = value


@dataclass
class ConversationSummary:
    """对话摘要"""
    date: str
    topic: str
    key_points: List[str]
    mentioned_contacts: List[str]
    user_feedback: Optional[str] = None  # 用户反馈（满意/不满意）


@dataclass
class UserMemory:
    """用户记忆"""
    user_id: str
    openid: str
    
    # 基本信息（用户主动告知的）
    nickname: Optional[str] = None
    self_introduction: Optional[str] = None
    occupation: Optional[str] = None
    
    # 偏好
    preferences: UserPreferences = field(default_factory=UserPreferences)
    
    # 常用任务类型统计
    task_stats: Dict[str, int] = field(default_factory=dict)
    
    # 最近对话摘要（保留最近 N 条）
    conversation_summaries: List[ConversationSummary] = field(default_factory=list)
    
    # 用户常用的表达/词汇
    common_phrases: List[str] = field(default_factory=list)
    
    # 元数据
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    interaction_count: int = 0
    
    def to_dict(self) -> dict:
        """转换为字典"""
        data = asdict(self)
        # 处理嵌套的 dataclass
        data['preferences'] = asdict(self.preferences)
        data['conversation_summaries'] = [
            asdict(s) if isinstance(s, ConversationSummary) else s 
            for s in self.conversation_summaries
        ]
        return data
    
    @classmethod
    def from_dict(cls, data: dict) -> 'UserMemory':
        """从字典创建"""
        # 处理偏好
        if 'preferences' in data and isinstance(data['preferences'], dict):
            data['preferences'] = UserPreferences(**data['preferences'])
        
        # 处理对话摘要
        if 'conversation_summaries' in data:
            data['conversation_summaries'] = [
                ConversationSummary(**s) if isinstance(s, dict) else s
                for s in data['conversation_summaries']
            ]
        
        return cls(**data)
    
    def add_conversation_summary(self, summary: ConversationSummary, max_summaries: int = 20):
        """添加对话摘要，保持最大数量限制"""
        self.conversation_summaries.append(summary)
        if len(self.conversation_summaries) > max_summaries:
            self.conversation_summaries = self.conversation_summaries[-max_summaries:]
    
    def increment_task_stat(self, task_type: str):
        """增加任务类型统计"""
        self.task_stats[task_type] = self.task_stats.get(task_type, 0) + 1
    
    def get_most_used_tasks(self, top_n: int = 3) -> List[tuple]:
        """获取最常用的任务类型"""
        sorted_tasks = sorted(self.task_stats.items(), key=lambda x: x[1], reverse=True)
        return sorted_tasks[:top_n]
    
    def generate_context_prompt(self) -> str:
        """生成个性化的上下文提示词"""
        parts = []
        
        # 基本信息
        if self.nickname:
            parts.append(f"用户昵称：{self.nickname}")
        if self.occupation:
            parts.append(f"用户职业：{self.occupation}")
        
        # 偏好
        pref = self.preferences
        style_desc = []
        if pref.writing_style != "适中":
            style_desc.append(f"喜欢{pref.writing_style}的表达")
        if pref.formality != "适中":
            style_desc.append(f"偏好{pref.formality}的语气")
        if pref.emoji_usage == "常用":
            style_desc.append("喜欢使用 emoji")
        elif pref.emoji_usage == "不用":
            style_desc.append("不喜欢 emoji")
        
        if style_desc:
            parts.append(f"表达偏好：{', '.join(style_desc)}")
        
        # 常用任务
        top_tasks = self.get_most_used_tasks(3)
        if top_tasks:
            task_names = [t[0] for t in top_tasks]
            parts.append(f"常用功能：{', '.join(task_names)}")
        
        # 最近话题
        if self.conversation_summaries:
            recent = self.conversation_summaries[-3:]
            topics = [s.topic for s in recent if s.topic]
            if topics:
                parts.append(f"最近聊过：{', '.join(topics)}")
        
        if not parts:
            return ""
        
        return "【用户画像】\n" + "\n".join(parts)


class MemoryManager:
    """记忆管理器"""
    
    MEMORY_KEY_PREFIX = "user_memory:"
    MEMORY_TTL = 60 * 60 * 24 * 90  # 90 天过期
    
    def __init__(self):
        self._redis: Optional[redis.Redis] = None
    
    async def _get_redis(self) -> redis.Redis:
        """获取 Redis 连接"""
        if self._redis is None:
            self._redis = redis.Redis(
                host=settings.redis_host,
                port=settings.redis_port,
                password=settings.redis_password or None,
                db=settings.redis_db,
                decode_responses=True
            )
        return self._redis
    
    def _get_key(self, user_id: str) -> str:
        """获取 Redis key"""
        return f"{self.MEMORY_KEY_PREFIX}{user_id}"
    
    async def get_memory(self, user_id: str, openid: str = None) -> UserMemory:
        """
        获取用户记忆，不存在则创建新的
        
        Args:
            user_id: 用户ID
            openid: 微信 OpenID
            
        Returns:
            用户记忆对象
        """
        try:
            r = await self._get_redis()
            key = self._get_key(user_id)
            
            data = await r.get(key)
            
            if data:
                memory_dict = json.loads(data)
                return UserMemory.from_dict(memory_dict)
            else:
                # 创建新的记忆
                return UserMemory(
                    user_id=user_id,
                    openid=openid or user_id
                )
                
        except Exception as e:
            logger.error(f"Error getting user memory: {e}")
            return UserMemory(user_id=user_id, openid=openid or user_id)
    
    async def save_memory(self, memory: UserMemory):
        """
        保存用户记忆
        
        Args:
            memory: 用户记忆对象
        """
        try:
            r = await self._get_redis()
            key = self._get_key(memory.user_id)
            
            memory.updated_at = datetime.now().isoformat()
            data = json.dumps(memory.to_dict(), ensure_ascii=False)
            
            await r.setex(key, self.MEMORY_TTL, data)
            
        except Exception as e:
            logger.error(f"Error saving user memory: {e}")
    
    async def update_interaction_count(self, user_id: str):
        """增加交互计数"""
        memory = await self.get_memory(user_id)
        memory.interaction_count += 1
        await self.save_memory(memory)
    
    async def delete_memory(self, user_id: str):
        """删除用户记忆（用户要求时）"""
        try:
            r = await self._get_redis()
            key = self._get_key(user_id)
            await r.delete(key)
            logger.info(f"Deleted memory for user {user_id}")
        except Exception as e:
            logger.error(f"Error deleting user memory: {e}")


# 全局记忆管理器实例
memory_manager = MemoryManager()
