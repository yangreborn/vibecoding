from django.core.management.base import BaseCommand
from django.conf import settings
from knowledge.models import KnowledgeItem
from knowledge.services import EmbeddingService


class Command(BaseCommand):
    help = '重建所有知识库条目的向量嵌入（更换模型后使用）'

    def add_arguments(self, parser):
        parser.add_argument(
            '--force',
            action='store_true',
            help='强制重建，跳过已有向量的条目',
        )
        parser.add_argument(
            '--batch-size',
            type=int,
            default=10,
            help='批处理大小（默认10）',
        )

    def handle(self, *args, **options):
        force = options['force']
        batch_size = options['batch_size']

        model_name = settings.EMBEDDING_MODEL
        dimension = settings.EMBEDDING_DIMENSION

        self.stdout.write(
            self.style.SUCCESS(
                f'\n开始重建向量嵌入...\n'
                f'模型: {model_name}\n'
                f'维度: {dimension}\n'
                f'批处理大小: {batch_size}\n'
                f'强制重建: {"是" if force else "否（只重建空向量）"}\n'
            )
        )

        # 获取需要重建的条目
        if force:
            queryset = KnowledgeItem.objects.filter(status='active')
        else:
            queryset = KnowledgeItem.objects.filter(
                status='active',
                embedding__isnull=True
            )

        total = queryset.count()
        self.stdout.write(f'待处理条目数: {total}\n')

        if total == 0:
            self.stdout.write(self.style.WARNING('没有需要处理的条目'))
            return

        # 初始化嵌入服务
        embedding_service = EmbeddingService()

        # 分批处理
        processed = 0
        failed = 0

        for offset in range(0, total, batch_size):
            batch = list(queryset[offset:offset + batch_size])

            for item in batch:
                try:
                    # 生成向量
                    embedding = embedding_service.generate_embedding(item.content)

                    # 验证维度
                    if len(embedding) != dimension:
                        self.stderr.write(
                            self.style.ERROR(
                                f'❌ 条目 {item.id} 向量维度不匹配: '
                                f'期望{dimension}, 实际{len(embedding)}'
                            )
                        )
                        failed += 1
                        continue

                    # 保存向量
                    item.embedding = embedding
                    item.save(update_fields=['embedding'])

                    processed += 1
                    self.stdout.write(
                        f'✓ 条目 {item.id}: {item.title or item.content[:30]}...'
                    )

                except Exception as e:
                    failed += 1
                    self.stderr.write(
                        self.style.ERROR(
                            f'❌ 条目 {item.id} 处理失败: {str(e)}'
                        )
                    )

        # 输出统计
        self.stdout.write(
            self.style.SUCCESS(
                f'\n重建完成!\n'
                f'成功: {processed}/{total}\n'
                f'失败: {failed}\n'
            )
        )
