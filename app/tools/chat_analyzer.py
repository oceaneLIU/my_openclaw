"""
聊天记录分析工具
支持分析聊天记录、提取特征、生成个性化回复
"""

import logging
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass

from app.llm.router import llm_router

logger = logging.getLogger(__name__)


@dataclass
class ChatMessage:
    """聊天消息"""
    sender: str
    content: str
    timestamp: Optional[str] = None


@dataclass
class ChatAnalysisResult:
    """聊天分析结果"""
    relationship: str           # 关系类型：同事/朋友/家人/领导等
    sender_traits: List[str]    # 对方特征
    common_topics: List[str]    # 共同话题
    tone: str                   # 对话语气
    suggestions: List[str]      # 建议


class ChatAnalyzer:
    """聊天记录分析器"""
    
    def __init__(self):
        self.llm = llm_router
    
    def parse_chat_text(self, text: str) -> List[ChatMessage]:
        """
        解析聊天记录文本
        
        支持常见的聊天记录格式：
        - "张三: 你好"
        - "[2024-01-01 10:00] 张三: 你好"
        
        Args:
            text: 聊天记录文本
            
        Returns:
            消息列表
        """
        messages = []
        
        # 常见格式匹配
        patterns = [
            # [时间] 发送者: 内容
            r'\[([^\]]+)\]\s*([^:：]+)[：:]\s*(.+)',
            # 发送者: 内容
            r'^([^:：\n]{1,20})[：:]\s*(.+)',
        ]
        
        lines = text.strip().split('\n')
        
        for line in lines:
            line = line.strip()
            if not line:
                continue
            
            matched = False
            for pattern in patterns:
                match = re.match(pattern, line)
                if match:
                    groups = match.groups()
                    if len(groups) == 3:
                        # 有时间戳
                        messages.append(ChatMessage(
                            sender=groups[1].strip(),
                            content=groups[2].strip(),
                            timestamp=groups[0].strip()
                        ))
                    else:
                        # 无时间戳
                        messages.append(ChatMessage(
                            sender=groups[0].strip(),
                            content=groups[1].strip()
                        ))
                    matched = True
                    break
            
            if not matched and messages:
                # 可能是上一条消息的续行
                messages[-1].content += "\n" + line
        
        return messages
    
    async def analyze_chat(
        self,
        chat_text: str,
        user_name: str = "我"
    ) -> ChatAnalysisResult:
        """
        分析聊天记录
        
        Args:
            chat_text: 聊天记录文本
            user_name: 用户在聊天中的名称
            
        Returns:
            分析结果
        """
        prompt = f"""请分析以下聊天记录，提取关键信息：

聊天记录：
{chat_text}

请分析并返回以下信息（用 JSON 格式）：
1. relationship: 对方与"{user_name}"的关系（如：同事、朋友、家人、领导、客户等）
2. sender_traits: 对方的性格特点列表（如：["热情", "幽默", "专业"]）
3. common_topics: 聊天中的共同话题列表
4. tone: 整体对话语气（如：正式、轻松、亲切等）
5. suggestions: 与对方沟通的建议列表

只返回 JSON，不要其他内容。"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的沟通分析专家，擅长分析聊天记录并提取关键信息。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.3)
            
            # 解析 JSON
            import json
            
            # 尝试提取 JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                data = json.loads(json_match.group())
                
                return ChatAnalysisResult(
                    relationship=data.get("relationship", "未知"),
                    sender_traits=data.get("sender_traits", []),
                    common_topics=data.get("common_topics", []),
                    tone=data.get("tone", "中性"),
                    suggestions=data.get("suggestions", [])
                )
        except Exception as e:
            logger.error(f"Error analyzing chat: {e}")
        
        # 返回默认结果
        return ChatAnalysisResult(
            relationship="未知",
            sender_traits=[],
            common_topics=[],
            tone="中性",
            suggestions=["建议保持友好的沟通态度"]
        )
    
    async def generate_reply_suggestions(
        self,
        chat_text: str,
        context: str = None,
        num_suggestions: int = 3
    ) -> List[str]:
        """
        根据聊天记录生成回复建议
        
        Args:
            chat_text: 聊天记录文本
            context: 额外的上下文（如用户想要表达的意思）
            num_suggestions: 生成建议数量
            
        Returns:
            回复建议列表
        """
        prompt = f"""根据以下聊天记录，生成 {num_suggestions} 条回复建议。

聊天记录：
{chat_text}
"""
        
        if context:
            prompt += f"\n用户想要表达的意思：{context}\n"
        
        prompt += f"""
请生成 {num_suggestions} 条不同风格的回复建议：
1. 正式/专业风格
2. 轻松/友好风格
3. 简洁/直接风格

每条建议单独一行，以数字编号开头。"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的沟通助手，擅长根据场景生成合适的回复。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.7)
            
            # 解析回复
            suggestions = []
            for line in response.split('\n'):
                line = line.strip()
                if line and re.match(r'^[1-9][\.\)、]', line):
                    # 去掉编号
                    content = re.sub(r'^[1-9][\.\)、]\s*', '', line)
                    suggestions.append(content)
            
            return suggestions[:num_suggestions]
            
        except Exception as e:
            logger.error(f"Error generating suggestions: {e}")
            return ["抱歉，生成回复建议时出现错误"]
    
    async def extract_key_info(self, chat_text: str) -> Dict[str, Any]:
        """
        从聊天记录中提取关键信息
        
        Args:
            chat_text: 聊天记录文本
            
        Returns:
            提取的关键信息
        """
        prompt = f"""从以下聊天记录中提取关键信息：

{chat_text}

请提取并返回 JSON 格式：
- names: 出现的人名列表
- dates: 提到的日期/时间
- locations: 提到的地点
- events: 提到的事件
- numbers: 提到的重要数字（如金额、数量等）
- action_items: 需要跟进的事项

只返回 JSON。"""
        
        messages = [
            {"role": "system", "content": "你是一个信息提取专家。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.1)
            
            import json
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                return json.loads(json_match.group())
                
        except Exception as e:
            logger.error(f"Error extracting info: {e}")
        
        return {}
