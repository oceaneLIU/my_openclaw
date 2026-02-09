"""
联系人图谱
存储和管理用户提到的联系人信息
"""

import json
import logging
from datetime import datetime
from typing import Optional, List, Dict, Any
from dataclasses import dataclass, field, asdict
from enum import Enum
import redis.asyncio as redis

from app.config import settings

logger = logging.getLogger(__name__)


class RelationshipType(str, Enum):
    """关系类型"""
    FAMILY = "家人"
    FRIEND = "朋友"
    COLLEAGUE = "同事"
    LEADER = "领导"
    SUBORDINATE = "下属"
    CLIENT = "客户"
    PARTNER = "合作伙伴"
    CLASSMATE = "同学"
    TEACHER = "老师"
    OTHER = "其他"


@dataclass
class Contact:
    """联系人信息"""
    name: str
    relationship: str = "未知"
    
    # 特征标签
    traits: List[str] = field(default_factory=list)
    
    # 兴趣爱好
    interests: List[str] = field(default_factory=list)
    
    # 沟通风格偏好
    communication_style: str = ""  # 如：正式、随意、幽默
    
    # 重要日期
    important_dates: Dict[str, str] = field(default_factory=dict)  # {"birthday": "01-15", "anniversary": "06-20"}
    
    # 备注
    notes: List[str] = field(default_factory=list)
    
    # 交互历史摘要
    interaction_summary: str = ""
    
    # 元数据
    first_mentioned: str = field(default_factory=lambda: datetime.now().isoformat())
    last_mentioned: str = field(default_factory=lambda: datetime.now().isoformat())
    mention_count: int = 1
    
    def add_trait(self, trait: str):
        """添加特征"""
        if trait and trait not in self.traits:
            self.traits.append(trait)
    
    def add_interest(self, interest: str):
        """添加兴趣"""
        if interest and interest not in self.interests:
            self.interests.append(interest)
    
    def add_note(self, note: str):
        """添加备注"""
        if note and note not in self.notes:
            self.notes.append(note)
            # 保持备注数量限制
            if len(self.notes) > 10:
                self.notes = self.notes[-10:]
    
    def update_mention(self):
        """更新提及信息"""
        self.last_mentioned = datetime.now().isoformat()
        self.mention_count += 1
    
    def get_summary(self) -> str:
        """获取联系人摘要"""
        parts = [f"{self.name}（{self.relationship}）"]
        
        if self.traits:
            parts.append(f"特点：{', '.join(self.traits[:3])}")
        if self.interests:
            parts.append(f"兴趣：{', '.join(self.interests[:3])}")
        if self.communication_style:
            parts.append(f"沟通风格：{self.communication_style}")
        
        return " | ".join(parts)
    
    def to_dict(self) -> dict:
        return asdict(self)
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Contact':
        return cls(**data)


@dataclass
class ContactGraph:
    """联系人图谱"""
    user_id: str
    contacts: Dict[str, Contact] = field(default_factory=dict)  # name -> Contact
    
    # 关系分组
    groups: Dict[str, List[str]] = field(default_factory=dict)  # relationship -> [names]
    
    # 元数据
    created_at: str = field(default_factory=lambda: datetime.now().isoformat())
    updated_at: str = field(default_factory=lambda: datetime.now().isoformat())
    
    def add_or_update_contact(self, contact: Contact):
        """添加或更新联系人"""
        name = contact.name
        
        if name in self.contacts:
            # 合并信息
            existing = self.contacts[name]
            
            # 更新关系（如果新的更具体）
            if contact.relationship != "未知" and existing.relationship == "未知":
                existing.relationship = contact.relationship
            
            # 合并特征和兴趣
            for trait in contact.traits:
                existing.add_trait(trait)
            for interest in contact.interests:
                existing.add_interest(interest)
            
            # 更新沟通风格
            if contact.communication_style:
                existing.communication_style = contact.communication_style
            
            # 合并备注
            for note in contact.notes:
                existing.add_note(note)
            
            # 合并重要日期
            existing.important_dates.update(contact.important_dates)
            
            existing.update_mention()
        else:
            self.contacts[name] = contact
        
        # 更新分组
        self._update_groups()
        self.updated_at = datetime.now().isoformat()
    
    def _update_groups(self):
        """更新关系分组"""
        self.groups = {}
        for name, contact in self.contacts.items():
            rel = contact.relationship
            if rel not in self.groups:
                self.groups[rel] = []
            if name not in self.groups[rel]:
                self.groups[rel].append(name)
    
    def get_contact(self, name: str) -> Optional[Contact]:
        """获取联系人"""
        # 精确匹配
        if name in self.contacts:
            return self.contacts[name]
        
        # 模糊匹配（包含关系）
        for contact_name, contact in self.contacts.items():
            if name in contact_name or contact_name in name:
                return contact
        
        return None
    
    def get_contacts_by_relationship(self, relationship: str) -> List[Contact]:
        """按关系获取联系人"""
        return [
            self.contacts[name] 
            for name in self.groups.get(relationship, [])
        ]
    
    def get_frequently_mentioned(self, top_n: int = 5) -> List[Contact]:
        """获取最常提及的联系人"""
        sorted_contacts = sorted(
            self.contacts.values(),
            key=lambda c: c.mention_count,
            reverse=True
        )
        return sorted_contacts[:top_n]
    
    def search_contacts(self, query: str) -> List[Contact]:
        """搜索联系人"""
        query = query.lower()
        results = []
        
        for contact in self.contacts.values():
            # 搜索名字
            if query in contact.name.lower():
                results.append(contact)
                continue
            
            # 搜索关系
            if query in contact.relationship.lower():
                results.append(contact)
                continue
            
            # 搜索特征
            if any(query in t.lower() for t in contact.traits):
                results.append(contact)
                continue
        
        return results
    
    def generate_context(self, mentioned_names: List[str] = None) -> str:
        """
        生成联系人上下文
        
        Args:
            mentioned_names: 本次对话中提到的名字
        """
        parts = []
        
        if mentioned_names:
            # 生成提到的人的详细信息
            for name in mentioned_names:
                contact = self.get_contact(name)
                if contact:
                    parts.append(contact.get_summary())
        
        if not parts and self.contacts:
            # 如果没有特定提及，展示最常联系的人
            frequent = self.get_frequently_mentioned(3)
            if frequent:
                parts.append("用户常提及的人：")
                for c in frequent:
                    parts.append(f"  - {c.get_summary()}")
        
        if not parts:
            return ""
        
        return "【联系人信息】\n" + "\n".join(parts)
    
    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "contacts": {name: c.to_dict() for name, c in self.contacts.items()},
            "groups": self.groups,
            "created_at": self.created_at,
            "updated_at": self.updated_at
        }
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ContactGraph':
        contacts = {
            name: Contact.from_dict(c_data) 
            for name, c_data in data.get("contacts", {}).items()
        }
        return cls(
            user_id=data["user_id"],
            contacts=contacts,
            groups=data.get("groups", {}),
            created_at=data.get("created_at", datetime.now().isoformat()),
            updated_at=data.get("updated_at", datetime.now().isoformat())
        )


class ContactGraphManager:
    """联系人图谱管理器"""
    
    KEY_PREFIX = "contact_graph:"
    TTL = 60 * 60 * 24 * 90  # 90 天
    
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
    
    async def get_graph(self, user_id: str) -> ContactGraph:
        """获取用户的联系人图谱"""
        try:
            r = await self._get_redis()
            key = f"{self.KEY_PREFIX}{user_id}"
            
            data = await r.get(key)
            if data:
                return ContactGraph.from_dict(json.loads(data))
            else:
                return ContactGraph(user_id=user_id)
                
        except Exception as e:
            logger.error(f"Error getting contact graph: {e}")
            return ContactGraph(user_id=user_id)
    
    async def save_graph(self, graph: ContactGraph):
        """保存联系人图谱"""
        try:
            r = await self._get_redis()
            key = f"{self.KEY_PREFIX}{graph.user_id}"
            
            graph.updated_at = datetime.now().isoformat()
            data = json.dumps(graph.to_dict(), ensure_ascii=False)
            
            await r.setex(key, self.TTL, data)
            
        except Exception as e:
            logger.error(f"Error saving contact graph: {e}")
    
    async def add_contact(self, user_id: str, contact: Contact):
        """添加联系人"""
        graph = await self.get_graph(user_id)
        graph.add_or_update_contact(contact)
        await self.save_graph(graph)
    
    async def delete_graph(self, user_id: str):
        """删除用户的联系人图谱"""
        try:
            r = await self._get_redis()
            key = f"{self.KEY_PREFIX}{user_id}"
            await r.delete(key)
        except Exception as e:
            logger.error(f"Error deleting contact graph: {e}")


# 全局管理器实例
contact_manager = ContactGraphManager()
