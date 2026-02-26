# Windows 本地开发指南

## 环境要求

- Windows 10/11
- Docker Desktop
- Python 3.11+
- Git

## 你的环境配置

假设你已经有以下容器运行：

| 组件 | 容器名称 | 端口映射 | 宿主机访问地址 |
|-----|---------|----------|-------------|
| Redis | (你的容器) | 6380:6379 | `localhost:6380` |
| PostgreSQL | my-pgvector | 5433:5433 | `localhost:5433` |

部署架构：

```
┌─────────────────────────────────────────────────────┐
│                    Windows宿主机                      │
│                                                     │
│  Django (0.0.0.0:8000) ──访问──→ localhost:5433   │  │ PostgreSQL
│  Celery Worker           ──访问──→ localhost:6380   │  │ Redis
│                                                     │
└────────────────────┬────────────────────────────────┘
                     │
                     │ Docker网络
                     ▼
         ┌──────────────────────┐
         │   Docker Desktop     │
         │                    │
         │  my-pgvector        │  ← 你的已有容器
         │  端口: 5433        │
         │                    │
         │  Redis              │  ← 你的已有容器
         │  端口: 6380        │
         └──────────────────────┘
```

## 快速启动步骤

### 1. 复制环境变量

```powershell
copy .env.example .env
```

### 2. 配置 .env 文件

用记事本打开 `.env`，确保以下配置正确：

```env
# Django配置
SECRET_KEY=django-insecure-xxx  # 需要生成，见下方
DEBUG=True
ALLOWED_HOSTS=localhost,127.0.0.1,*

# PostgreSQL配置（重要！端口是5433）
DB_NAME=knowledge_base
DB_USER=postgres
DB_PASSWORD=postgres
DB_HOST=localhost
DB_PORT=5433

# Redis配置（重要！端口是6380）
REDIS_URL=redis://localhost:6380/0
CELERY_BROKER_URL=redis://localhost:6380/1
CELERY_RESULT_BACKEND=redis://localhost:6380/2

# 向量模型（默认768维，可直接用）
EMBEDDING_MODEL=moka-ai/m3e-base
EMBEDDING_DIMENSION=768
```

### 3. 生成 SECRET_KEY

```powershell
# 生成随机密钥，复制输出结果到 .env 的 SECRET_KEY=
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

### 4. 创建虚拟环境

```powershell
python -m venv venv
venv\Scripts\activate
```

### 5. 安装依赖

```powershell
pip install -r requirements.txt
```

### 6. 检查容器状态

```powershell
# 检查PostgreSQL容器
docker ps | findstr my-pgvector

# 检查Redis容器
docker ps | findstr redis

# 应该看到两个容器都是 Up 状态
```

如果容器没运行，启动它们：
```powershell
# 启动你的PostgreSQL（根据你的实际命令）
docker start my-pgvector

# 启动你的Redis（根据你的实际命令）
docker start <你的redis容器名>
```

### 7. 创建数据库

```powershell
# 进入PostgreSQL创建数据库
docker exec -it my-pgvector psql -U postgres

# 在psql中执行：
CREATE DATABASE knowledge_base;

# 安装pgvector扩展（重要！）
CREATE EXTENSION vector;

# 验证扩展已安装
\dx vector
\q
```

如果扩展已存在，会提示已安装，可以忽略。

### 8. 数据库迁移

```powershell
python manage.py makemigrations
python manage.py migrate
```

### 9. 创建超级用户

```powershell
python manage.py createsuperuser
```

### 10. 启动Django

```powershell
python manage.py runserver 0.0.0.0:8000
```

### 11. 启动Celery（新开终端）

```powershell
# 激活虚拟环境
venv\Scripts\activate

# 启动Celery Worker
celery -A config worker -l info
```

---

## 🔍 验证连接

### 验证PostgreSQL

```powershell
docker exec -it my-pgvector psql -U postgres -d knowledge_base
# 进入后输入 \q 退出
```

### 验证Redis

```powershell
redis-cli -p 6380 ping
# 应返回 PONG
```

### 验证pgvector扩展

```powershell
docker exec -it my-pgvector psql -U postgres -d knowledge_base
# 输入：
\dx vector
# 应该看到 vector 扩展已安装
\q
```

如果没有安装pgvector扩展，执行：
```sql
CREATE EXTENSION vector;
```

---

## 🌐 局域网访问配置

### 查看你的IP地址

```powershell
ipconfig
# 找到 "IPv4 地址"，例如：192.168.1.100
```

### 配置ALLOWED_HOSTS

编辑 `.env`：
```env
# 方式1：允许所有（简单）
ALLOWED_HOSTS=*

# 方式2：指定IP（更安全）
ALLOWED_HOSTS=localhost,127.0.0.1,192.168.1.100
```

### 防火墙开放8000端口（管理员PowerShell）

```powershell
New-NetFirewallRule -DisplayName "Django" -Direction Inbound -LocalPort 8000 -Protocol TCP -Action Allow
```

### 同事访问

同事浏览器访问：`http://192.168.1.100:8000/`

---

## 📱 访问地址

启动成功后：

| 服务 | 本地访问 | 局域网访问 |
|-----|---------|-----------|
| API文档 | http://localhost:8000/api/docs/ | http://YOUR_IP:8000/api/docs/ |
| Admin后台 | http://localhost:8000/admin/ | http://YOUR_IP:8000/admin/ |

---

## 🛑 停止服务

```powershell
# 停止Django: Ctrl+C
# 停止Celery: Ctrl+C
```

你的PostgreSQL和Redis容器继续运行，下次启动Django即可。

---

## 🔧 常用命令

```powershell
# 激活虚拟环境
venv\Scripts\activate

# 运行Django
python manage.py runserver 0.0.0.0:8000

# 运行Celery
celery -A config worker -l info

# 数据库迁移
python manage.py makemigrations
python manage.py migrate

# 验证向量配置
python manage.py validate_embedding_config

# 重建向量（更换模型后）
python manage.py rebuild_embeddings --force

# 查看PostgreSQL日志
docker logs -f my-pgvector

# 测试PostgreSQL连接
docker exec -it my-pgvector psql -U postgres -d knowledge_base

# 测试Redis连接
redis-cli -p 6380 ping
```

---

## 🔧 常见问题

### 1. 数据库连接失败

**排查步骤：**

```powershell
# 方法1：运行自动排查脚本
.\test_connection.bat

# 方法2：手动检查
# 检查容器是否运行
docker ps | findstr my-pgvector

# 检查端口映射
docker inspect my-pgvector | findstr Ports

# 直接测试连接
docker exec -it my-pgvector psql -U postgres -c "SELECT version();"
```

**确认 `.env` 配置：**
```env
DB_HOST=localhost      # 必须是 localhost
DB_PORT=5433         # 必须是 5433
DB_NAME=knowledge_base
DB_USER=postgres
DB_PASSWORD=postgres
```

**如果容器没运行：**
```powershell
docker start my-pgvector
```

**如果数据库不存在：**
```powershell
docker exec -it my-pgvector psql -U postgres -c "CREATE DATABASE knowledge_base;"
```

### 2. Redis连接失败

检查 `.env` 中的端口配置是否为 `6380`：
```env
REDIS_URL=redis://localhost:6380/0
CELERY_BROKER_URL=redis://localhost:6380/1
```

### 3. 创建数据库时报错

确保 `my-pgvector` 容器正在运行：
```powershell
docker ps | findstr my-pgvector
```

### 4. 局域网无法访问

- 检查防火墙设置
- 确认 `ALLOWED_HOSTS` 配置正确
- 确认 Django 使用 `0.0.0.0:8000` 启动

### 5. pgvector扩展不存在

```powershell
# 进入PostgreSQL
docker exec -it my-pgvector psql -U postgres -d knowledge_base

# 安装扩展
CREATE EXTENSION vector;

# 验证
\dx vector
\q
```

### 6. Celery任务不执行

```powershell
# 检查Redis
redis-cli -p 6380 ping

# 检查Celery日志
# 应该看到 "celery@xxx ready"
```

### 7. psycopg2连接错误：server closed the connection unexpectedly

**错误信息：**
```
psycopg2.OperationalError: connection to server at "localhost" (::1), port 5433 failed: server closed the connection unexpectedly
```

**可能原因：**

1. **容器内部端口错误**
   - 你的容器端口映射可能是 `5433:5433`
   - 这意味着容器内部也是5433端口

2. **检查实际端口映射：**
   ```powershell
   docker inspect my-pgvector | findstr -A 10 Ports
   ```

3. **如果映射是 `5433:5433`，.env 应该是：**
   ```env
   DB_HOST=localhost
   DB_PORT=5433
   ```

4. **如果映射是 `5433:5432`，.env 应该是：**
   ```env
   DB_HOST=localhost
   DB_PORT=5433
   ```
   （这种情况下容器内部是5432，但宿主机访问5433）

5. **测试直接连接：**
   ```powershell
   # 从宿主机测试
   docker exec -it my-pgvector psql -U postgres -h localhost -p 5433 -d knowledge_base

   # 或先进入容器再连接
   docker exec -it my-pgvector bash
   psql -U postgres -d knowledge_base
   ```

# 检查Celery日志
# 应该看到 "celery@xxx ready"
```

---

## 配置总结

| 组件 | 运行位置 | 容器名 | 端口 | .env配置 |
|-----|---------|--------|------|---------|
| **PostgreSQL** | Docker | my-pgvector | 5433:5433 | `DB_HOST=localhost, DB_PORT=5433` |
| **Redis** | Docker | (你的) | 6380:6379 | `REDIS_URL=redis://localhost:6380/0` |
| **Django** | 宿主机 | - | 8000 | `runserver 0.0.0.0:8000` |
| **Celery** | 宿主机 | - | - | 同Django配置 |
