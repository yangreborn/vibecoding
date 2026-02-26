import os
from typing import List, Dict, Any
from django.conf import settings
import numpy as np
from sentence_transformers import SentenceTransformer
import logging

from .models import KnowledgeItem, AIServiceLog

logger = logging.getLogger(__name__)


class EmbeddingService:
    """向量嵌入服务"""

    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL
        self.dimension = settings.EMBEDDING_DIMENSION
        self._model = None

    @property
    def model(self):
        """延迟加载模型"""
        if self._model is None:
            logger.info(f"Loading embedding model: {self.model_name}")
            self._model = SentenceTransformer(self.model_name)
        return self._model

    def generate_embedding(self, text: str) -> List[float]:
        """生成文本的向量嵌入"""
        if not text or not text.strip():
            raise ValueError("文本不能为空")

        # 生成向量
        embedding = self.model.encode(
            text,
            convert_to_numpy=True,
            normalize_embeddings=True  # 归一化，用于余弦相似度
        )

        return embedding.tolist()

    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """批量生成向量嵌入"""
        if not texts:
            return []

        embeddings = self.model.encode(
            texts,
            convert_to_numpy=True,
            normalize_embeddings=True
        )

        return embeddings.tolist()


class VectorSearchService:
    """向量搜索服务"""

    def __init__(self):
        self.embedding_service = EmbeddingService()

    def search(
        self,
        query: str,
        top_k: int = 5,
        source_type: str = None,
        status: str = 'active'
    ) -> List[Dict[str, Any]]:
        """
        向量搜索

        Args:
            query: 搜索查询文本
            top_k: 返回结果数量
            source_type: 来源类型过滤
            status: 状态过滤

        Returns:
            搜索结果列表，包含相似度分数
        """
        try:
            # 生成查询向量
            query_vector = self.embedding_service.generate_embedding(query)

            # 构建查询
            from django.db import connection

            with connection.cursor() as cursor:
                base_query = """
                    SELECT id, title, content, summary, source_type, metadata,
                           created_at,
                           1 - (embedding <=> %s) as score
                    FROM knowledge_item
                    WHERE embedding IS NOT NULL
                    AND status = %s
                """
                params = [query_vector, status]

                if source_type:
                    base_query += " AND source_type = %s"
                    params.append(source_type)

                base_query += " ORDER BY embedding <=> %s LIMIT %s"
                params.extend([query_vector, top_k])

                cursor.execute(base_query, params)
                results = cursor.fetchall()

                # 转换为字典列表
                columns = [desc[0] for desc in cursor.description]
                return [
                    {
                        'id': row[0],
                        'title': row[1],
                        'content': row[2],
                        'summary': row[3],
                        'source_type': row[4],
                        'metadata': row[5] or {},
                        'created_at': row[6],
                        'score': float(row[7]),
                    }
                    for row in results
                ]

        except Exception as e:
            logger.error(f"向量搜索失败: {str(e)}")
            raise

    def keyword_search(
        self,
        query: str,
        top_k: int = 5,
        source_type: str = None,
        status: str = 'active'
    ) -> List[Dict[str, Any]]:
        """
        关键词搜索（作为向量搜索的补充）

        Args:
            query: 搜索关键词
            top_k: 返回结果数量
            source_type: 来源类型过滤
            status: 状态过滤

        Returns:
            搜索结果列表
        """
        queryset = KnowledgeItem.objects.filter(
            status=status,
            embedding__isnull=False
        )

        if source_type:
            queryset = queryset.filter(source_type=source_type)

        # 关键词搜索
        queryset = queryset.filter(
            title__icontains=query
        ) | queryset.filter(
            content__icontains=query
        )

        results = queryset[:top_k]

        return [
            {
                'id': r.id,
                'title': r.title,
                'content': r.content,
                'summary': r.summary,
                'source_type': r.source_type,
                'metadata': r.metadata,
                'created_at': r.created_at,
                'score': 0.5,  # 关键词匹配给固定分数
            }
            for r in results
        ]

    def hybrid_search(
        self,
        query: str,
        top_k: int = 5,
        source_type: str = None,
        status: str = 'active',
        vector_weight: float = 0.7
    ) -> List[Dict[str, Any]]:
        """
        混合搜索（向量 + 关键词）

        Args:
            query: 搜索查询
            top_k: 返回结果数量
            source_type: 来源类型过滤
            status: 状态过滤
            vector_weight: 向量搜索的权重

        Returns:
            融合后的搜索结果
        """
        # 并行执行两种搜索
        vector_results = self.search(query, top_k * 2, source_type, status)
        keyword_results = self.keyword_search(query, top_k * 2, source_type, status)

        # 融合结果
        merged = {}

        # 合并向量结果
        for result in vector_results:
            item_id = result['id']
            merged[item_id] = {
                **result,
                'vector_score': result['score'],
                'keyword_score': 0.0,
            }

        # 合并关键词结果
        for result in keyword_results:
            item_id = result['id']
            if item_id in merged:
                merged[item_id]['keyword_score'] = result['score']
            else:
                merged[item_id] = {
                    **result,
                    'vector_score': 0.0,
                    'keyword_score': result['score'],
                }

        # 计算融合分数并排序
        for item_id in merged:
            item = merged[item_id]
            item['score'] = (
                item['vector_score'] * vector_weight +
                item['keyword_score'] * (1 - vector_weight)
            )

        # 排序并返回
        sorted_results = sorted(
            merged.values(),
            key=lambda x: x['score'],
            reverse=True
        )

        return sorted_results[:top_k]


class AISyncService:
    """AI服务同步服务"""

    def __init__(self):
        self.ai_services = settings.AI_SERVICES

    def upload_to_service(
        self,
        service_name: str,
        item: KnowledgeItem
    ) -> Dict[str, Any]:
        """
        上传知识到指定的AI服务

        Args:
            service_name: AI服务名称
            item: 知识库条目

        Returns:
            上传结果
        """
        if service_name not in self.ai_services:
            raise ValueError(f"不支持的AI服务: {service_name}")

        service_config = self.ai_services[service_name]

        if not service_config.get('enabled'):
            raise ValueError(f"AI服务 {service_name} 未启用或未配置")

        try:
            # 记录开始日志
            log = AIServiceLog.objects.create(
                service=service_name,
                operation='upload',
                status='pending',
                knowledge_item=item,
                request_data=item.to_dict(),
            )

            # 调用对应服务的上传方法
            if service_name == 'aliyun':
                result = self._upload_to_aliyun(item, service_config)
            elif service_name == 'fastgpt':
                result = self._upload_to_fastgpt(item, service_config)
            elif service_name == 'tencent':
                result = self._upload_to_tencent(item, service_config)
            else:
                raise ValueError(f"未实现的服务: {service_name}")

            # 更新日志状态
            log.status = 'success'
            log.response_data = result
            log.save()

            return result

        except Exception as e:
            # 更新日志为失败
            if 'log' in locals():
                log.status = 'failed'
                log.error_message = str(e)
                log.save()

            logger.error(f"上传到 {service_name} 失败: {str(e)}")
            raise

    def _upload_to_aliyun(self, item: KnowledgeItem, config: Dict) -> Dict:
        """上传到阿里云百炼"""
        # TODO: 实现阿里云百炼的API调用
        return {'service': 'aliyun', 'status': 'success', 'message': '待实现'}

    def _upload_to_fastgpt(self, item: KnowledgeItem, config: Dict) -> Dict:
        """上传到FastGPT"""
        # TODO: 实现FastGPT的API调用
        return {'service': 'fastgpt', 'status': 'success', 'message': '待实现'}

    def _upload_to_tencent(self, item: KnowledgeItem, config: Dict) -> Dict:
        """上传到腾讯云"""
        # TODO: 实现腾讯云的API调用
        return {'service': 'tencent', 'status': 'success', 'message': '待实现'}

    def delete_from_service(
        self,
        service_name: str,
        item: KnowledgeItem
    ) -> Dict[str, Any]:
        """
        从AI服务删除知识

        Args:
            service_name: AI服务名称
            item: 知识库条目

        Returns:
            删除结果
        """
        # TODO: 实现删除逻辑
        return {'service': service_name, 'status': 'success', 'message': '待实现'}
