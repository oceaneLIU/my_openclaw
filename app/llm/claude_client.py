"""
Anthropic Claude LLM 客户端
"""

import logging
from typing import List, Dict, Any
from anthropic import AsyncAnthropic

from app.config import settings
from app.llm.router import BaseLLMClient

logger = logging.getLogger(__name__)


class ClaudeClient(BaseLLMClient):
    """Anthropic Claude API 客户端"""
    
    def __init__(self):
        self.client = AsyncAnthropic(
            api_key=settings.anthropic_api_key
        )
        self.default_model = "claude-3-5-sonnet-20241022"  # Claude 3.5 Sonnet
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        """
        Claude 聊天补全
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Returns:
            模型回复内容
        """
        # 提取 system 消息
        system_message = None
        chat_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                chat_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
        
        # Claude 要求第一条消息必须是 user
        if chat_messages and chat_messages[0]["role"] != "user":
            chat_messages.insert(0, {
                "role": "user",
                "content": "请开始对话"
            })
        
        response = await self.client.messages.create(
            model=self.default_model,
            max_tokens=max_tokens,
            system=system_message,
            messages=chat_messages,
            temperature=temperature
        )
        
        return response.content[0].text
    
    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        Claude 带工具调用的聊天
        
        Args:
            messages: 消息列表
            tools: 工具定义列表（OpenAI 格式）
            temperature: 温度参数
            
        Returns:
            包含回复内容和工具调用的字典
        """
        # 提取 system 消息
        system_message = None
        chat_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                chat_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
        
        # 转换工具格式为 Claude 格式
        claude_tools = []
        for tool in tools:
            if tool.get("type") == "function":
                func = tool["function"]
                claude_tools.append({
                    "name": func["name"],
                    "description": func.get("description", ""),
                    "input_schema": func.get("parameters", {"type": "object", "properties": {}})
                })
        
        response = await self.client.messages.create(
            model=self.default_model,
            max_tokens=2048,
            system=system_message,
            messages=chat_messages,
            tools=claude_tools if claude_tools else None,
            temperature=temperature
        )
        
        result = {
            "content": None,
            "tool_calls": []
        }
        
        for block in response.content:
            if block.type == "text":
                result["content"] = block.text
            elif block.type == "tool_use":
                result["tool_calls"].append({
                    "id": block.id,
                    "type": "function",
                    "function": {
                        "name": block.name,
                        "arguments": str(block.input) if block.input else "{}"
                    }
                })
        
        return result
    
    async def chat_stream(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ):
        """
        Claude 流式聊天补全
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Yields:
            流式响应内容
        """
        # 提取 system 消息
        system_message = None
        chat_messages = []
        
        for msg in messages:
            if msg["role"] == "system":
                system_message = msg["content"]
            else:
                chat_messages.append({
                    "role": msg["role"],
                    "content": msg["content"]
                })
        
        async with self.client.messages.stream(
            model=self.default_model,
            max_tokens=max_tokens,
            system=system_message,
            messages=chat_messages,
            temperature=temperature
        ) as stream:
            async for text in stream.text_stream:
                yield text
