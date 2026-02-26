from django.db import models, connection
from django.contrib.auth.models import User
from django.conf import settings
from pgvector.django import VectorField
import json


class TimestampMixin(models.Model):
    """时间戳混入类"""
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='创建时间')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='更新时间')

    class Meta:
        abstract = True


class KnowledgeItem(TimestampMixin):
    """知识库条目主表"""
    STATUS_CHOICES = [
        ('active', '启用'),
        ('archived', '归档'),
        ('deleted', '删除'),
    ]

    SOURCE_TYPE_CHOICES = [
        ('document', '文档'),
        ('wechat', '微信对话'),
        ('voice', '语音记录'),
        ('manual', '手动添加'),
        ('web', '网页爬取'),
    ]

    id = models.BigAutoField(primary_key=True)
    title = models.CharField(max_length=255, verbose_name='标题', blank=True)
    content = models.TextField(verbose_name='内容')
    summary = models.TextField(verbose_name='摘要', blank=True)

    # 来源信息
    source_type = models.CharField(
        max_length=20,
        choices=SOURCE_TYPE_CHOICES,
        default='manual',
        verbose_name='来源类型'
    )
    source_id = models.CharField(max_length=255, blank=True, verbose_name='来源ID')

    # 元数据（JSON格式，存储灵活信息）
    metadata = models.JSONField(default=dict, verbose_name='元数据')

    # 状态
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='active',
        verbose_name='状态',
        db_index=True
    )

    # 向量数据（使用pgvector类型）
    # 维度从配置读取，默认768（对应m3e-base模型）
    embedding = VectorField(
        dimensions=getattr(settings, 'EMBEDDING_DIMENSION', 768),
        null=True,
        blank=True,
        verbose_name='向量嵌入'
    )

    # 操作记录
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_knowledge',
        verbose_name='创建者'
    )
    updated_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='updated_knowledge',
        verbose_name='更新者'
    )

    class Meta:
        db_table = 'knowledge_item'
        verbose_name = '知识库条目'
        verbose_name_plural = '知识库条目'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status']),
            models.Index(fields=['source_type']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return self.title or self.content[:50]

    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content,
            'summary': self.summary,
            'source_type': self.source_type,
            'source_id': self.source_id,
            'metadata': self.metadata,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'updated_at': self.updated_at.isoformat() if self.updated_at else None,
        }


class DocumentSource(TimestampMixin):
    """文档来源表"""
    id = models.BigAutoField(primary_key=True)
    knowledge_item = models.OneToOneField(
        KnowledgeItem,
        on_delete=models.CASCADE,
        related_name='document_source',
        verbose_name='知识库条目'
    )
    file_name = models.CharField(max_length=255, verbose_name='文件名')
    file_path = models.CharField(max_length=500, verbose_name='文件路径')
    file_size = models.BigIntegerField(verbose_name='文件大小(字节)')
    file_type = models.CharField(max_length=50, verbose_name='文件类型')
    file_hash = models.CharField(max_length=64, blank=True, verbose_name='文件哈希')

    class Meta:
        db_table = 'document_source'
        verbose_name = '文档来源'
        verbose_name_plural = '文档来源'

    def __str__(self):
        return self.file_name


class WebSource(TimestampMixin):
    """网页来源表"""
    id = models.BigAutoField(primary_key=True)
    knowledge_item = models.OneToOneField(
        KnowledgeItem,
        on_delete=models.CASCADE,
        related_name='web_source',
        verbose_name='知识库条目'
    )
    url = models.URLField(max_length=500, verbose_name='网页URL')
    title = models.CharField(max_length=255, verbose_name='网页标题', blank=True)
    crawled_at = models.DateTimeField(verbose_name='抓取时间')
    page_id = models.CharField(max_length=100, blank=True, verbose_name='页面ID')
    content_hash = models.CharField(max_length=64, blank=True, verbose_name='内容哈希')
    images_count = models.IntegerField(default=0, verbose_name='图片数量')
    status = models.CharField(
        max_length=20,
        choices=[('success', '成功'), ('failed', '失败'), ('pending', '处理中')],
        default='pending',
        verbose_name='状态'
    )
    error_message = models.TextField(blank=True, verbose_name='错误信息')

    class Meta:
        db_table = 'web_source'
        verbose_name = '网页来源'
        verbose_name_plural = '网页来源'
        indexes = [
            models.Index(fields=['url']),
            models.Index(fields=['status']),
        ]

    def __str__(self):
        return self.url


class WechatConversation(TimestampMixin):
    """微信对话表"""
    id = models.BigAutoField(primary_key=True)
    knowledge_item = models.ForeignKey(
        KnowledgeItem,
        on_delete=models.CASCADE,
        related_name='wechat_conversations',
        verbose_name='知识库条目'
    )
    msg_id = models.CharField(max_length=100, unique=True, verbose_name='消息ID')
    sender = models.CharField(max_length=100, verbose_name='发送者')
    receiver = models.CharField(max_length=100, verbose_name='接收者')
    send_time = models.DateTimeField(verbose_name='发送时间')
    conversation_type = models.CharField(
        max_length=20,
        choices=[('text', '文本'), ('image', '图片'), ('voice', '语音')],
        default='text',
        verbose_name='对话类型'
    )

    class Meta:
        db_table = 'wechat_conversation'
        verbose_name = '微信对话'
        verbose_name_plural = '微信对话'
        indexes = [
            models.Index(fields=['msg_id']),
            models.Index(fields=['send_time']),
        ]

    def __str__(self):
        return f"{self.sender} -> {self.receiver}"


class VoiceRecord(TimestampMixin):
    """语音记录表"""
    id = models.BigAutoField(primary_key=True)
    knowledge_item = models.ForeignKey(
        KnowledgeItem,
        on_delete=models.CASCADE,
        related_name='voice_records',
        verbose_name='知识库条目'
    )
    audio_path = models.CharField(max_length=500, verbose_name='音频路径')
    audio_url = models.CharField(max_length=500, blank=True, verbose_name='音频URL')
    duration = models.IntegerField(verbose_name='时长(秒)')
    transcript = models.TextField(blank=True, verbose_name='转录文本')
    speaker = models.CharField(max_length=100, blank=True, verbose_name='说话人')

    class Meta:
        db_table = 'voice_record'
        verbose_name = '语音记录'
        verbose_name_plural = '语音记录'

    def __str__(self):
        return f"{self.speaker or 'Unknown'} - {self.duration}s"


class AIServiceLog(TimestampMixin):
    """AI服务日志表"""
    SERVICE_CHOICES = [
        ('aliyun', '阿里云百炼'),
        ('fastgpt', 'FastGPT'),
        ('tencent', '腾讯云'),
    ]

    OPERATION_CHOICES = [
        ('upload', '上传知识'),
        ('delete', '删除知识'),
        ('search', '搜索'),
        ('sync', '同步'),
    ]

    STATUS_CHOICES = [
        ('success', '成功'),
        ('failed', '失败'),
        ('pending', '处理中'),
    ]

    id = models.BigAutoField(primary_key=True)
    service = models.CharField(max_length=20, choices=SERVICE_CHOICES, verbose_name='AI服务')
    operation = models.CharField(max_length=20, choices=OPERATION_CHOICES, verbose_name='操作类型')
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, verbose_name='状态')
    knowledge_item = models.ForeignKey(
        KnowledgeItem,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='ai_logs',
        verbose_name='知识库条目'
    )
    request_data = models.JSONField(default=dict, verbose_name='请求数据')
    response_data = models.JSONField(default=dict, blank=True, verbose_name='响应数据')
    error_message = models.TextField(blank=True, verbose_name='错误信息')

    class Meta:
        db_table = 'ai_service_log'
        verbose_name = 'AI服务日志'
        verbose_name_plural = 'AI服务日志'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['service']),
            models.Index(fields=['status']),
            models.Index(fields=['-created_at']),
        ]

    def __str__(self):
        return f"{self.service} - {self.operation} - {self.status}"
