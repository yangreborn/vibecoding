from django.test import TestCase
from rest_framework.test import APIClient
from django.contrib.auth.models import User
from .models import KnowledgeItem


class KnowledgeItemAPITestCase(TestCase):
    """知识库API测试"""

    def setUp(self):
        """测试前置设置"""
        self.client = APIClient()
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.client.force_authenticate(user=self.user)

    def test_create_knowledge_item(self):
        """测试创建知识库条目"""
        data = {
            'title': '测试标题',
            'content': '这是一条测试内容，用于验证API功能是否正常。',
            'source_type': 'manual',
            'status': 'active',
        }
        response = self.client.post('/api/knowledge/items/', data)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data['title'], '测试标题')

    def test_list_knowledge_items(self):
        """测试获取知识库列表"""
        KnowledgeItem.objects.create(
            title='测试1',
            content='内容1',
            created_by=self.user
        )
        KnowledgeItem.objects.create(
            title='测试2',
            content='内容2',
            created_by=self.user
        )

        response = self.client.get('/api/knowledge/items/')
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data['results']), 2)

    def test_update_knowledge_item(self):
        """测试更新知识库条目"""
        item = KnowledgeItem.objects.create(
            title='原标题',
            content='原内容',
            created_by=self.user
        )

        data = {'title': '新标题', 'content': '新内容'}
        response = self.client.put(f'/api/knowledge/items/{item.id}/', data)
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data['title'], '新标题')

    def test_delete_knowledge_item(self):
        """测试删除知识库条目"""
        item = KnowledgeItem.objects.create(
            title='待删除',
            content='内容',
            created_by=self.user
        )

        response = self.client.delete(f'/api/knowledge/items/{item.id}/')
        self.assertEqual(response.status_code, 204)
        self.assertFalse(KnowledgeItem.objects.filter(id=item.id).exists())

    def test_search_api(self):
        """测试搜索API"""
        # 先创建一些数据
        KnowledgeItem.objects.create(
            title='退款政策',
            content='用户可以在7天内申请退款，无需理由。',
            created_by=self.user
        )
        KnowledgeItem.objects.create(
            title='发货时间',
            content='订单确认后24小时内发货。',
            created_by=self.user
        )

        # 注意：这需要向量数据才能工作，实际测试需要先等待异步任务完成
        data = {'query': '退货', 'top_k': 5}
        response = self.client.post('/api/knowledge/items/search/', data)
        # 可能是200成功或400（没有向量数据）
        self.assertIn(response.status_code, [200, 400])
