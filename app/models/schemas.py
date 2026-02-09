"""
Pydantic 数据模型
用于数据验证和序列化
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from enum import Enum
from pydantic import BaseModel, Field


class TaskStatus(str, Enum):
    """任务状态"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class TaskType(str, Enum):
    """任务类型"""
    CHAT = "chat"
    PDF_SPLIT = "pdf_split"
    PDF_MERGE = "pdf_merge"
    PDF_EXTRACT = "pdf_extract"
    TEXT_GENERATE = "text_generate"
    CHAT_ANALYZE = "chat_analyze"
    IMAGE_OCR = "image_ocr"


class MessageType(str, Enum):
    """消息类型"""
    TEXT = "text"
    IMAGE = "image"
    VOICE = "voice"
    VIDEO = "video"
    FILE = "file"
    EVENT = "event"


# ============ 用户相关 ============

class UserBase(BaseModel):
    """用户基础信息"""
    openid: str
    unionid: Optional[str] = None
    nickname: Optional[str] = None
    avatar_url: Optional[str] = None


class UserCreate(UserBase):
    """创建用户"""
    pass


class User(UserBase):
    """用户完整信息"""
    id: int
    created_at: datetime
    updated_at: datetime
    last_active_at: datetime
    status: int = 1
    
    class Config:
        from_attributes = True


class UserSettings(BaseModel):
    """用户设置"""
    user_id: int
    preferred_llm: str = "minimax"
    language: str = "zh-CN"
    daily_quota: int = 100
    quota_used_today: int = 0
    settings: Optional[Dict[str, Any]] = None
    
    class Config:
        from_attributes = True


# ============ 任务相关 ============

class TaskBase(BaseModel):
    """任务基础信息"""
    task_type: TaskType
    input_data: Optional[Dict[str, Any]] = None


class TaskCreate(TaskBase):
    """创建任务"""
    user_id: int


class Task(TaskBase):
    """任务完整信息"""
    id: int
    task_id: str
    user_id: int
    status: TaskStatus = TaskStatus.PENDING
    output_data: Optional[Dict[str, Any]] = None
    error_message: Optional[str] = None
    llm_provider: Optional[str] = None
    llm_model: Optional[str] = None
    tokens_used: int = 0
    created_at: datetime
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    class Config:
        from_attributes = True


class TaskResult(BaseModel):
    """任务结果"""
    task_id: str
    status: TaskStatus
    result: Optional[Any] = None
    error: Optional[str] = None


# ============ 消息相关 ============

class MessageBase(BaseModel):
    """消息基础信息"""
    msg_type: MessageType
    content: Optional[str] = None
    media_id: Optional[str] = None


class MessageCreate(MessageBase):
    """创建消息"""
    msg_id: str
    user_id: int
    direction: int = 1  # 1=用户发送, 2=系统回复


class Message(MessageBase):
    """消息完整信息"""
    id: int
    msg_id: str
    user_id: int
    direction: int
    task_id: Optional[int] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============ 文件相关 ============

class FileBase(BaseModel):
    """文件基础信息"""
    original_name: str
    file_type: str
    file_size: int


class FileCreate(FileBase):
    """创建文件记录"""
    file_id: str
    user_id: int
    oss_key: str
    oss_url: Optional[str] = None


class File(FileBase):
    """文件完整信息"""
    id: int
    file_id: str
    user_id: int
    task_id: Optional[int] = None
    oss_key: str
    oss_url: Optional[str] = None
    status: int = 1
    expires_at: Optional[datetime] = None
    created_at: datetime
    
    class Config:
        from_attributes = True


# ============ API 响应 ============

class APIResponse(BaseModel):
    """通用 API 响应"""
    success: bool = True
    message: str = "ok"
    data: Optional[Any] = None


class ErrorResponse(BaseModel):
    """错误响应"""
    success: bool = False
    message: str
    error_code: Optional[str] = None


# ============ 微信消息 ============

class WeChatMessage(BaseModel):
    """微信消息"""
    ToUserName: str
    FromUserName: str
    CreateTime: int
    MsgType: str
    MsgId: Optional[str] = None
    Content: Optional[str] = None
    PicUrl: Optional[str] = None
    MediaId: Optional[str] = None
    Format: Optional[str] = None
    Recognition: Optional[str] = None
    Title: Optional[str] = None
    Description: Optional[str] = None
    Event: Optional[str] = None
    EventKey: Optional[str] = None


class WeChatTextReply(BaseModel):
    """微信文本回复"""
    ToUserName: str
    FromUserName: str
    CreateTime: int
    MsgType: str = "text"
    Content: str
