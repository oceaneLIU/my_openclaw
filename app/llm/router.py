"""
LLM 路由层
统一管理多个 LLM 提供商的调用
"""

import logging
from typing import List, Dict, Any, Optional
from abc import ABC, abstractmethod

from app.config import settings

logger = logging.getLogger(__name__)


class BaseLLMClient(ABC):
    """LLM 客户端基类"""
    
    @abstractmethod
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        """
        聊天补全
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Returns:
            模型回复内容
        """
        pass
    
    @abstractmethod
    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        带工具调用的聊天
        
        Args:
            messages: 消息列表
            tools: 工具定义列表
            temperature: 温度参数
            
        Returns:
            包含回复内容和工具调用的字典
        """
        pass


class LLMRouter:
    """
    LLM 路由器
    
    统一管理多个 LLM 提供商，支持动态切换
    """
    
    def __init__(self):
        self._clients: Dict[str, BaseLLMClient] = {}
        self._default_provider = settings.default_llm_provider
        self._initialized = False
    
    def _lazy_init(self):
        """懒加载初始化客户端"""
        if self._initialized:
            return
        
        # 按需初始化客户端
        if settings.minimax_api_key:
            from app.llm.minimax import MiniMaxClient
            self._clients["minimax"] = MiniMaxClient()
            logger.info("MiniMax client initialized")
        
        if settings.openai_api_key:
            from app.llm.openai_client import OpenAIClient
            self._clients["openai"] = OpenAIClient()
            logger.info("OpenAI client initialized")
        
        if settings.anthropic_api_key:
            from app.llm.claude_client import ClaudeClient
            self._clients["claude"] = ClaudeClient()
            logger.info("Claude client initialized")
        
        self._initialized = True
        
        if not self._clients:
            logger.warning("No LLM clients configured!")
    
    def get_client(self, provider: str = None) -> BaseLLMClient:
        """
        获取指定提供商的客户端
        
        Args:
            provider: 提供商名称，如 minimax/openai/claude
            
        Returns:
            LLM 客户端实例
        """
        self._lazy_init()
        
        provider = provider or self._default_provider
        
        if provider not in self._clients:
            # 回退到第一个可用的客户端
            if self._clients:
                provider = list(self._clients.keys())[0]
                logger.warning(f"Provider not available, falling back to {provider}")
            else:
                raise RuntimeError("No LLM client available")
        
        return self._clients[provider]
    
    @property
    def available_providers(self) -> List[str]:
        """获取可用的提供商列表"""
        self._lazy_init()
        return list(self._clients.keys())
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        provider: str = None,
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        """
        聊天补全
        
        Args:
            messages: 消息列表
            provider: 指定使用的提供商
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Returns:
            模型回复内容
        """
        client = self.get_client(provider)
        
        try:
            return await client.chat(messages, temperature, max_tokens)
        except Exception as e:
            logger.error(f"Chat error with {provider}: {e}")
            
            # 尝试回退到其他提供商
            for fallback_provider in self.available_providers:
                if fallback_provider != provider:
                    try:
                        logger.info(f"Trying fallback provider: {fallback_provider}")
                        fallback_client = self.get_client(fallback_provider)
                        return await fallback_client.chat(messages, temperature, max_tokens)
                    except Exception as fe:
                        logger.error(f"Fallback error with {fallback_provider}: {fe}")
            
            raise
    
    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        provider: str = None,
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        带工具调用的聊天
        
        Args:
            messages: 消息列表
            tools: 工具定义列表
            provider: 指定使用的提供商
            temperature: 温度参数
            
        Returns:
            包含回复内容和工具调用的字典
        """
        client = self.get_client(provider)
        return await client.chat_with_tools(messages, tools, temperature)


# 全局 LLM 路由实例
llm_router = LLMRouter()
