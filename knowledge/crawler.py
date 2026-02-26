"""
网页爬取和HTML解析服务
"""
import hashlib
import logging
import re
from datetime import datetime
from typing import Optional, Tuple, List
import requests
from bs4 import BeautifulSoup
from markdownify import markdownify as md

logger = logging.getLogger(__name__)


class WebCrawler:
    """网页爬取器"""

    def __init__(self, timeout: int = 30):
        self.timeout = timeout
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
        })

    def fetch(self, url: str) -> Tuple[bool, str, Optional[str]]:
        """
        获取网页内容

        Args:
            url: 网页URL

        Returns:
            (success, html_content, error_message)
        """
        try:
            response = self.session.get(url, timeout=self.timeout)
            response.raise_for_status()
            response.encoding = response.apparent_encoding
            return True, response.text, None
        except requests.exceptions.Timeout:
            error = f"请求超时: {url}"
            logger.error(error)
            return False, "", error
        except requests.exceptions.RequestException as e:
            error = f"请求失败: {str(e)}"
            logger.error(error)
            return False, "", error
        except Exception as e:
            error = f"未知错误: {str(e)}"
            logger.error(error)
            return False, "", error


class HTMLParser:
    """HTML解析器"""

    def __init__(self, html: str):
        self.soup = BeautifulSoup(html, 'html.parser')
        self.images_count = 0

    def parse(self) -> Tuple[str, str, int]:
        """
        解析HTML，生成Markdown内容

        Returns:
            (title, markdown_content, images_count)
        """
        # 提取标题
        title = self._extract_title()

        # 提取正文内容
        content_div = self.soup.find('div', class_='main-content-container')

        if not content_div:
            # 如果没找到主内容容器，尝试获取整个body
            body = self.soup.find('body')
            content = body if body else self.soup
        else:
            content = content_div

        # 生成Markdown
        markdown = self._convert_to_markdown(content)

        return title, markdown, self.images_count

    def _extract_title(self) -> str:
        """提取标题"""
        # 尝试从特定class提取
        title_div = self.soup.find('div', class_='text-center font-medium mt-10 mb-10')
        if title_div:
            title_text = title_div.get_text(strip=True)
            if title_text and len(title_text) > 2:
                return title_text

        # 尝试从h1标签提取
        h1 = self.soup.find('h1')
        if h1:
            return h1.get_text(strip=True)

        # 尝试从title标签提取
        title_tag = self.soup.find('title')
        if title_tag:
            return title_tag.get_text(strip=True)

        return "未命名文档"

    def _convert_to_markdown(self, soup) -> str:
        """
        将HTML转换为Markdown

        Args:
            soup: BeautifulSoup对象

        Returns:
            Markdown文本
        """
        # 预处理：移除不需要的元素
        for element in soup.find_all(['script', 'style', 'noscript']):
            element.decompose()

        # 处理图片
        for img in soup.find_all('img'):
            self._process_image(img)

        # 使用markdownify转换
        markdown = md(str(soup), heading_style="ATX")

        # 清理多余的空行
        lines = [line for line in markdown.split('\n') if line.strip()]
        cleaned = '\n\n'.join(lines)

        return cleaned

    def _process_image(self, img):
        """处理图片标签"""
        src = img.get('src')
        alt = img.get('alt', '图片')

        if src:
            self.images_count += 1
            # 将img替换为markdown格式的图片链接
            img.name = None
            img.string = f'\n\n![{alt}]({src})\n\n'

    @staticmethod
    def extract_page_id(url: str) -> str:
        """
        从URL中提取页面ID
        例如: https://ma3you.com/help/123 -> 123
        """
        match = re.search(r'/(\d+)/?$', url)
        if match:
            return match.group(1)
        return ""

    @staticmethod
    def calculate_content_hash(content: str) -> str:
        """计算内容哈希"""
        return hashlib.md5(content.encode('utf-8')).hexdigest()


class WebDocumentService:
    """网页文档服务"""

    def __init__(self):
        self.crawler = WebCrawler()

    def crawl_and_parse(self, url: str) -> Tuple[bool, dict, Optional[str]]:
        """
        爬取并解析网页

        Args:
            url: 网页URL

        Returns:
            (success, data, error_message)
            data包含:
                - url: 原始URL
                - title: 标题
                - content: Markdown内容
                - page_id: 页面ID
                - content_hash: 内容哈希
                - images_count: 图片数量
                - crawled_at: 爬取时间
        """
        # 抓取网页
        success, html, error = self.crawler.fetch(url)
        if not success:
            return False, {}, error

        # 解析HTML
        parser = HTMLParser(html)
        title, markdown_content, images_count = parser.parse()

        # 提取页面ID
        page_id = HTMLParser.extract_page_id(url)

        # 计算内容哈希
        content_hash = HTMLParser.calculate_content_hash(markdown_content)

        data = {
            'url': url,
            'title': title,
            'content': markdown_content,
            'page_id': page_id,
            'content_hash': content_hash,
            'images_count': images_count,
            'crawled_at': datetime.now(),
        }

        return True, data, None

    def batch_crawl(self, urls: List[str]) -> List[dict]:
        """
        批量爬取网页

        Args:
            urls: URL列表

        Returns:
            爬取结果列表
        """
        results = []
        for url in urls:
            success, data, error = self.crawl_and_parse(url)
            result = {
                'url': url,
                'success': success,
                'data': data if success else None,
                'error': error,
            }
            results.append(result)
        return results
