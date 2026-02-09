"""
聊天消息处理任务
集成用户记忆模块，实现个性化对话
"""

import logging
import asyncio
from typing import Optional
from celery import shared_task

from app.tasks.celery_app import celery_app
from app.wechat.api import wechat_api
from app.llm.router import llm_router
from app.tools.chat_analyzer import ChatAnalyzer
from app.tools.text_generator import TextGenerator
from app.memory.learning import interaction_learner, context_builder
from app.memory.user_memory import memory_manager
from app.memory.contact_graph import contact_manager

logger = logging.getLogger(__name__)


def run_async(coro):
    """在同步上下文中运行异步函数"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(bind=True, max_retries=3, default_retry_delay=10)
def process_user_message(
    self,
    user_openid: str,
    content: str,
    msg_type: str = "text",
    msg_id: str = None,
    media_id: str = None
):
    """
    处理用户消息
    
    Args:
        user_openid: 用户 OpenID
        content: 消息内容（文本内容或图片URL）
        msg_type: 消息类型
        msg_id: 消息ID
        media_id: 媒体文件ID（如果是图片/语音）
    """
    logger.info(f"Processing message from {user_openid}: {content[:50]}...")
    
    try:
        # 根据消息类型处理
        if msg_type == "text":
            result = run_async(_process_text_message(user_openid, content))
        elif msg_type == "image":
            result = run_async(_process_image_message(user_openid, content, media_id))
        elif msg_type == "voice":
            result = run_async(_process_text_message(user_openid, content))
        else:
            result = "暂不支持该类型的消息处理"
        
        # 发送结果给用户
        run_async(wechat_api.send_text_message(user_openid, result))
        
        logger.info(f"Message processed successfully for {user_openid}")
        
    except Exception as e:
        logger.error(f"Error processing message: {e}", exc_info=True)
        
        # 发送错误提示
        error_msg = "抱歉，处理消息时出现错误，请稍后重试 😢"
        run_async(wechat_api.send_text_message(user_openid, error_msg))
        
        # 重试
        raise self.retry(exc=e)


async def _process_text_message(user_openid: str, content: str) -> str:
    """
    处理文本消息
    
    根据用户意图分发到不同的处理逻辑
    集成个性化记忆，让 AI 越用越懂用户
    """
    content_lower = content.lower().strip()
    
    # 特殊命令处理
    # 帮助命令
    if content_lower in ["帮助", "help", "?", "？"]:
        return get_help_message()
    
    # 查看/管理记忆
    if content_lower in ["我的记忆", "你记得什么", "查看记忆"]:
        return await _show_user_memory(user_openid)
    
    if content_lower in ["清除记忆", "忘掉我", "删除记忆"]:
        return await _clear_user_memory(user_openid)
    
    # 获取个性化上下文
    personalized_context = await context_builder.build_personalized_context(
        user_id=user_openid,
        current_message=content
    )
    
    # 构建系统提示词
    base_system_prompt = """你是「任务传输助手」，一个友好的 AI 助手。你可以帮助用户：
1. 生成个性化的祝福语、拜年短信
2. 处理 PDF 文件（拆分、合并等）
3. 分析聊天记录并生成回复建议
4. 回答各种问题

请用简洁友好的方式回复用户。如果用户的需求不明确，可以询问更多细节。
注意根据用户的偏好调整你的回复风格。"""
    
    # 如果有个性化上下文，添加到系统提示词
    if personalized_context:
        system_prompt = f"{base_system_prompt}\n\n{personalized_context}"
    else:
        system_prompt = base_system_prompt
    
    # 判断任务类型
    task_type = "chat"
    
    # 拜年/祝福场景 - 使用专门的生成器
    if any(kw in content for kw in ["拜年", "祝福", "新年", "春节", "生日快乐"]):
        task_type = "greeting"
        generator = TextGenerator()
        response = await generator.generate_greeting(content)
    else:
        # 默认：智能对话
        messages = [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": content}
        ]
        response = await llm_router.chat(messages)
    
    # 后台学习（不阻塞主流程）
    asyncio.create_task(_learn_from_interaction(user_openid, content, response, task_type))
    
    return response


async def _learn_from_interaction(
    user_openid: str,
    user_message: str,
    ai_response: str,
    task_type: str
):
    """
    后台学习任务
    从交互中学习用户偏好和联系人信息
    """
    try:
        result = await interaction_learner.learn_from_interaction(
            user_id=user_openid,
            user_message=user_message,
            ai_response=ai_response,
            task_type=task_type
        )
        
        # 如果提取到了新联系人，可以选择通知用户
        if result.extracted_contacts:
            names = [c.name for c in result.extracted_contacts]
            logger.info(f"Learned new contacts for {user_openid}: {names}")
        
        if result.preference_updates:
            logger.info(f"Updated preferences for {user_openid}: {result.preference_updates}")
            
    except Exception as e:
        logger.error(f"Error in background learning: {e}")


async def _show_user_memory(user_openid: str) -> str:
    """显示用户的记忆信息"""
    memory = await memory_manager.get_memory(user_openid)
    graph = await contact_manager.get_graph(user_openid)
    
    parts = ["📋 **我对你的了解**\n"]
    
    # 基本偏好
    pref = memory.preferences
    parts.append("**表达偏好：**")
    parts.append(f"  - 风格：{pref.writing_style}")
    parts.append(f"  - 正式程度：{pref.formality}")
    parts.append(f"  - Emoji：{pref.emoji_usage}")
    
    # 任务统计
    if memory.task_stats:
        parts.append("\n**常用功能：**")
        for task, count in memory.get_most_used_tasks(5):
            parts.append(f"  - {task}: {count} 次")
    
    # 联系人
    if graph.contacts:
        parts.append(f"\n**记住的人（{len(graph.contacts)} 人）：**")
        for contact in graph.get_frequently_mentioned(5):
            parts.append(f"  - {contact.name}（{contact.relationship}）")
    
    # 交互统计
    parts.append(f"\n**交互次数：** {memory.interaction_count}")
    
    parts.append("\n---")
    parts.append("💡 发送「清除记忆」可以删除所有记忆")
    
    return "\n".join(parts)


async def _clear_user_memory(user_openid: str) -> str:
    """清除用户记忆"""
    await memory_manager.delete_memory(user_openid)
    await contact_manager.delete_graph(user_openid)
    
    return """✅ 已清除所有记忆！

我现在不记得关于你的任何信息了。
我们可以重新开始~ 😊"""


async def _process_image_message(
    user_openid: str,
    pic_url: str,
    media_id: str
) -> str:
    """
    处理图片消息
    
    主要用于聊天记录截图分析
    """
    # 下载图片
    image_data = await wechat_api.download_media(media_id)
    
    if not image_data:
        return "图片下载失败，请重新发送 😢"
    
    # 分析聊天截图
    analyzer = ChatAnalyzer()
    
    # 这里需要 OCR 识别图片中的文字
    # 可以接入腾讯云/阿里云 OCR，或使用本地 OCR
    
    # 目前返回提示
    return """收到图片！📸

如果这是聊天记录截图，请告诉我你想要：
1. 分析对方的性格特点
2. 生成回复建议
3. 生成个性化祝福语

请直接输入对应的数字或描述你的需求~"""


def get_help_message() -> str:
    """获取帮助信息"""
    return """📋 **任务传输助手使用指南**

🎊 **祝福语生成**
发送：「帮我给张总写一条拜年短信」
我会根据你的要求生成个性化祝福语

📄 **PDF 处理**
直接发送 PDF 文件，然后告诉我你想要：
- 「拆成3份」- 平均拆分
- 「合并」- 合并多个 PDF

💬 **聊天分析**
发送聊天记录截图，我可以帮你：
- 分析对方性格
- 生成回复建议
- 写个性化祝福

🧠 **我会记住你**
用得越多，我越懂你：
- 自动记住你提到的人
- 学习你的表达偏好
- 发送「我的记忆」查看我记住了什么
- 发送「清除记忆」删除所有记忆

❓ **其他问题**
直接发消息问我任何问题~

---
有问题随时找我！😊"""
