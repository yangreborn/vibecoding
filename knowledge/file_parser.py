"""
文件解析服务
支持解析PDF、Word、TXT、Markdown等格式
"""
import logging
import os
from typing import Optional, Tuple
from pathlib import Path

try:
    from PyPDF2 import PdfReader
except ImportError:
    PdfReader = None

try:
    from docx import Document
except ImportError:
    Document = None

logger = logging.getLogger(__name__)


class FileParser:
    """文件解析器"""

    SUPPORTED_TYPES = {
        'pdf': 'application/pdf',
        'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
        'doc': 'application/msword',
        'txt': 'text/plain',
        'md': 'text/markdown',
        'markdown': 'text/markdown',
    }

    def __init__(self, file_path: str):
        self.file_path = file_path
        self.file_ext = Path(file_path).suffix.lower().lstrip('.')

    def parse(self) -> Tuple[bool, str, Optional[str]]:
        """
        解析文件内容

        Returns:
            (success, content, error_message)
        """
        if self.file_ext == 'pdf':
            return self._parse_pdf()
        elif self.file_ext in ['docx', 'doc']:
            return self._parse_docx()
        elif self.file_ext in ['txt', 'md', 'markdown']:
            return self._parse_text()
        else:
            return False, "", f"不支持的文件类型: {self.file_ext}"

    def _parse_pdf(self) -> Tuple[bool, str, Optional[str]]:
        """解析PDF文件"""
        if PdfReader is None:
            return False, "", "PyPDF2未安装，请运行: pip install PyPDF2"

        try:
            reader = PdfReader(self.file_path)
            text_parts = []

            for page in reader.pages:
                try:
                    text = page.extract_text()
                    if text:
                        text_parts.append(text)
                except Exception as e:
                    logger.warning(f"解析PDF页面失败: {str(e)}")
                    continue

            content = '\n\n'.join(text_parts)
            return True, content, None
        except Exception as e:
            error = f"PDF解析失败: {str(e)}"
            logger.error(error)
            return False, "", error

    def _parse_docx(self) -> Tuple[bool, str, Optional[str]]:
        """解析Word文档"""
        if Document is None:
            return False, "", "python-docx未安装，请运行: pip install python-docx"

        try:
            doc = Document(self.file_path)
            text_parts = []

            # 解析段落
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text)

            # 解析表格
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = [cell.text.strip() for cell in row.cells]
                    table_text.append(' | '.join(row_text))
                if table_text:
                    text_parts.append('\n'.join(table_text))

            content = '\n\n'.join(text_parts)
            return True, content, None
        except Exception as e:
            error = f"Word文档解析失败: {str(e)}"
            logger.error(error)
            return False, "", error

    def _parse_text(self) -> Tuple[bool, str, Optional[str]]:
        """解析文本文件"""
        try:
            # 尝试多种编码
            encodings = ['utf-8', 'gbk', 'gb2312', 'latin-1']

            for encoding in encodings:
                try:
                    with open(self.file_path, 'r', encoding=encoding) as f:
                        content = f.read()
                    return True, content, None
                except UnicodeDecodeError:
                    continue

            return False, "", "无法解码文件，尝试的编码: " + ', '.join(encodings)
        except Exception as e:
            error = f"文本文件解析失败: {str(e)}"
            logger.error(error)
            return False, "", error

    @staticmethod
    def get_file_info(file_path: str) -> dict:
        """
        获取文件信息

        Returns:
            文件信息字典
        """
        path = Path(file_path)
        stat = os.stat(file_path)

        return {
            'filename': path.name,
            'size': stat.st_size,
            'extension': path.suffix.lower().lstrip('.'),
            'mime_type': FileParser.get_mime_type(path.suffix.lower().lstrip('.')),
        }

    @staticmethod
    def get_mime_type(ext: str) -> str:
        """获取文件的MIME类型"""
        return FileParser.SUPPORTED_TYPES.get(ext.lower(), 'application/octet-stream')

    @staticmethod
    def calculate_file_hash(file_path: str) -> str:
        """计算文件哈希值"""
        import hashlib
        hash_md5 = hashlib.md5()
        with open(file_path, "rb") as f:
            for chunk in iter(lambda: f.read(4096), b""):
                hash_md5.update(chunk)
        return hash_md5.hexdigest()
