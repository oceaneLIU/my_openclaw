"""
微信消息处理路由
处理微信服务器的回调请求
"""

import logging
from typing import Optional
from fastapi import APIRouter, Request, Query, Response
import redis.asyncio as redis

from app.config import settings
from app.wechat.crypto import WeChatCrypto, parse_xml_message, create_text_reply
from app.tasks.chat_task import process_user_message
from app.tasks.file_task import process_user_file

logger = logging.getLogger(__name__)

router = APIRouter()

# 微信加解密实例
crypto = WeChatCrypto()

# Redis 连接（用于消息去重）
redis_client: Optional[redis.Redis] = None


async def get_redis() -> redis.Redis:
    """获取 Redis 连接"""
    global redis_client
    if redis_client is None:
        redis_client = redis.Redis(
            host=settings.redis_host,
            port=settings.redis_port,
            password=settings.redis_password or None,
            db=settings.redis_db,
            decode_responses=True
        )
    return redis_client


async def is_duplicate_message(msg_id: str) -> bool:
    """
    检查消息是否重复（微信会重试发送消息）
    
    Args:
        msg_id: 消息ID
        
    Returns:
        是否为重复消息
    """
    try:
        r = await get_redis()
        key = f"wechat:msg:{msg_id}"
        
        # 使用 SETNX，如果 key 不存在则设置，返回 True
        # 如果 key 已存在，返回 False
        is_new = await r.setnx(key, "1")
        
        if is_new:
            # 设置过期时间（15秒，微信重试间隔约为 5 秒）
            await r.expire(key, 15)
            return False
        
        return True
        
    except Exception as e:
        logger.error(f"Redis error in is_duplicate_message: {e}")
        # Redis 出错时默认不是重复消息
        return False


@router.get("/callback")
async def verify_wechat(
    signature: str = Query(..., description="微信加密签名"),
    timestamp: str = Query(..., description="时间戳"),
    nonce: str = Query(..., description="随机数"),
    echostr: str = Query(..., description="随机字符串")
):
    """
    微信服务器验证接口
    用于首次配置时验证服务器地址
    """
    if crypto.verify_signature(signature, timestamp, nonce):
        logger.info("WeChat server verification successful")
        return Response(content=echostr, media_type="text/plain")
    else:
        logger.warning("WeChat server verification failed")
        return Response(content="Verification failed", status_code=403)


@router.post("/callback")
async def handle_wechat_message(
    request: Request,
    signature: str = Query(None, description="微信加密签名"),
    timestamp: str = Query(..., description="时间戳"),
    nonce: str = Query(..., description="随机数"),
    msg_signature: str = Query(None, description="消息签名（加密模式）"),
    encrypt_type: str = Query(None, description="加密类型")
):
    """
    处理微信消息回调
    支持明文模式和加密模式
    """
    body = await request.body()
    xml_content = body.decode("utf-8")
    
    logger.debug(f"Received WeChat message: {xml_content[:200]}...")
    
    # 如果是加密模式，先解密
    if encrypt_type == "aes" and msg_signature:
        # 从 XML 中提取 Encrypt 字段
        try:
            import xml.etree.ElementTree as ET
            root = ET.fromstring(xml_content)
            encrypted_msg = root.find("Encrypt").text
            
            xml_content = crypto.decrypt_message(
                encrypted_msg, msg_signature, timestamp, nonce
            )
            
            if xml_content is None:
                logger.error("Failed to decrypt message")
                return Response(content="success", media_type="text/plain")
                
        except Exception as e:
            logger.error(f"Error decrypting message: {e}")
            return Response(content="success", media_type="text/plain")
    
    # 解析消息
    try:
        msg = parse_xml_message(xml_content)
    except Exception as e:
        logger.error(f"Error parsing message: {e}")
        return Response(content="success", media_type="text/plain")
    
    logger.info(f"Parsed message: {msg}")
    
    # 获取消息基本信息
    msg_type = msg.get("MsgType", "")
    from_user = msg.get("FromUserName", "")  # 用户 OpenID
    to_user = msg.get("ToUserName", "")      # 公众号原始 ID
    msg_id = msg.get("MsgId", "")
    
    # 消息去重
    if msg_id and await is_duplicate_message(msg_id):
        logger.info(f"Duplicate message ignored: {msg_id}")
        return Response(content="success", media_type="text/plain")
    
    # 根据消息类型处理
    reply_content = ""
    
    if msg_type == "text":
        # 文本消息
        content = msg.get("Content", "")
        logger.info(f"User {from_user} sent text: {content}")
        
        # 异步处理消息
        process_user_message.delay(
            user_openid=from_user,
            content=content,
            msg_type="text",
            msg_id=msg_id
        )
        
        reply_content = "收到！正在处理中，请稍候... ⏳"
        
    elif msg_type == "image":
        # 图片消息
        media_id = msg.get("MediaId", "")
        pic_url = msg.get("PicUrl", "")
        logger.info(f"User {from_user} sent image: {media_id}")
        
        # 异步处理图片
        process_user_message.delay(
            user_openid=from_user,
            content=pic_url,
            msg_type="image",
            msg_id=msg_id,
            media_id=media_id
        )
        
        reply_content = "收到图片！正在分析中，请稍候... 🖼️"
        
    elif msg_type == "voice":
        # 语音消息
        media_id = msg.get("MediaId", "")
        recognition = msg.get("Recognition", "")  # 语音识别结果（需开通）
        logger.info(f"User {from_user} sent voice: {media_id}, recognition: {recognition}")
        
        if recognition:
            # 有语音识别结果，按文本处理
            process_user_message.delay(
                user_openid=from_user,
                content=recognition,
                msg_type="voice",
                msg_id=msg_id,
                media_id=media_id
            )
        
        reply_content = "收到语音！正在处理中，请稍候... 🎤"
        
    elif msg_type == "file":
        # 文件消息（仅服务号支持）
        media_id = msg.get("MediaId", "")
        title = msg.get("Title", "")
        description = msg.get("Description", "")
        file_key = msg.get("FileKey", "")
        
        logger.info(f"User {from_user} sent file: {title}")
        
        # 异步处理文件
        process_user_file.delay(
            user_openid=from_user,
            media_id=media_id,
            file_name=title,
            msg_id=msg_id
        )
        
        reply_content = f"收到文件：{title}\n正在处理中，请稍候... 📄"
        
    elif msg_type == "event":
        # 事件消息
        event = msg.get("Event", "")
        
        if event == "subscribe":
            # 关注事件
            logger.info(f"User {from_user} subscribed")
            
            # 春节版欢迎语
            reply_content = """🎊 欢迎关注「任务传输助手」！

🧧 **春节特别功能**
发送「帮我给XX写拜年短信」
我会根据你和对方的关系，生成专属祝福语！

例如：
• 帮我给张总写个拜年短信
• 给我妈写个新年祝福，温馨一点
• 帮我给客户王经理写个蛇年祝福

📄 还能帮你处理 PDF（拆分、合并）

💡 用得越多，我越懂你！
快来试试吧 👇"""
            
        elif event == "unsubscribe":
            # 取消关注事件
            logger.info(f"User {from_user} unsubscribed")
            # 不需要回复
            return Response(content="success", media_type="text/plain")
            
        else:
            logger.info(f"Received event: {event}")
            return Response(content="success", media_type="text/plain")
    
    else:
        # 其他消息类型
        logger.info(f"Unsupported message type: {msg_type}")
        reply_content = "暂不支持该类型的消息，请发送文字或文件~"
    
    # 构造回复
    if reply_content:
        reply_xml = create_text_reply(
            from_user=to_user,
            to_user=from_user,
            content=reply_content
        )
        
        # 如果是加密模式，加密回复
        if encrypt_type == "aes":
            reply_xml = crypto.encrypt_message(reply_xml, timestamp, nonce)
        
        return Response(content=reply_xml, media_type="application/xml")
    
    return Response(content="success", media_type="text/plain")
