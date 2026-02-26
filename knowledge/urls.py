from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import (
    KnowledgeItemViewSet,
    DocumentSourceViewSet,
    WechatConversationViewSet,
    VoiceRecordViewSet,
    AIServiceLogViewSet,
    WebSourceViewSet,
)

router = DefaultRouter()
router.register(r'items', KnowledgeItemViewSet, basename='knowledge-item')
router.register(r'documents', DocumentSourceViewSet, basename='document')
router.register(r'web', WebSourceViewSet, basename='web')
router.register(r'wechat', WechatConversationViewSet, basename='wechat')
router.register(r'voice', VoiceRecordViewSet, basename='voice')
router.register(r'ai-logs', AIServiceLogViewSet, basename='ai-log')

urlpatterns = [
    path('', include(router.urls)),
]
