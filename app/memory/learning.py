"""
交互学习模块
从用户的每次交互中自动学习和提取信息
"""

import re
import json
import logging
from typing import Optional, List, Dict, Any, Tuple
from dataclasses import dataclass

from app.llm.router import llm_router
from app.memory.user_memory import UserMemory, UserPreferences, ConversationSummary, memory_manager
from app.memory.contact_graph import Contact, ContactGraph, contact_manager

logger = logging.getLogger(__name__)


@dataclass
class LearningResult:
    """学习结果"""
    extracted_contacts: List[Contact]
    preference_updates: Dict[str, str]
    conversation_summary: Optional[ConversationSummary]
    should_ask_confirmation: bool = False
    confirmation_message: Optional[str] = None


class InteractionLearner:
    """交互学习器"""
    
    def __init__(self):
        self.llm = llm_router
    
    async def learn_from_interaction(
        self,
        user_id: str,
        user_message: str,
        ai_response: str,
        task_type: str = "chat"
    ) -> LearningResult:
        """
        从一次交互中学习
        
        Args:
            user_id: 用户ID
            user_message: 用户消息
            ai_response: AI回复
            task_type: 任务类型
            
        Returns:
            学习结果
        """
        result = LearningResult(
            extracted_contacts=[],
            preference_updates={},
            conversation_summary=None
        )
        
        # 1. 提取联系人信息
        contacts = await self._extract_contacts(user_message)
        result.extracted_contacts = contacts
        
        # 2. 分析用户偏好
        preferences = await self._analyze_preferences(user_message, ai_response)
        result.preference_updates = preferences
        
        # 3. 生成对话摘要（如果对话足够有意义）
        if len(user_message) > 20:
            summary = await self._generate_summary(user_message, ai_response, task_type)
            result.conversation_summary = summary
        
        # 4. 更新用户记忆
        await self._update_memory(user_id, result, task_type)
        
        # 5. 判断是否需要确认
        if contacts:
            result.should_ask_confirmation = True
            names = [c.name for c in contacts]
            result.confirmation_message = f"我注意到你提到了：{', '.join(names)}。要我记住 ta 们吗？"
        
        return result
    
    async def _extract_contacts(self, text: str) -> List[Contact]:
        """
        从文本中提取联系人信息
        """
        # 先用规则快速检测是否可能有联系人
        # 常见的称呼模式
        patterns = [
            r'给(.{1,4})(总|经理|领导|老师|同学|姐|哥|叔|阿姨)',
            r'我(老婆|老公|爸|妈|儿子|女儿|朋友|同事|领导|老板)',
            r'(.{1,4})的(生日|婚礼|升职)',
            r'(张|李|王|刘|陈|杨|黄|赵|周|吴|徐|孙|马|朱|胡|郭|何|高|林).{0,2}(总|经理|哥|姐|叔|老师)',
        ]
        
        has_potential_contact = any(re.search(p, text) for p in patterns)
        
        if not has_potential_contact:
            return []
        
        # 用 LLM 提取详细信息
        prompt = f"""从以下文本中提取提到的人物信息。

文本：{text}

如果提到了具体的人，请返回 JSON 格式：
{{
    "contacts": [
        {{
            "name": "人物称呼",
            "relationship": "与用户的关系（如：领导/同事/朋友/家人/客户等）",
            "traits": ["特点1", "特点2"],
            "interests": ["兴趣1"],
            "notes": ["其他信息"]
        }}
    ]
}}

如果没有提到具体的人，返回：{{"contacts": []}}

只返回 JSON，不要其他内容。"""
        
        try:
            messages = [
                {"role": "system", "content": "你是一个信息提取专家，擅长从文本中提取人物信息。"},
                {"role": "user", "content": prompt}
            ]
            
            response = await self.llm.chat(messages, temperature=0.1)
            
            # 解析 JSON
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                data = json.loads(json_match.group())
                contacts = []
                
                for c_data in data.get("contacts", []):
                    contact = Contact(
                        name=c_data.get("name", ""),
                        relationship=c_data.get("relationship", "未知"),
                        traits=c_data.get("traits", []),
                        interests=c_data.get("interests", []),
                        notes=c_data.get("notes", [])
                    )
                    if contact.name:
                        contacts.append(contact)
                
                return contacts
                
        except Exception as e:
            logger.error(f"Error extracting contacts: {e}")
        
        return []
    
    async def _analyze_preferences(
        self,
        user_message: str,
        ai_response: str
    ) -> Dict[str, str]:
        """
        分析用户偏好
        """
        preferences = {}
        
        # 简单的规则分析
        
        # 1. 分析 emoji 使用
        emoji_pattern = re.compile(
            "["
            "\U0001F600-\U0001F64F"
            "\U0001F300-\U0001F5FF"
            "\U0001F680-\U0001F6FF"
            "\U0001F1E0-\U0001F1FF"
            "]+", 
            flags=re.UNICODE
        )
        if emoji_pattern.search(user_message):
            preferences["emoji_usage"] = "常用"
        
        # 2. 分析语言风格
        formal_keywords = ["请", "您", "麻烦", "感谢", "敬请"]
        casual_keywords = ["哈哈", "嘿", "咋", "啥", "整", "搞"]
        
        formal_count = sum(1 for kw in formal_keywords if kw in user_message)
        casual_count = sum(1 for kw in casual_keywords if kw in user_message)
        
        if formal_count > casual_count and formal_count >= 2:
            preferences["formality"] = "正式"
        elif casual_count > formal_count and casual_count >= 2:
            preferences["formality"] = "随意"
        
        # 3. 分析用户反馈
        if any(kw in user_message for kw in ["太长了", "简洁点", "短一点"]):
            preferences["response_length"] = "简洁"
        elif any(kw in user_message for kw in ["详细", "具体", "展开"]):
            preferences["response_length"] = "详细"
        
        return preferences
    
    async def _generate_summary(
        self,
        user_message: str,
        ai_response: str,
        task_type: str
    ) -> Optional[ConversationSummary]:
        """
        生成对话摘要
        """
        try:
            prompt = f"""为以下对话生成简短摘要。

用户：{user_message[:500]}
AI：{ai_response[:500]}

返回 JSON 格式：
{{
    "topic": "对话主题（5字以内）",
    "key_points": ["要点1", "要点2"],
    "mentioned_names": ["提到的人名"]
}}

只返回 JSON。"""
            
            messages = [
                {"role": "system", "content": "你是一个摘要专家。"},
                {"role": "user", "content": prompt}
            ]
            
            response = await self.llm.chat(messages, temperature=0.1)
            
            json_match = re.search(r'\{[\s\S]*\}', response)
            if json_match:
                data = json.loads(json_match.group())
                
                from datetime import datetime
                return ConversationSummary(
                    date=datetime.now().strftime("%Y-%m-%d"),
                    topic=data.get("topic", task_type),
                    key_points=data.get("key_points", []),
                    mentioned_contacts=data.get("mentioned_names", [])
                )
                
        except Exception as e:
            logger.error(f"Error generating summary: {e}")
        
        return None
    
    async def _update_memory(
        self,
        user_id: str,
        result: LearningResult,
        task_type: str
    ):
        """
        更新用户记忆
        """
        # 更新用户画像
        memory = await memory_manager.get_memory(user_id)
        
        # 更新偏好
        for key, value in result.preference_updates.items():
            memory.preferences.update(key, value)
        
        # 更新任务统计
        memory.increment_task_stat(task_type)
        
        # 添加对话摘要
        if result.conversation_summary:
            memory.add_conversation_summary(result.conversation_summary)
        
        # 增加交互计数
        memory.interaction_count += 1
        
        await memory_manager.save_memory(memory)
        
        # 更新联系人图谱
        if result.extracted_contacts:
            graph = await contact_manager.get_graph(user_id)
            for contact in result.extracted_contacts:
                graph.add_or_update_contact(contact)
            await contact_manager.save_graph(graph)
    
    async def process_user_confirmation(
        self,
        user_id: str,
        confirmed: bool,
        contacts: List[Contact]
    ):
        """
        处理用户确认
        
        Args:
            user_id: 用户ID
            confirmed: 用户是否确认
            contacts: 待确认的联系人
        """
        if confirmed and contacts:
            graph = await contact_manager.get_graph(user_id)
            for contact in contacts:
                graph.add_or_update_contact(contact)
            await contact_manager.save_graph(graph)
            logger.info(f"User {user_id} confirmed {len(contacts)} contacts")


class ContextBuilder:
    """上下文构建器"""
    
    @staticmethod
    async def build_personalized_context(
        user_id: str,
        current_message: str = None
    ) -> str:
        """
        构建个性化上下文
        
        Args:
            user_id: 用户ID
            current_message: 当前消息（用于查找相关联系人）
            
        Returns:
            个性化的上下文字符串，用于添加到 system prompt
        """
        parts = []
        
        # 1. 获取用户画像上下文
        memory = await memory_manager.get_memory(user_id)
        user_context = memory.generate_context_prompt()
        if user_context:
            parts.append(user_context)
        
        # 2. 获取联系人上下文
        graph = await contact_manager.get_graph(user_id)
        
        # 如果当前消息中提到了某些人
        mentioned_names = []
        if current_message:
            for name in graph.contacts.keys():
                if name in current_message:
                    mentioned_names.append(name)
        
        contact_context = graph.generate_context(mentioned_names)
        if contact_context:
            parts.append(contact_context)
        
        if not parts:
            return ""
        
        return "\n\n".join(parts)


# 全局实例
interaction_learner = InteractionLearner()
context_builder = ContextBuilder()
