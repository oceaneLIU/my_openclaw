"""
用户记忆模块
实现渐进式学习，让 AI 越用越懂用户
"""

from app.memory.user_memory import UserMemory, MemoryManager
from app.memory.contact_graph import ContactGraph, Contact
from app.memory.learning import InteractionLearner

__all__ = [
    "UserMemory",
    "MemoryManager", 
    "ContactGraph",
    "Contact",
    "InteractionLearner"
]
