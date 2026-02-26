from django.db.models.signals import post_save, pre_delete
from django.dispatch import receiver
from django.conf import settings
from celery import shared_task

from .models import KnowledgeItem
from .services import EmbeddingService


@shared_task
def generate_embedding_task(item_id: int):
    """异步生成向量嵌入"""
    try:
        item = KnowledgeItem.objects.get(id=item_id)
        embedding_service = EmbeddingService()
        embedding = embedding_service.generate_embedding(item.content)
        item.embedding = embedding
        item.save(update_fields=['embedding'])
    except KnowledgeItem.DoesNotExist:
        pass


@receiver(post_save, sender=KnowledgeItem)
def knowledge_item_post_save(sender, instance, created, **kwargs):
    """知识库条目保存后自动生成向量"""
    # 只在内容变化或新建时生成
    if created or not instance.embedding:
        # 异步生成向量，避免阻塞请求
        generate_embedding_task.delay(instance.id)
