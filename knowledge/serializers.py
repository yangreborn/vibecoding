from rest_framework import serializers
from .models import (
    KnowledgeItem,
    DocumentSource,
    WechatConversation,
    VoiceRecord,
    AIServiceLog,
    WebSource
)


class KnowledgeItemSerializer(serializers.ModelSerializer):
    created_by_name = serializers.CharField(source='created_by.username', read_only=True)
    updated_by_name = serializers.CharField(source='updated_by.username', read_only=True)

    class Meta:
        model = KnowledgeItem
        fields = [
            'id',
            'title',
            'content',
            'summary',
            'source_type',
            'source_id',
            'metadata',
            'status',
            'created_by',
            'created_by_name',
            'updated_by',
            'updated_by_name',
            'created_at',
            'updated_at',
        ]
        read_only_fields = ['created_at', 'updated_at']


class KnowledgeItemCreateSerializer(serializers.ModelSerializer):
    """创建知识库条目的序列化器"""

    class Meta:
        model = KnowledgeItem
        fields = [
            'title',
            'content',
            'summary',
            'source_type',
            'source_id',
            'metadata',
            'status',
        ]

    def validate_content(self, value):
        if not value or len(value.strip()) < 10:
            raise serializers.ValidationError('内容不能为空且至少10个字符')
        return value


class DocumentSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = DocumentSource
        fields = '__all__'


class WebSourceSerializer(serializers.ModelSerializer):
    class Meta:
        model = WebSource
        fields = '__all__'


class WechatConversationSerializer(serializers.ModelSerializer):
    class Meta:
        model = WechatConversation
        fields = '__all__'


class VoiceRecordSerializer(serializers.ModelSerializer):
    class Meta:
        model = VoiceRecord
        fields = '__all__'


class AIServiceLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = AIServiceLog
        fields = '__all__'


class SearchRequestSerializer(serializers.Serializer):
    """搜索请求序列化器"""
    query = serializers.CharField(min_length=2, max_length=500)
    top_k = serializers.IntegerField(min_value=1, max_value=100, default=5)
    source_type = serializers.ChoiceField(
        choices=KnowledgeItem.SOURCE_TYPE_CHOICES,
        required=False
    )
    status = serializers.ChoiceField(
        choices=KnowledgeItem.STATUS_CHOICES,
        default='active'
    )


class SearchResultSerializer(serializers.Serializer):
    """搜索结果序列化器"""
    id = serializers.IntegerField()
    title = serializers.CharField(allow_blank=True)
    content = serializers.CharField()
    summary = serializers.CharField(allow_blank=True)
    source_type = serializers.CharField()
    score = serializers.FloatField()
    metadata = serializers.DictField()
    created_at = serializers.DateTimeField()


class FileUploadSerializer(serializers.Serializer):
    """文件上传序列化器"""
    file = serializers.FileField()
    title = serializers.CharField(required=False, allow_blank=True)
    summary = serializers.CharField(required=False, allow_blank=True)
    category = serializers.CharField(required=False, allow_blank=True)


class WebCrawlSerializer(serializers.Serializer):
    """网页爬取序列化器"""
    url = serializers.URLField()
    title = serializers.CharField(required=False, allow_blank=True)
    summary = serializers.CharField(required=False, allow_blank=True)


class WebCrawlRequestSerializer(serializers.Serializer):
    """批量网页爬取请求序列化器"""
    urls = serializers.ListField(child=serializers.URLField(), min_length=1)
    title = serializers.CharField(required=False, allow_blank=True)
    summary = serializers.CharField(required=False, allow_blank=True)
