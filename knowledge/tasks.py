"""
异步任务定义
"""
import logging
from celery import shared_task
from .services import EmbeddingService

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def generate_embedding_task(self, item_id: int):
    """
    异步生成向量嵌入任务

    Args:
        item_id: 知识库条目ID
    """
    from .models import KnowledgeItem

    try:
        item = KnowledgeItem.objects.get(id=item_id)
        embedding_service = EmbeddingService()
        embedding = embedding_service.generate_embedding(item.content)
        item.embedding = embedding
        item.save(update_fields=['embedding'])
        logger.info(f"成功生成向量嵌入: item_id={item_id}")
        return {'item_id': item_id, 'status': 'success'}
    except KnowledgeItem.DoesNotExist:
        logger.error(f"知识库条目不存在: item_id={item_id}")
        raise
    except Exception as e:
        logger.error(f"生成向量嵌入失败: item_id={item_id}, error={str(e)}")
        # 重试
        if self.request.retries < self.max_retries:
            raise self.retry(exc=e, countdown=2 ** self.request.retries)
        raise
