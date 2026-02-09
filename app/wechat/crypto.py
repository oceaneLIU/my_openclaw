"""
微信消息加解密模块
实现微信公众号消息的验签和加解密
"""

import base64
import hashlib
import time
import struct
import socket
from typing import Optional, Tuple
from Crypto.Cipher import AES
import xml.etree.ElementTree as ET

from app.config import settings


class WeChatCrypto:
    """微信消息加解密类"""
    
    def __init__(
        self,
        token: str = None,
        encoding_aes_key: str = None,
        app_id: str = None
    ):
        self.token = token or settings.wechat_token
        self.app_id = app_id or settings.wechat_app_id
        
        # 解码 AES Key
        encoding_aes_key = encoding_aes_key or settings.wechat_encoding_aes_key
        if encoding_aes_key:
            self.aes_key = base64.b64decode(encoding_aes_key + "=")
        else:
            self.aes_key = None
    
    def verify_signature(
        self,
        signature: str,
        timestamp: str,
        nonce: str
    ) -> bool:
        """
        验证微信服务器签名
        
        Args:
            signature: 微信加密签名
            timestamp: 时间戳
            nonce: 随机数
            
        Returns:
            验证是否通过
        """
        params = [self.token, timestamp, nonce]
        params.sort()
        
        hash_str = "".join(params)
        hash_obj = hashlib.sha1(hash_str.encode("utf-8"))
        calculated_signature = hash_obj.hexdigest()
        
        return calculated_signature == signature
    
    def decrypt_message(
        self,
        encrypted_msg: str,
        msg_signature: str,
        timestamp: str,
        nonce: str
    ) -> Optional[str]:
        """
        解密微信消息
        
        Args:
            encrypted_msg: 加密的消息体
            msg_signature: 消息签名
            timestamp: 时间戳
            nonce: 随机数
            
        Returns:
            解密后的 XML 消息内容，验证失败返回 None
        """
        # 验证消息签名
        params = [self.token, timestamp, nonce, encrypted_msg]
        params.sort()
        
        hash_str = "".join(params)
        hash_obj = hashlib.sha1(hash_str.encode("utf-8"))
        calculated_signature = hash_obj.hexdigest()
        
        if calculated_signature != msg_signature:
            return None
        
        # AES 解密
        try:
            cipher = AES.new(self.aes_key, AES.MODE_CBC, self.aes_key[:16])
            decrypted = cipher.decrypt(base64.b64decode(encrypted_msg))
            
            # 去除补位
            pad = decrypted[-1]
            content = decrypted[:-pad]
            
            # 解析内容
            xml_len = socket.ntohl(struct.unpack("I", content[16:20])[0])
            xml_content = content[20:20 + xml_len].decode("utf-8")
            from_app_id = content[20 + xml_len:].decode("utf-8")
            
            # 验证 AppID
            if from_app_id != self.app_id:
                return None
            
            return xml_content
            
        except Exception as e:
            print(f"Decrypt error: {e}")
            return None
    
    def encrypt_message(
        self,
        reply_msg: str,
        timestamp: str = None,
        nonce: str = None
    ) -> str:
        """
        加密回复消息
        
        Args:
            reply_msg: 要加密的回复消息 XML
            timestamp: 时间戳
            nonce: 随机数
            
        Returns:
            加密后的 XML 消息
        """
        import random
        import string
        
        timestamp = timestamp or str(int(time.time()))
        nonce = nonce or "".join(random.choices(string.ascii_letters + string.digits, k=10))
        
        # 生成随机字符串
        random_str = "".join(random.choices(string.ascii_letters + string.digits, k=16))
        
        # 拼接消息
        msg_bytes = reply_msg.encode("utf-8")
        msg_len = struct.pack("I", socket.htonl(len(msg_bytes)))
        content = random_str.encode("utf-8") + msg_len + msg_bytes + self.app_id.encode("utf-8")
        
        # PKCS7 补位
        block_size = 32
        pad_len = block_size - (len(content) % block_size)
        content += bytes([pad_len] * pad_len)
        
        # AES 加密
        cipher = AES.new(self.aes_key, AES.MODE_CBC, self.aes_key[:16])
        encrypted = base64.b64encode(cipher.encrypt(content)).decode("utf-8")
        
        # 生成签名
        params = [self.token, timestamp, nonce, encrypted]
        params.sort()
        signature = hashlib.sha1("".join(params).encode("utf-8")).hexdigest()
        
        # 构造返回 XML
        return f"""<xml>
<Encrypt><![CDATA[{encrypted}]]></Encrypt>
<MsgSignature><![CDATA[{signature}]]></MsgSignature>
<TimeStamp>{timestamp}</TimeStamp>
<Nonce><![CDATA[{nonce}]]></Nonce>
</xml>"""


def parse_xml_message(xml_content: str) -> dict:
    """
    解析 XML 消息为字典
    
    Args:
        xml_content: XML 格式的消息内容
        
    Returns:
        解析后的消息字典
    """
    root = ET.fromstring(xml_content)
    msg = {}
    
    for child in root:
        if child.text:
            msg[child.tag] = child.text
    
    return msg


def create_text_reply(from_user: str, to_user: str, content: str) -> str:
    """
    创建文本回复消息 XML
    
    Args:
        from_user: 发送方（公众号）
        to_user: 接收方（用户）
        content: 文本内容
        
    Returns:
        XML 格式的回复消息
    """
    timestamp = int(time.time())
    return f"""<xml>
<ToUserName><![CDATA[{to_user}]]></ToUserName>
<FromUserName><![CDATA[{from_user}]]></FromUserName>
<CreateTime>{timestamp}</CreateTime>
<MsgType><![CDATA[text]]></MsgType>
<Content><![CDATA[{content}]]></Content>
</xml>"""
