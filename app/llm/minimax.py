"""
MiniMax LLM 客户端
"""

import logging
from typing import List, Dict, Any
import httpx

from app.config import settings
from app.llm.router import BaseLLMClient

logger = logging.getLogger(__name__)


class MiniMaxClient(BaseLLMClient):
    """MiniMax API 客户端"""
    
    BASE_URL = "https://api.minimax.chat/v1"
    
    def __init__(self):
        self.group_id = settings.minimax_group_id
        self.api_key = settings.minimax_api_key
        self.default_model = "abab6.5s-chat"  # MiniMax 最新模型
    
    def _get_headers(self) -> Dict[str, str]:
        """获取请求头"""
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json"
        }
    
    async def chat(
        self,
        messages: List[Dict[str, str]],
        temperature: float = 0.7,
        max_tokens: int = 2048
    ) -> str:
        """
        MiniMax 聊天补全
        
        Args:
            messages: 消息列表
            temperature: 温度参数
            max_tokens: 最大 token 数
            
        Returns:
            模型回复内容
        """
        url = f"{self.BASE_URL}/text/chatcompletion_v2"
        
        # 转换消息格式
        mm_messages = []
        for msg in messages:
            role = msg["role"]
            if role == "system":
                # MiniMax 的 system 消息需要特殊处理
                role = "system"
            mm_messages.append({
                "sender_type": role.upper() if role != "assistant" else "BOT",
                "sender_name": role,
                "text": msg["content"]
            })
        
        payload = {
            "model": self.default_model,
            "messages": mm_messages,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "stream": False
        }
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                url,
                headers=self._get_headers(),
                json=payload
            )
            response.raise_for_status()
            data = response.json()
        
        # 解析响应
        if "choices" in data and len(data["choices"]) > 0:
            return data["choices"][0]["message"]["content"]
        elif "reply" in data:
            return data["reply"]
        else:
            logger.error(f"Unexpected MiniMax response: {data}")
            raise ValueError("Invalid response from MiniMax API")
    
    async def chat_with_tools(
        self,
        messages: List[Dict[str, str]],
        tools: List[Dict[str, Any]],
        temperature: float = 0.7
    ) -> Dict[str, Any]:
        """
        MiniMax 带工具调用的聊天
        
        Args:
            messages: 消息列表
            tools: 工具定义列表
            temperature: 温度参数
            
        Returns:
            包含回复内容和工具调用的字典
        """
        url = f"{self.BASE_URL}/text/chatcompletion_v2"
        
        # 转换消息格式
        mm_messages = []
        for msg in messages:
            role = msg["role"]
            mm_messages.append({
                "sender_type": role.upper() if role != "assistant" else "BOT",
                "sender_name": role,
                "text": msg["content"]
            })
        
        # 转换工具格式为 MiniMax 格式
        mm_functions = []
        for tool in tools:
            if tool.get("type") == "function":
                func = tool["function"]
                mm_functions.append({
                    "name": func["name"],
                    "description": func.get("description", ""),
                    "parameters": func.get("parameters", {})
                })
        
        payload = {
            "model": self.default_model,
            "messages": mm_messages,
            "temperature": temperature,
            "stream": False
        }
        
        if mm_functions:
            payload["functions"] = mm_functions
            payload["function_call"] = "auto"
        
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                url,
                headers=self._get_headers(),
                json=payload
            )
            response.raise_for_status()
            data = response.json()
        
        # 解析响应
        result = {
            "content": None,
            "tool_calls": []
        }
        
        if "choices" in data and len(data["choices"]) > 0:
            choice = data["choices"][0]
            message = choice.get("message", {})
            
            result["content"] = message.get("content")
            
            # 检查是否有函数调用
            if "function_call" in message:
                func_call = message["function_call"]
                result["tool_calls"].append({
                    "id": f"call_{func_call['name']}",
                    "type": "function",
                    "function": {
                        "name": func_call["name"],
                        "arguments": func_call.get("arguments", "{}")
                    }
                })
        
        return result
