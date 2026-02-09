"""
文案生成工具
支持生成各种类型的文案：祝福语、拜年短信、回复建议等
"""

import logging
from typing import List, Dict, Any, Optional
from dataclasses import dataclass
from enum import Enum

from app.llm.router import llm_router

logger = logging.getLogger(__name__)


class GreetingType(Enum):
    """祝福类型"""
    NEW_YEAR = "新年/春节"
    BIRTHDAY = "生日"
    WEDDING = "婚礼"
    PROMOTION = "升职"
    GENERAL = "通用祝福"


class ToneStyle(Enum):
    """语气风格"""
    FORMAL = "正式"
    CASUAL = "轻松"
    HUMOROUS = "幽默"
    WARM = "温馨"
    PROFESSIONAL = "专业"


@dataclass
class RecipientInfo:
    """接收者信息"""
    name: str = ""
    relationship: str = ""  # 领导/同事/朋友/家人/客户
    traits: List[str] = None  # 特点
    common_topics: List[str] = None  # 共同话题
    preferences: Dict[str, Any] = None  # 偏好


class TextGenerator:
    """文案生成器"""
    
    def __init__(self):
        self.llm = llm_router
    
    async def generate_greeting(
        self,
        user_request: str,
        greeting_type: GreetingType = None,
        recipient: RecipientInfo = None,
        tone: ToneStyle = None,
        num_versions: int = 3
    ) -> str:
        """
        生成祝福语
        
        Args:
            user_request: 用户的原始请求
            greeting_type: 祝福类型
            recipient: 接收者信息
            tone: 语气风格
            num_versions: 生成版本数
            
        Returns:
            生成的祝福语文本
        """
        # 判断是否是春节场景
        is_spring_festival = any(kw in user_request for kw in 
            ["拜年", "新年", "春节", "过年", "蛇年", "新春"])
        
        # 构建提示词
        prompt = f"用户请求：{user_request}\n\n"
        
        if recipient and recipient.name:
            prompt += f"接收者：{recipient.name}\n"
        if recipient and recipient.relationship:
            prompt += f"关系：{recipient.relationship}\n"
        if recipient and recipient.traits:
            prompt += f"对方特点：{', '.join(recipient.traits)}\n"
        if recipient and recipient.common_topics:
            prompt += f"共同话题：{', '.join(recipient.common_topics)}\n"
        
        if greeting_type:
            prompt += f"祝福类型：{greeting_type.value}\n"
        if tone:
            prompt += f"语气风格：{tone.value}\n"
        
        # 春节专用要求
        if is_spring_festival:
            prompt += f"""
请生成 {num_versions} 个蛇年春节祝福语版本。

【重要要求】
1. 2025年是蛇年，可以巧妙融入蛇的吉祥寓意
2. 根据对方身份调整风格：
   - 领导/长辈：尊敬但不谄媚
   - 同事/朋友：轻松亲切
   - 客户：专业有诚意
3. 避免烂大街的套话，要有新意
4. 长度适中（50-100字），适合微信发送
5. 如果用户提到对方特点，一定要融入！

请输出 {num_versions} 个版本，风格分别是：
1. 正式版（适合领导/客户）
2. 温馨版（适合家人/好友）
3. 创意版（有趣/新颖）

每个版本前标注【正式版】【温馨版】【创意版】。
"""
        else:
            prompt += f"""
请根据以上信息，生成 {num_versions} 个不同版本的祝福语。

要求：
1. 内容要真诚、个性化，避免过于套路
2. 如果知道对方特点，要结合这些特点
3. 长度适中，手机阅读友好
4. 不同版本风格要有区分

请直接输出祝福语，每个版本用空行分隔，版本前标注序号。
"""
        
        messages = [
            {
                "role": "system",
                "content": """你是一个专业的文案撰写专家，擅长根据不同场景和关系写出真诚、个性化的祝福语。
你的文案特点是：
- 避免千篇一律的套话（如"万事如意、心想事成"这种要少用）
- 善于捕捉细节，让对方感受到用心
- 语言自然流畅，像朋友说话一样
- 会根据对方身份调整措辞"""
            },
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.85)
            return self._format_greeting_response(response, is_spring_festival)
        except Exception as e:
            logger.error(f"Error generating greeting: {e}")
            return "抱歉，生成祝福语时出现错误，请稍后重试。"
    
    def _format_greeting_response(self, response: str, is_spring_festival: bool = False) -> str:
        """格式化祝福语响应"""
        if is_spring_festival:
            formatted = "🧧 **蛇年祝福语已生成**\n\n"
        else:
            formatted = "🎊 **为你生成了以下祝福语：**\n\n"
        
        formatted += response.strip()
        formatted += "\n\n─" * 1
        formatted += "\n\n💡 **使用提示：**"
        formatted += "\n• 直接复制喜欢的版本发送"
        formatted += "\n• 不满意？告诉我「换一批」或「更正式/更活泼一点」"
        formatted += "\n• 想针对特定人？说「这个人喜欢XX」我帮你定制"
        
        return formatted
    
    async def generate_new_year_greeting(
        self,
        recipient_name: str = None,
        relationship: str = None,
        chat_history: str = None,
        tone: str = "温馨"
    ) -> str:
        """
        生成春节拜年短信
        
        Args:
            recipient_name: 接收者姓名
            relationship: 关系（领导/同事/朋友/家人等）
            chat_history: 聊天记录（用于提取个性化信息）
            tone: 语气风格
            
        Returns:
            拜年短信
        """
        prompt = "请帮我写一条春节拜年短信。\n\n"
        
        if recipient_name:
            prompt += f"发给：{recipient_name}\n"
        if relationship:
            prompt += f"我们的关系：{relationship}\n"
        if chat_history:
            prompt += f"\n以下是我们之前的一些聊天记录，请从中提取有用的信息来写更个性化的祝福：\n{chat_history}\n"
        
        prompt += f"\n要求的语气风格：{tone}\n"
        prompt += """
请生成 3 个不同版本：
1. 比较正式的版本
2. 轻松友好的版本
3. 有创意/幽默的版本

每个版本单独一段，用序号标注。
"""
        
        messages = [
            {
                "role": "system",
                "content": "你是一个擅长写祝福语的文案专家。你写的拜年短信既有心意又不落俗套。"
            },
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.8)
            return self._format_greeting_response(response)
        except Exception as e:
            logger.error(f"Error generating new year greeting: {e}")
            return "抱歉，生成拜年短信时出现错误。"
    
    async def rewrite_text(
        self,
        original_text: str,
        instruction: str,
        preserve_meaning: bool = True
    ) -> str:
        """
        改写文本
        
        Args:
            original_text: 原始文本
            instruction: 改写指令（如"更正式"、"更简洁"、"更幽默"）
            preserve_meaning: 是否保持原意
            
        Returns:
            改写后的文本
        """
        prompt = f"""请改写以下文本：

原文：
{original_text}

改写要求：{instruction}
{"保持原意不变。" if preserve_meaning else "可以适当调整内容。"}

请直接输出改写后的文本。"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的文字编辑，擅长根据要求改写文本。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.7)
            return response.strip()
        except Exception as e:
            logger.error(f"Error rewriting text: {e}")
            return original_text
    
    async def generate_reply(
        self,
        context: str,
        intent: str,
        tone: str = "友好"
    ) -> str:
        """
        生成回复文本
        
        Args:
            context: 对话上下文
            intent: 用户想表达的意图
            tone: 语气
            
        Returns:
            回复文本
        """
        prompt = f"""根据以下对话上下文，帮我写一条回复。

对话上下文：
{context}

我想表达的意思：{intent}
语气要求：{tone}

请生成 3 个不同的回复版本，每个版本单独一行。"""
        
        messages = [
            {"role": "system", "content": "你是一个专业的沟通助手，擅长根据场景写出合适的回复。"},
            {"role": "user", "content": prompt}
        ]
        
        try:
            response = await self.llm.chat(messages, temperature=0.7)
            
            # 格式化输出
            formatted = "💬 为你生成了以下回复：\n\n"
            formatted += response.strip()
            formatted += "\n\n💡 选择一个合适的回复，或告诉我你想怎么修改~"
            
            return formatted
        except Exception as e:
            logger.error(f"Error generating reply: {e}")
            return "抱歉，生成回复时出现错误。"
