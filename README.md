# 本地知识库存储系统

基于 Django 5 + pgvector 的本地知识库存储系统，支持多AI服务接入（阿里云百炼、FastGPT、腾讯云）。

## 功能特性

- ✅ 多种数据来源：文档、微信对话、语音记录、手动添加
- ✅ 向量存储与语义检索
- ✅ 原始数据持久化
- ✅ 支持增删改查操作
- ✅ AI服务同步（可扩展）
- ✅ API接口完整（OpenAPI文档）
- ✅ Celery异步任务处理

## 技术栈

| 组件 | 技术选型 |
|-----|---------|
| 后端框架 | Django 5 |
| API框架 | Django REST Framework |
| 数据库 | PostgreSQL 16 + pgvector |
| 缓存/队列 | Redis 7 |
| 任务队列 | Celery |
| 向量模型 | sentence-transformers |
| API文档 | drf-spectacular |

## 项目结构

```
knowledge_base/
├── config/              # Django配置
│   ├── settings.py
│   ├── urls.py
│   ├── celery.py
│   └── ...
├── knowledge/           # 知识库应用
│   ├── models.py        # 数据模型
│   ├── views.py        # API视图
│   ├── serializers.py  # 序列化器
│   ├── services.py     # 业务服务
│   └── ...
├── manage.py
├── requirements.txt
└── docker-compose.yml
```

## 快速开始

### Windows 用户（推荐）

详细文档请参考 [WINDOWS_SETUP.md](WINDOWS_SETUP.md)

**假设你已有容器：**
- PostgreSQL: `my-pgvector` (端口 5433)
- Redis: (端口 6380)

**启动步骤：**

```powershell
# 1. 复制环境变量并编辑
copy .env.example .env
# 用记事本打开 .env，设置 SECRET_KEY 和 ALLOWED_HOSTS

# 2. 生成 SECRET_KEY
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# 复制到 .env 的 SECRET_KEY=

# 3. 创建虚拟环境并安装依赖
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt

# 4. 创建数据库（如果你的my-pgvector容器里还没有）
docker exec -it my-pgvector psql -U postgres -c "CREATE DATABASE knowledge_base;"

# 5. 数据库迁移
python manage.py makemigrations
python manage.py migrate

# 6. 创建超级用户
python manage.py createsuperuser

# 7. 启动Django（0.0.0.0允许局域网访问）
python manage.py runserver 0.0.0.0:8000

# 8. 启动Celery（新终端）
venv\Scripts\activate
celery -A config worker -l info
```

### Linux/Mac 本地开发

类似Windows，只需确保 `DB_PORT` 和 `REDIS_PORT` 配置正确：

```bash
# 安装依赖
pip install -r requirements.txt

# 配置环境变量
cp .env.example .env
# 根据你的容器配置修改端口

# 数据库迁移
python manage.py makemigrations
python manage.py migrate

# 启动服务
python manage.py runserver 0.0.0.0:8000
```
cp .env.example .env
# 编辑 .env 文件

# 启动 PostgreSQL 和 Redis
docker-compose up -d postgres redis

# 数据库迁移
python manage.py makemigrations
python manage.py migrate

# 启动开发服务器
python manage.py runserver 0.0.0.0:8000

# 启动 Celery（新终端）
celery -A config worker -l info
celery -A config beat -l info
```

### 🔐 关于 SECRET_KEY

**SECRET_KEY** 是 Django 用于加密签名的安全密钥：

- 用于会话加密、CSRF保护、密码重置token等
- 生产环境必须保密，不能泄露
- 生成方法：`python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"`

## API 接口

启动服务后访问：
- API文档: http://localhost:8000/api/docs/
- Redoc文档: http://localhost:8000/api/redoc/
- Admin后台: http://localhost:8000/admin/

### 🌐 局域网访问配置

需要同局域网同事访问时：

1. **查看你的IP地址**：
   ```powershell
   ipconfig
   # 找到 IPv4 地址，如：192.168.1.100
   ```

2. **在 .env 中配置**：
   ```env
   # 方式1：允许所有（简单，开发环境）
   ALLOWED_HOSTS=*

   # 方式2：指定IP（更安全）
   ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.100
   ```

3. **使用 0.0.0.0 启动Django**：
   ```powershell
   python manage.py runserver 0.0.0.0:8000
   ```

4. **同事访问**：`http://192.168.1.100:8000/api/docs/`

5. **Windows防火墙开放8000端口**（管理员PowerShell）：
   ```powershell
   New-NetFirewallRule -DisplayName "Django" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
   ```

**⚠️ 局域网访问关键点**：
- `ALLOWED_HOSTS` 必须包含访问IP或使用 `*`
- Django 必须监听 `0.0.0.0`（不是 `127.0.0.1`）
- 确保防火墙允许对应端口

### 主要接口

| 方法 | 路径 | 说明 |
|-----|------|------|
| POST | /api/knowledge/items/ | 创建知识条目 |
| GET | /api/knowledge/items/ | 列表查询 |
| GET | /api/knowledge/items/{id}/ | 获取详情 |
| PUT | /api/knowledge/items/{id}/ | 更新条目 |
| DELETE | /api/knowledge/items/{id}/ | 删除条目 |
| POST | /api/knowledge/items/search/ | 向量搜索 |
| POST | /api/knowledge/items/{id}/regenerate-embedding/ | 重新生成向量 |
| POST | /api/knowledge/items/{id}/sync-to-ai/ | 同步到AI服务 |

## 向量模型配置

### 推荐配置（默认768维）

系统默认使用 **m3e-base** 模型（768维），适合中文客服场景。

```env
EMBEDDING_MODEL=moka-ai/m3e-base
EMBEDDING_DIMENSION=768
```

### 维度选择建议

| 数据量 | 推荐维度 | 说明 |
|--------|---------|------|
| < 10万条 | 384 | 资源受限，快速原型 |
| 10-100万条 | 768 | ⭐ 推荐，平衡精度与性能 |
| > 100万条 | 1024 | 企业级，最高精度 |

### 验证配置

```powershell
# 验证当前配置是否正确
python manage.py validate_embedding_config

# 重建所有向量（更换模型后使用）
python manage.py rebuild_embeddings --force
```

详细说明请参考 [docs/VECTOR_MODELS.md](docs/VECTOR_MODELS.md)

## 数据模型

### KnowledgeItem（知识库条目）

| 字段 | 类型 | 说明 |
|-----|------|------|
| id | BigInt | 主键 |
| title | String | 标题 |
| content | Text | 内容（必填） |
| summary | Text | 摘要 |
| source_type | String | 来源类型 |
| source_id | String | 来源ID |
| metadata | JSON | 元数据 |
| status | String | 状态 |
| embedding | Vector | 向量嵌入 |

### 来源关联表

- **DocumentSource**: 文档来源
- **WechatConversation**: 微信对话
- **VoiceRecord**: 语音记录

## 向量检索

系统支持三种检索方式：

### 1. 纯向量检索
基于语义相似度，适合理解用户意图。

### 2. 关键词检索
传统全文搜索，适合精确匹配专业术语。

### 3. 混合检索
结合向量与关键词，准确度最高。

## AI服务接入

支持的AI服务（需配置）：

1. **阿里云百炼**
2. **FastGPT**
3. **腾讯云**

配置方法：在 `.env` 文件中填入对应的API密钥。

## 开发计划

- [ ] 文档解析（PDF、Word、Excel）
- [ ] 微信对话导入工具
- [ ] 语音转录集成
- [ ] AI服务完整实现
- [ ] 前端界面（Vue.js）
- [ ] 权限控制
- [ ] 数据导出

## 许可证

MIT
