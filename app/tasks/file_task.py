"""
文件处理任务
"""

import os
import uuid
import logging
import asyncio
from typing import Optional
from celery import shared_task

from app.tasks.celery_app import celery_app
from app.wechat.api import wechat_api
from app.tools.pdf_splitter import PDFProcessor
from app.config import settings

logger = logging.getLogger(__name__)

# 临时文件目录
TEMP_DIR = "/app/temp_files"


def run_async(coro):
    """在同步上下文中运行异步函数"""
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


def ensure_temp_dir():
    """确保临时目录存在"""
    os.makedirs(TEMP_DIR, exist_ok=True)


@celery_app.task(bind=True, max_retries=3, default_retry_delay=30)
def process_user_file(
    self,
    user_openid: str,
    media_id: str,
    file_name: str,
    msg_id: str = None
):
    """
    处理用户上传的文件
    
    Args:
        user_openid: 用户 OpenID
        media_id: 文件的 media_id
        file_name: 原始文件名
        msg_id: 消息ID
    """
    logger.info(f"Processing file from {user_openid}: {file_name}")
    
    try:
        ensure_temp_dir()
        
        # 下载文件
        file_data = run_async(wechat_api.download_media(media_id))
        
        if not file_data:
            run_async(wechat_api.send_text_message(
                user_openid,
                "文件下载失败，请重新发送 😢"
            ))
            return
        
        # 保存到临时文件
        file_ext = os.path.splitext(file_name)[1].lower()
        temp_file_id = str(uuid.uuid4())
        temp_path = os.path.join(TEMP_DIR, f"{temp_file_id}{file_ext}")
        
        with open(temp_path, "wb") as f:
            f.write(file_data)
        
        logger.info(f"File saved to {temp_path}")
        
        # 根据文件类型处理
        if file_ext == ".pdf":
            result = run_async(_process_pdf_file(user_openid, temp_path, file_name))
        else:
            result = f"暂不支持 {file_ext} 格式的文件处理，目前支持：PDF"
        
        # 发送处理结果
        run_async(wechat_api.send_text_message(user_openid, result))
        
        logger.info(f"File processed successfully for {user_openid}")
        
    except Exception as e:
        logger.error(f"Error processing file: {e}", exc_info=True)
        
        error_msg = "处理文件时出现错误，请稍后重试 😢"
        run_async(wechat_api.send_text_message(user_openid, error_msg))
        
        raise self.retry(exc=e)
    
    finally:
        # 清理临时文件
        try:
            if 'temp_path' in locals() and os.path.exists(temp_path):
                os.remove(temp_path)
        except Exception as e:
            logger.warning(f"Failed to cleanup temp file: {e}")


async def _process_pdf_file(
    user_openid: str,
    file_path: str,
    file_name: str
) -> str:
    """
    处理 PDF 文件
    
    用户上传 PDF 后，等待用户指定操作
    """
    processor = PDFProcessor()
    
    try:
        # 获取 PDF 信息
        info = processor.get_pdf_info(file_path)
        
        # 保存文件状态（实际项目中应存入数据库/Redis）
        # 这里简化处理，直接提示用户操作
        
        return f"""收到 PDF 文件：{file_name} 📄

📊 文件信息：
- 页数：{info['pages']} 页
- 大小：{info['size_kb']:.1f} KB

请告诉我你想要的操作：
1️⃣ 发送「拆成N份」- 将 PDF 平均拆分成 N 份
2️⃣ 发送「提取第X-Y页」- 提取指定页面
3️⃣ 发送「压缩」- 压缩 PDF 大小

例如：「拆成3份」或「提取第1-5页」"""
        
    except Exception as e:
        logger.error(f"Error getting PDF info: {e}")
        return f"无法读取 PDF 文件，请确认文件格式正确 😢"


@celery_app.task(bind=True, max_retries=2)
def split_pdf_task(
    self,
    user_openid: str,
    file_path: str,
    num_parts: int
):
    """
    PDF 拆分任务
    
    Args:
        user_openid: 用户 OpenID
        file_path: PDF 文件路径
        num_parts: 拆分份数
    """
    logger.info(f"Splitting PDF into {num_parts} parts for {user_openid}")
    
    try:
        processor = PDFProcessor()
        output_paths = processor.split_evenly(file_path, num_parts)
        
        # 上传拆分后的文件
        results = []
        for i, path in enumerate(output_paths):
            with open(path, "rb") as f:
                file_data = f.read()
            
            # 上传到微信
            media_id = run_async(wechat_api.upload_media(
                "file",
                file_data,
                f"part_{i+1}.pdf"
            ))
            
            if media_id:
                # 发送文件给用户
                run_async(wechat_api.send_file_message(user_openid, media_id))
                results.append(f"第 {i+1} 部分")
            
            # 清理临时文件
            os.remove(path)
        
        # 发送完成消息
        if results:
            msg = f"✅ PDF 已成功拆分成 {len(results)} 份！\n\n" + "\n".join(results)
        else:
            msg = "拆分完成，但文件上传失败，请重试 😢"
        
        run_async(wechat_api.send_text_message(user_openid, msg))
        
    except Exception as e:
        logger.error(f"Error splitting PDF: {e}", exc_info=True)
        run_async(wechat_api.send_text_message(
            user_openid,
            "PDF 拆分失败，请稍后重试 😢"
        ))
        raise self.retry(exc=e)


@celery_app.task
def cleanup_expired_files():
    """
    清理过期的临时文件
    定时任务，每天执行
    """
    import time
    
    logger.info("Starting cleanup of expired files")
    
    if not os.path.exists(TEMP_DIR):
        return
    
    now = time.time()
    max_age = 24 * 3600  # 24 小时
    
    cleaned = 0
    for filename in os.listdir(TEMP_DIR):
        filepath = os.path.join(TEMP_DIR, filename)
        
        try:
            if os.path.isfile(filepath):
                file_age = now - os.path.getmtime(filepath)
                if file_age > max_age:
                    os.remove(filepath)
                    cleaned += 1
        except Exception as e:
            logger.warning(f"Failed to cleanup file {filepath}: {e}")
    
    logger.info(f"Cleaned up {cleaned} expired files")
