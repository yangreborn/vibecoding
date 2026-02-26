import logging
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.permissions import IsAuthenticated
from django.contrib.auth.models import User
from django.db.models import Q
from django.conf import settings
import os

logger = logging.getLogger(__name__)

from .models import (
    KnowledgeItem,
    DocumentSource,
    WechatConversation,
    VoiceRecord,
    AIServiceLog,
    WebSource,
)
from .serializers import (
    KnowledgeItemSerializer,
    KnowledgeItemCreateSerializer,
    DocumentSourceSerializer,
    WechatConversationSerializer,
    VoiceRecordSerializer,
    AIServiceLogSerializer,
    SearchRequestSerializer,
    SearchResultSerializer,
    FileUploadSerializer,
    WebCrawlSerializer,
    WebCrawlRequestSerializer,
    WebSourceSerializer,
)
from .services import EmbeddingService, VectorSearchService, AISyncService
from .crawler import WebDocumentService
from .file_parser import FileParser


class KnowledgeItemViewSet(viewsets.ModelViewSet):
    """知识库条目视图集"""
    permission_classes = [IsAuthenticated]

    def get_queryset(self):
        queryset = KnowledgeItem.objects.exclude(status='deleted')
        status_filter = self.request.query_params.get('status')
        source_type = self.request.query_params.get('source_type')
        search = self.request.query_params.get('search')

        if status_filter:
            queryset = queryset.filter(status=status_filter)
        if source_type:
            queryset = queryset.filter(source_type=source_type)
        if search:
            queryset = queryset.filter(
                Q(title__icontains=search) | Q(content__icontains=search)
            )

        return queryset.select_related('created_by', 'updated_by')

    def get_serializer_class(self):
        if self.action in ['create', 'update', 'partial_update']:
            return KnowledgeItemCreateSerializer
        return KnowledgeItemSerializer

    def perform_create(self, serializer):
        serializer.save(created_by=self.request.user)

    def perform_update(self, serializer):
        serializer.save(updated_by=self.request.user)

    @action(detail=False, methods=['post'], url_path='search')
    def search(self, request):
        """向量搜索接口"""
        serializer = SearchRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        query = serializer.validated_data['query']
        top_k = serializer.validated_data['top_k']
        source_type = serializer.validated_data.get('source_type')
        status_filter = serializer.validated_data.get('status', 'active')

        # 执行向量搜索
        search_service = VectorSearchService()
        results = search_service.search(query, top_k, source_type, status_filter)

        # 序列化结果
        serializer = SearchResultSerializer(results, many=True)
        return Response(serializer.data)

    @action(detail=True, methods=['post'], url_path='regenerate-embedding')
    def regenerate_embedding(self, request, pk=None):
        """重新生成向量"""
        item = self.get_object()

        try:
            embedding_service = EmbeddingService()
            embedding = embedding_service.generate_embedding(item.content)
            item.embedding = embedding
            item.save(update_fields=['embedding'])
            return Response({'message': '向量重新生成成功'})
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=True, methods=['post'], url_path='sync-to-ai')
    def sync_to_ai(self, request, pk=None):
        """同步到AI服务"""
        item = self.get_object()
        service_name = request.data.get('service')

        if not service_name:
            return Response(
                {'error': '请指定要同步的AI服务'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            sync_service = AISyncService()
            result = sync_service.upload_to_service(service_name, item)
            return Response(result)
        except Exception as e:
            return Response(
                {'error': str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'], url_path='upload-document')
    def upload_document(self, request):
        """上传文档并解析内容"""
        serializer = FileUploadSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        file = serializer.validated_data['file']
        title = serializer.validated_data.get('title', file.name)
        summary = serializer.validated_data.get('summary', '')
        category = serializer.validated_data.get('category', '')

        # 保存文件
        file_path = self._save_uploaded_file(file)

        # 解析文件内容
        parser = FileParser(file_path)
        success, content, error = parser.parse()

        if not success:
            # 删除文件
            if os.path.exists(file_path):
                os.remove(file_path)
            return Response(
                {'error': f'文件解析失败: {error}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # 创建知识库条目
            knowledge_item = KnowledgeItem.objects.create(
                title=title,
                content=content,
                summary=summary,
                source_type='document',
                metadata={
                    'category': category,
                    'file_info': parser.get_file_info(file_path),
                },
                status='active',
                created_by=request.user,
            )

            # 异步生成向量嵌入
            self._generate_embedding_async(knowledge_item.id)

            # 创建文档来源记录
            file_info = parser.get_file_info(file_path)
            DocumentSource.objects.create(
                knowledge_item=knowledge_item,
                file_name=file.name,
                file_path=file_path,
                file_size=file_info['size'],
                file_type=file_info['extension'],
                file_hash=FileParser.calculate_file_hash(file_path),
            )

            # 返回创建的知识库条目
            result_serializer = KnowledgeItemSerializer(knowledge_item)
            return Response(result_serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            # 删除文件
            if os.path.exists(file_path):
                os.remove(file_path)
            return Response(
                {'error': f'创建知识条目失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'], url_path='crawl-web')
    def crawl_web(self, request):
        """爬取网页并生成文档"""
        serializer = WebCrawlSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        url = serializer.validated_data['url']
        title = serializer.validated_data.get('title', '')
        summary = serializer.validated_data.get('summary', '')

        # 爬取并解析网页
        web_service = WebDocumentService()
        success, data, error = web_service.crawl_and_parse(url)

        if not success:
            return Response(
                {'error': f'网页爬取失败: {error}'},
                status=status.HTTP_400_BAD_REQUEST
            )

        try:
            # 使用网页标题或用户提供的标题
            final_title = title if title else data['title']

            # 创建知识库条目
            knowledge_item = KnowledgeItem.objects.create(
                title=final_title,
                content=data['content'],
                summary=summary,
                source_type='web',
                source_id=data['page_id'],
                metadata={
                    'url': url,
                    'crawled_at': data['crawled_at'].isoformat() if data['crawled_at'] else None,
                },
                status='active',
                created_by=request.user,
            )

            # 异步生成向量嵌入
            self._generate_embedding_async(knowledge_item.id)

            # 创建网页来源记录
            WebSource.objects.create(
                knowledge_item=knowledge_item,
                url=url,
                title=data['title'],
                crawled_at=data['crawled_at'],
                page_id=data['page_id'],
                content_hash=data['content_hash'],
                images_count=data['images_count'],
                status='success',
            )

            # 返回创建的知识库条目
            result_serializer = KnowledgeItemSerializer(knowledge_item)
            return Response(result_serializer.data, status=status.HTTP_201_CREATED)

        except Exception as e:
            return Response(
                {'error': f'创建知识条目失败: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )

    @action(detail=False, methods=['post'], url_path='batch-crawl-web')
    def batch_crawl_web(self, request):
        """批量爬取网页"""
        serializer = WebCrawlRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        urls = serializer.validated_data['urls']
        title = serializer.validated_data.get('title', '')
        summary = serializer.validated_data.get('summary', '')

        web_service = WebDocumentService()
        results = []
        created_items = []

        for url in urls:
            success, data, error = web_service.crawl_and_parse(url)

            if success:
                try:
                    final_title = title if title else data['title']

                    knowledge_item = KnowledgeItem.objects.create(
                        title=final_title,
                        content=data['content'],
                        summary=summary,
                        source_type='web',
                        source_id=data['page_id'],
                        metadata={
                            'url': url,
                            'crawled_at': data['crawled_at'].isoformat() if data['crawled_at'] else None,
                        },
                        status='active',
                        created_by=request.user,
                    )

                    # 异步生成向量嵌入
                    self._generate_embedding_async(knowledge_item.id)

                    # 创建网页来源记录
                    WebSource.objects.create(
                        knowledge_item=knowledge_item,
                        url=url,
                        title=data['title'],
                        crawled_at=data['crawled_at'],
                        page_id=data['page_id'],
                        content_hash=data['content_hash'],
                        images_count=data['images_count'],
                        status='success',
                    )

                    created_items.append(knowledge_item)
                    results.append({
                        'url': url,
                        'success': True,
                        'item_id': knowledge_item.id,
                        'title': data['title'],
                    })
                except Exception as e:
                    results.append({
                        'url': url,
                        'success': False,
                        'error': f'创建失败: {str(e)}',
                    })
            else:
                results.append({
                    'url': url,
                    'success': False,
                    'error': error,
                })

        return Response({
            'total': len(urls),
            'success_count': len([r for r in results if r['success']]),
            'failed_count': len([r for r in results if not r['success']]),
            'results': results,
        })

    def _save_uploaded_file(self, file) -> str:
        """保存上传的文件"""
        # 创建按日期组织的目录
        from datetime import datetime
        date_dir = datetime.now().strftime('%Y/%m/%d')
        upload_dir = os.path.join(settings.MEDIA_ROOT, 'documents', date_dir)

        os.makedirs(upload_dir, exist_ok=True)

        # 生成安全的文件名
        import uuid
        file_ext = os.path.splitext(file.name)[1]
        safe_filename = f"{uuid.uuid4().hex}{file_ext}"
        file_path = os.path.join(upload_dir, safe_filename)

        # 保存文件
        with open(file_path, 'wb+') as destination:
            for chunk in file.chunks():
                destination.write(chunk)

        return file_path

    def _generate_embedding_async(self, item_id: int):
        """异步生成向量嵌入"""
        from .tasks import generate_embedding_task
        # 使用Celery异步任务
        try:
            generate_embedding_task.delay(item_id)
        except Exception as e:
            logger.error(f"异步任务提交失败: {str(e)}")
            # 如果Celery不可用，降级为同步生成
            try:
                item = KnowledgeItem.objects.get(id=item_id)
                embedding_service = EmbeddingService()
                embedding = embedding_service.generate_embedding(item.content)
                item.embedding = embedding
                item.save(update_fields=['embedding'])
            except Exception as sync_error:
                logger.error(f"同步生成嵌入失败: {str(sync_error)}")


class DocumentSourceViewSet(viewsets.ModelViewSet):
    """文档来源视图集"""
    queryset = DocumentSource.objects.select_related('knowledge_item')
    serializer_class = DocumentSourceSerializer
    permission_classes = [IsAuthenticated]


class WebSourceViewSet(viewsets.ModelViewSet):
    """网页来源视图集"""
    queryset = WebSource.objects.select_related('knowledge_item')
    serializer_class = WebSourceSerializer
    permission_classes = [IsAuthenticated]


class WechatConversationViewSet(viewsets.ModelViewSet):
    """微信对话视图集"""
    queryset = WechatConversation.objects.select_related('knowledge_item')
    serializer_class = WechatConversationSerializer
    permission_classes = [IsAuthenticated]


class VoiceRecordViewSet(viewsets.ModelViewSet):
    """语音记录视图集"""
    queryset = VoiceRecord.objects.select_related('knowledge_item')
    serializer_class = VoiceRecordSerializer
    permission_classes = [IsAuthenticated]


class AIServiceLogViewSet(viewsets.ReadOnlyModelViewSet):
    """AI服务日志视图集（只读）"""
    queryset = AIServiceLog.objects.all()
    serializer_class = AIServiceLogSerializer
    permission_classes = [IsAuthenticated]
    filterset_fields = ['service', 'operation', 'status']
