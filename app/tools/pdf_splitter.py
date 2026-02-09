"""
PDF 处理工具
支持 PDF 拆分、合并、提取页面等操作
"""

import os
import math
import logging
from typing import List, Dict, Any, Optional, Tuple
from PyPDF2 import PdfReader, PdfWriter

logger = logging.getLogger(__name__)


class PDFProcessor:
    """PDF 处理器"""
    
    def __init__(self, temp_dir: str = "/app/temp_files"):
        """
        初始化 PDF 处理器
        
        Args:
            temp_dir: 临时文件目录
        """
        self.temp_dir = temp_dir
        os.makedirs(temp_dir, exist_ok=True)
    
    def get_pdf_info(self, file_path: str) -> Dict[str, Any]:
        """
        获取 PDF 文件信息
        
        Args:
            file_path: PDF 文件路径
            
        Returns:
            包含页数、大小等信息的字典
        """
        reader = PdfReader(file_path)
        file_size = os.path.getsize(file_path)
        
        info = {
            "pages": len(reader.pages),
            "size_bytes": file_size,
            "size_kb": file_size / 1024,
            "size_mb": file_size / (1024 * 1024),
            "metadata": {}
        }
        
        # 获取元数据
        if reader.metadata:
            info["metadata"] = {
                "title": reader.metadata.get("/Title", ""),
                "author": reader.metadata.get("/Author", ""),
                "creator": reader.metadata.get("/Creator", ""),
            }
        
        return info
    
    def split_evenly(
        self,
        input_path: str,
        num_parts: int,
        output_prefix: str = None
    ) -> List[str]:
        """
        将 PDF 平均拆分成 N 份
        
        Args:
            input_path: 输入 PDF 文件路径
            num_parts: 拆分份数
            output_prefix: 输出文件前缀
            
        Returns:
            拆分后的文件路径列表
        """
        reader = PdfReader(input_path)
        total_pages = len(reader.pages)
        
        if num_parts > total_pages:
            num_parts = total_pages
            logger.warning(f"Requested parts ({num_parts}) > total pages ({total_pages}), adjusted")
        
        pages_per_part = math.ceil(total_pages / num_parts)
        
        if output_prefix is None:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_prefix = os.path.join(self.temp_dir, base_name)
        
        output_paths = []
        
        for i in range(num_parts):
            writer = PdfWriter()
            start_page = i * pages_per_part
            end_page = min(start_page + pages_per_part, total_pages)
            
            for page_num in range(start_page, end_page):
                writer.add_page(reader.pages[page_num])
            
            output_path = f"{output_prefix}_part{i+1}.pdf"
            
            with open(output_path, "wb") as f:
                writer.write(f)
            
            output_paths.append(output_path)
            logger.info(f"Created {output_path} with pages {start_page+1}-{end_page}")
        
        return output_paths
    
    def split_by_pages(
        self,
        input_path: str,
        pages_per_file: int,
        output_prefix: str = None
    ) -> List[str]:
        """
        按固定页数拆分 PDF
        
        Args:
            input_path: 输入 PDF 文件路径
            pages_per_file: 每个文件的页数
            output_prefix: 输出文件前缀
            
        Returns:
            拆分后的文件路径列表
        """
        reader = PdfReader(input_path)
        total_pages = len(reader.pages)
        num_parts = math.ceil(total_pages / pages_per_file)
        
        if output_prefix is None:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_prefix = os.path.join(self.temp_dir, base_name)
        
        output_paths = []
        
        for i in range(num_parts):
            writer = PdfWriter()
            start_page = i * pages_per_file
            end_page = min(start_page + pages_per_file, total_pages)
            
            for page_num in range(start_page, end_page):
                writer.add_page(reader.pages[page_num])
            
            output_path = f"{output_prefix}_part{i+1}.pdf"
            
            with open(output_path, "wb") as f:
                writer.write(f)
            
            output_paths.append(output_path)
        
        return output_paths
    
    def extract_pages(
        self,
        input_path: str,
        page_range: Tuple[int, int],
        output_path: str = None
    ) -> str:
        """
        提取指定页面范围
        
        Args:
            input_path: 输入 PDF 文件路径
            page_range: 页面范围 (start, end)，从 1 开始
            output_path: 输出文件路径
            
        Returns:
            输出文件路径
        """
        reader = PdfReader(input_path)
        total_pages = len(reader.pages)
        
        start_page = max(1, page_range[0]) - 1  # 转为 0-indexed
        end_page = min(page_range[1], total_pages)
        
        writer = PdfWriter()
        
        for page_num in range(start_page, end_page):
            writer.add_page(reader.pages[page_num])
        
        if output_path is None:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_path = os.path.join(
                self.temp_dir,
                f"{base_name}_pages{page_range[0]}-{page_range[1]}.pdf"
            )
        
        with open(output_path, "wb") as f:
            writer.write(f)
        
        return output_path
    
    def merge(
        self,
        input_paths: List[str],
        output_path: str = None
    ) -> str:
        """
        合并多个 PDF 文件
        
        Args:
            input_paths: 输入 PDF 文件路径列表
            output_path: 输出文件路径
            
        Returns:
            合并后的文件路径
        """
        writer = PdfWriter()
        
        for path in input_paths:
            reader = PdfReader(path)
            for page in reader.pages:
                writer.add_page(page)
        
        if output_path is None:
            output_path = os.path.join(self.temp_dir, "merged.pdf")
        
        with open(output_path, "wb") as f:
            writer.write(f)
        
        return output_path
    
    def rotate_pages(
        self,
        input_path: str,
        rotation: int,
        page_numbers: List[int] = None,
        output_path: str = None
    ) -> str:
        """
        旋转 PDF 页面
        
        Args:
            input_path: 输入 PDF 文件路径
            rotation: 旋转角度（90, 180, 270）
            page_numbers: 要旋转的页面编号（从 1 开始），None 表示全部
            output_path: 输出文件路径
            
        Returns:
            输出文件路径
        """
        reader = PdfReader(input_path)
        writer = PdfWriter()
        
        for i, page in enumerate(reader.pages):
            if page_numbers is None or (i + 1) in page_numbers:
                page.rotate(rotation)
            writer.add_page(page)
        
        if output_path is None:
            base_name = os.path.splitext(os.path.basename(input_path))[0]
            output_path = os.path.join(self.temp_dir, f"{base_name}_rotated.pdf")
        
        with open(output_path, "wb") as f:
            writer.write(f)
        
        return output_path


def parse_split_command(text: str) -> Optional[Dict[str, Any]]:
    """
    解析用户的拆分命令
    
    Args:
        text: 用户输入的文本
        
    Returns:
        解析后的命令参数，或 None
        
    Examples:
        "拆成3份" -> {"action": "split_evenly", "num_parts": 3}
        "提取第5-10页" -> {"action": "extract", "start": 5, "end": 10}
        "每10页拆一个" -> {"action": "split_by_pages", "pages_per_file": 10}
    """
    import re
    
    text = text.strip().lower()
    
    # 拆成 N 份
    match = re.search(r'拆.*?(\d+)\s*份', text)
    if match:
        return {
            "action": "split_evenly",
            "num_parts": int(match.group(1))
        }
    
    # 提取第 X-Y 页
    match = re.search(r'提取.*?第?\s*(\d+)\s*[-到至]\s*(\d+)\s*页?', text)
    if match:
        return {
            "action": "extract",
            "start": int(match.group(1)),
            "end": int(match.group(2))
        }
    
    # 每 N 页拆一个
    match = re.search(r'每\s*(\d+)\s*页', text)
    if match:
        return {
            "action": "split_by_pages",
            "pages_per_file": int(match.group(1))
        }
    
    return None
