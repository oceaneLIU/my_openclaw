"""
微信 API 封装
用于调用微信公众号接口
"""

import time
import json
import logging
from typing import Optional, Dict, Any
import httpx

from app.config import settings

logger = logging.getLogger(__name__)


class WeChatAPI:
    """微信公众号 API 封装"""
    
    BASE_URL = "https://api.weixin.qq.com/cgi-bin"
    
    def __init__(self):
        self.app_id = settings.wechat_app_id
        self.app_secret = settings.wechat_app_secret
        self._access_token: Optional[str] = None
        self._token_expires_at: int = 0
    
    async def get_access_token(self) -> str:
        """
        获取 access_token，带缓存
        
        Returns:
            access_token
        """
        # 检查缓存
        if self._access_token and time.time() < self._token_expires_at - 60:
            return self._access_token
        
        # 重新获取
        url = f"{self.BASE_URL}/token"
        params = {
            "grant_type": "client_credential",
            "appid": self.app_id,
            "secret": self.app_secret
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params)
            data = response.json()
        
        if "access_token" in data:
            self._access_token = data["access_token"]
            self._token_expires_at = int(time.time()) + data.get("expires_in", 7200)
            return self._access_token
        else:
            logger.error(f"Failed to get access_token: {data}")
            raise Exception(f"获取 access_token 失败: {data.get('errmsg', 'unknown error')}")
    
    async def send_customer_message(
        self,
        to_user: str,
        msg_type: str,
        content: Dict[str, Any]
    ) -> bool:
        """
        发送客服消息
        
        Args:
            to_user: 接收者 OpenID
            msg_type: 消息类型 (text/image/voice/video/music/news/file 等)
            content: 消息内容
            
        Returns:
            是否发送成功
        """
        token = await self.get_access_token()
        url = f"{self.BASE_URL}/message/custom/send?access_token={token}"
        
        payload = {
            "touser": to_user,
            "msgtype": msg_type,
            msg_type: content
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload)
            data = response.json()
        
        if data.get("errcode", 0) == 0:
            return True
        else:
            logger.error(f"Failed to send customer message: {data}")
            return False
    
    async def send_text_message(self, to_user: str, content: str) -> bool:
        """
        发送文本客服消息
        
        Args:
            to_user: 接收者 OpenID
            content: 文本内容
            
        Returns:
            是否发送成功
        """
        return await self.send_customer_message(
            to_user=to_user,
            msg_type="text",
            content={"content": content}
        )
    
    async def download_media(self, media_id: str) -> Optional[bytes]:
        """
        下载临时素材（如用户发送的图片、语音、视频、文件等）
        
        Args:
            media_id: 媒体文件 ID
            
        Returns:
            文件二进制内容，失败返回 None
        """
        token = await self.get_access_token()
        url = f"{self.BASE_URL}/media/get"
        params = {
            "access_token": token,
            "media_id": media_id
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, params=params, follow_redirects=True)
            
            # 检查是否为错误响应
            content_type = response.headers.get("content-type", "")
            if "application/json" in content_type or "text/plain" in content_type:
                try:
                    data = response.json()
                    logger.error(f"Failed to download media: {data}")
                    return None
                except:
                    pass
            
            return response.content
    
    async def upload_media(
        self,
        media_type: str,
        file_data: bytes,
        filename: str
    ) -> Optional[str]:
        """
        上传临时素材
        
        Args:
            media_type: 媒体文件类型 (image/voice/video/thumb/file)
            file_data: 文件二进制数据
            filename: 文件名
            
        Returns:
            media_id，失败返回 None
        """
        token = await self.get_access_token()
        url = f"{self.BASE_URL}/media/upload"
        params = {
            "access_token": token,
            "type": media_type
        }
        
        files = {
            "media": (filename, file_data)
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.post(url, params=params, files=files)
            data = response.json()
        
        if "media_id" in data:
            return data["media_id"]
        else:
            logger.error(f"Failed to upload media: {data}")
            return None
    
    async def send_file_message(self, to_user: str, media_id: str) -> bool:
        """
        发送文件客服消息（仅服务号支持）
        
        Args:
            to_user: 接收者 OpenID
            media_id: 文件的 media_id
            
        Returns:
            是否发送成功
        """
        return await self.send_customer_message(
            to_user=to_user,
            msg_type="file",
            content={"media_id": media_id}
        )
    
    async def send_image_message(self, to_user: str, media_id: str) -> bool:
        """
        发送图片客服消息
        
        Args:
            to_user: 接收者 OpenID
            media_id: 图片的 media_id
            
        Returns:
            是否发送成功
        """
        return await self.send_customer_message(
            to_user=to_user,
            msg_type="image",
            content={"media_id": media_id}
        )


# 全局实例
wechat_api = WeChatAPI()
