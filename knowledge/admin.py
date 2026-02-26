from django.contrib import admin
from .models import (
    KnowledgeItem,
    DocumentSource,
    WechatConversation,
    VoiceRecord,
    AIServiceLog
)


@admin.register(KnowledgeItem)
class KnowledgeItemAdmin(admin.ModelAdmin):
    list_display = ['id', 'title', 'source_type', 'status', 'created_by', 'created_at']
    list_filter = ['status', 'source_type']
    search_fields = ['title', 'content']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'


@admin.register(DocumentSource)
class DocumentSourceAdmin(admin.ModelAdmin):
    list_display = ['id', 'file_name', 'file_type', 'file_size', 'knowledge_item']
    list_filter = ['file_type']
    search_fields = ['file_name']


@admin.register(WechatConversation)
class WechatConversationAdmin(admin.ModelAdmin):
    list_display = ['id', 'msg_id', 'sender', 'receiver', 'send_time', 'conversation_type']
    list_filter = ['conversation_type']
    date_hierarchy = 'send_time'


@admin.register(VoiceRecord)
class VoiceRecordAdmin(admin.ModelAdmin):
    list_display = ['id', 'speaker', 'duration', 'knowledge_item']
    list_filter = ['speaker']
    search_fields = ['transcript']


@admin.register(AIServiceLog)
class AIServiceLogAdmin(admin.ModelAdmin):
    list_display = ['id', 'service', 'operation', 'status', 'created_at']
    list_filter = ['service', 'operation', 'status']
    readonly_fields = ['created_at', 'updated_at']
    date_hierarchy = 'created_at'
