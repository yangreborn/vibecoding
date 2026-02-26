from django.apps import AppConfig


class KnowledgeConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'knowledge'
    verbose_name = '知识库管理'

    def ready(self):
        # pgvector 扩展初始化移到迁移中处理
        # 不在这里自动初始化，避免启动时数据库连接问题
        import knowledge.signals
