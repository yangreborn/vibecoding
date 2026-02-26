from django.core.management.base import BaseCommand
from django.conf import settings


class Command(BaseCommand):
    help = '验证向量模型配置是否正确'

    def handle(self, *args, **options):
        model_name = settings.EMBEDDING_MODEL
        configured_dimension = settings.EMBEDDING_DIMENSION
        dimensions_map = getattr(settings, 'EMBEDDING_DIMENSIONS', {})

        self.stdout.write('\n' + '='*50)
        self.stdout.write('向量模型配置验证')
        self.stdout.write('='*50 + '\n')

        # 显示当前配置
        self.stdout.write(f'配置模型: {model_name}')
        self.stdout.write(f'配置维度: {configured_dimension}\n')

        # 验证模型是否在映射表中
        if model_name in dimensions_map:
            expected_dimension = dimensions_map[model_name]
            self.stdout.write(f'预期维度: {expected_dimension}\n')

            if configured_dimension == expected_dimension:
                self.stdout.write(
                    self.style.SUCCESS('✓ 配置正确！维度匹配\n')
                )
            else:
                self.stdout.write(
                    self.style.ERROR(
                        f'✗ 维度不匹配！\n'
                        f'  配置: {configured_dimension}\n'
                        f'  预期: {expected_dimension}\n'
                        f'  建议: 将 EMBEDDING_DIMENSION 设置为 {expected_dimension}\n'
                    )
                )
        else:
            self.stdout.write(
                self.style.WARNING(
                    f'⚠ 模型 {model_name} 不在预设映射表中，无法自动验证\n'
                    f'  请确保 EMBEDDING_DIMENSION 设置正确\n'
                )
            )

        # 显示支持的模型列表
        self.stdout.write('='*50)
        self.stdout.write('支持的模型:')
        self.stdout.write('='*50 + '\n')

        for name, dim in dimensions_map.items():
            self.stdout.write(f'{name:50s} {dim:>4}维')

        self.stdout.write()
        self.stdout.write('提示: 更换模型后请运行:')
        self.stdout.write('  python manage.py rebuild_embeddings --force\n')
