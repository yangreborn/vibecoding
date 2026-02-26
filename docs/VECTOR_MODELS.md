# 向量模型选择指南

## 维度与性能权衡

### 维度对比表

| 维度 | 精度 | 速度 | 存储 | 内存 | 推荐场景 |
|-----|------|------|------|------|---------|
| 384 | ⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | ⭐⭐⭐⭐⭐ | <10万条，资源受限 |
| 768 | ⭐⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | ⭐⭐⭐ | 10-100万条，推荐 |
| 1024 | ⭐⭐⭐⭐⭐ | ⭐⭐ | ⭐⭐ | ⭐⭐ | >100万条，高精度 |

### 存储空间估算

假设存储10万条向量：

| 维度 | 单条向量大小 | 总大小（压缩后） |
|-----|------------|--------------|
| 384 | ~1.5 KB | ~150 MB |
| 768 | ~3 KB | ~300 MB |
| 1024 | ~4 KB | ~400 MB |

### 检索速度对比

在同一硬件环境下，检索1万条数据：

| 维度 | 平均检索时间 | 相对倍数 |
|-----|------------|---------|
| 384 | ~2ms | 1.0x |
| 768 | ~4ms | 2.0x |
| 1024 | ~6ms | 3.0x |

---

## 推荐模型

### 1. m3e-base（⭐ 强烈推荐）

```env
EMBEDDING_MODEL=moka-ai/m3e-base
EMBEDDING_DIMENSION=768
```

**优点：**
- 中文领域顶尖精度（MTEB中文榜排名前列）
- 模型大小适中（~450MB）
- 适合中文客服场景

**缺点：**
- 首次下载较慢

**适用：** 生产环境、中文知识库

---

### 2. text2vec-base-chinese

```env
EMBEDDING_MODEL=shibing624/text2vec-base-chinese
EMBEDDING_DIMENSION=768
```

**优点：**
- 中文专用训练
- 模型稍小（~410MB）
- 社区活跃

**适用：** 纯中文场景

---

### 3. bge-large-zh-v1.5

```env
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5
EMBEDDING_DIMENSION=1024
```

**优点：**
- 精度最高
- 支持长文本（512 token）
- 支持微调

**缺点：**
- 模型大（~1.3GB）
- 计算慢

**适用：** 大规模、对精度要求极高的场景

---

### 4. MiniLM-L12（轻量级）

```env
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2
EMBEDDING_DIMENSION=384
```

**优点：**
- 模型最小（~120MB）
- 速度快
- 支持多语言

**缺点：**
- 中文语义理解较弱

**适用：** 快速原型、资源受限环境

---

## 如何更换模型

### 1. 修改配置

编辑 `.env` 文件：

```env
EMBEDDING_MODEL=moka-ai/m3e-base
EMBEDDING_DIMENSION=768
```

### 2. 重建数据库（重要！）

```powershell
# 删除现有迁移
del knowledge\migrations\00*.py

# 重新生成迁移
python manage.py makemigrations
python manage.py migrate

# 重建所有向量
python manage.py rebuild_embeddings --force
```

### 3. 重启服务

```powershell
# 停止Django
Ctrl+C

# 重新启动
python manage.py runserver 0.0.0.0:8000
```

---

## 测试不同模型的效果

### 1. 创建测试脚本

创建 `test_embeddings.py`:

```python
from knowledge.services import EmbeddingService
from django.conf import settings

service = EmbeddingService()

# 测试查询
queries = [
    "我想退款",
    "怎么发货",
    "产品多少钱",
]

print(f"当前模型: {settings.EMBEDDING_MODEL}")
print(f"维度: {settings.EMBEDDING_DIMENSION}\n")

for query in queries:
    embedding = service.generate_embedding(query)
    print(f"查询: {query}")
    print(f"向量前5维: {embedding[:5]}\n")
```

### 2. 运行测试

```powershell
python test_embeddings.py
```

---

## 常见问题

### Q1: 为什么我换了模型后报错 "维度不匹配"？

A: pgvector 的列维度是固定的，更换维度不同的模型需要重建数据库：

```powershell
python manage.py makemigrations
python manage.py migrate
python manage.py rebuild_embeddings --force
```

### Q2: 384维度真的够用吗？

A: 取决于你的场景：
- <1万条：够用
- 1-10万：够用
- 10万以上：建议768

### Q3: 768维度的性能影响大吗？

A: 相比384维度：
- 检索时间约2倍
- 存储空间约2倍
- 但语义精度明显提升

对于大多数客服场景，这个 trade-off 是值得的。

### Q4: 能否在运行时切换模型？

A: 不建议，因为：
- pgvector 列维度固定
- 不同模型生成的向量不能直接比较
- 需要重新生成所有向量

正确做法：
1. 新建一个环境
2. 在新环境测试新模型
3. 确认效果后，在原环境更换并重建

---

## 推荐配置

### 开发环境（数据量小）
```env
EMBEDDING_MODEL=paraphrase-multilingual-MiniLM-L12-v2
EMBEDDING_DIMENSION=384
```

### 生产环境（推荐）
```env
EMBEDDING_MODEL=moka-ai/m3e-base
EMBEDDING_DIMENSION=768
```

### 企业级/大规模
```env
EMBEDDING_MODEL=BAAI/bge-large-zh-v1.5
EMBEDDING_DIMENSION=1024
```
