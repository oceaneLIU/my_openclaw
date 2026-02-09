# My OpenClaw - 任务传输助手

基于微信服务号的 AI 任务助手系统，让用户通过微信消息触发 AI 完成各种任务。

## 功能特性

- **智能对话**：基于大语言模型的智能对话能力
- **PDF 处理**：支持 PDF 拆分、合并、提取页面
- **文案生成**：个性化祝福语、拜年短信生成
- **聊天分析**：分析聊天记录，生成回复建议
- **多模型支持**：支持 MiniMax、OpenAI、Claude 等多个 LLM

## 技术栈

- **后端框架**：FastAPI
- **任务队列**：Celery + Redis
- **数据库**：MySQL 8.0
- **缓存**：Redis
- **部署**：Docker + Docker Compose

## 快速开始

### 1. 环境准备

```bash
# 克隆项目
git clone <your-repo-url>
cd my_openclaw

# 复制环境变量文件
cp .env.example .env

# 编辑 .env 文件，填入你的配置
vim .env
```

### 2. 配置说明

编辑 `.env` 文件，配置以下关键项：

```ini
# 微信公众号配置（从微信公众平台获取）
WECHAT_APP_ID=your_app_id
WECHAT_APP_SECRET=your_app_secret
WECHAT_TOKEN=your_token
WECHAT_ENCODING_AES_KEY=your_aes_key

# LLM API 配置（至少配置一个）
MINIMAX_GROUP_ID=your_group_id
MINIMAX_API_KEY=your_api_key

# 或者使用 OpenAI
OPENAI_API_KEY=your_openai_key

# 数据库配置
MYSQL_PASSWORD=your_password
```

### 3. 启动服务

```bash
# 使用 Docker Compose 启动
docker-compose up -d

# 查看日志
docker-compose logs -f web

# 停止服务
docker-compose down
```

### 4. 配置微信公众号

1. 登录 [微信公众平台](https://mp.weixin.qq.com/)
2. 进入「设置与开发」->「基本配置」
3. 配置服务器：
   - URL: `https://your-domain.com/wechat/callback`
   - Token: 与 `.env` 中的 `WECHAT_TOKEN` 一致
   - EncodingAESKey: 与 `.env` 中的 `WECHAT_ENCODING_AES_KEY` 一致
   - 消息加解密方式: 安全模式

## 项目结构

```
my_openclaw/
├── app/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── wechat/              # 微信相关
│   │   ├── handler.py       # 消息处理
│   │   ├── crypto.py        # 加解密
│   │   └── api.py           # 微信 API
│   ├── tasks/               # Celery 任务
│   │   ├── celery_app.py    # Celery 配置
│   │   ├── chat_task.py     # 聊天任务
│   │   └── file_task.py     # 文件任务
│   ├── llm/                 # LLM 路由层
│   │   ├── router.py        # 多模型路由
│   │   ├── minimax.py       # MiniMax 客户端
│   │   ├── openai_client.py # OpenAI 客户端
│   │   └── claude_client.py # Claude 客户端
│   ├── tools/               # 工具模块
│   │   ├── pdf_splitter.py  # PDF 处理
│   │   ├── chat_analyzer.py # 聊天分析
│   │   └── text_generator.py # 文案生成
│   ├── models/              # 数据模型
│   └── db/                  # 数据库
├── scripts/
│   └── init_db.sql          # 数据库初始化
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

## 使用示例

### 智能对话
直接发送文字消息，AI 会智能回复。

### 生成祝福语
发送：「帮我给张总写一条拜年短信」

### PDF 拆分
1. 发送 PDF 文件
2. 发送：「拆成3份」

### 聊天分析
发送聊天记录截图，选择分析选项。

## API 文档

启动服务后访问：
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## 开发指南

### 本地开发

```bash
# 安装依赖
pip install -r requirements.txt

# 启动 Redis 和 MySQL（使用 Docker）
docker-compose up -d redis mysql

# 启动 FastAPI
uvicorn app.main:app --reload --port 8000

# 启动 Celery Worker
celery -A app.tasks.celery_app worker --loglevel=info
```

### 添加新的 LLM 提供商

1. 在 `app/llm/` 下创建新的客户端文件
2. 继承 `BaseLLMClient` 类
3. 在 `app/llm/router.py` 中注册

### 添加新的工具

1. 在 `app/tools/` 下创建新的工具文件
2. 在 `app/tasks/` 中添加对应的 Celery 任务

## 部署

### 生产环境部署

1. 配置域名 SSL 证书
2. 修改 `nginx.conf` 中的域名
3. 启动生产环境：

```bash
docker-compose --profile production up -d
```

### 云服务器推荐配置

- CPU: 2核
- 内存: 4GB
- 存储: 40GB SSD
- 带宽: 5Mbps

## 常见问题

### Q: 微信消息收不到？
A: 检查服务器配置是否正确，确保 URL 可访问且 Token 匹配。

### Q: LLM 调用失败？
A: 检查 API Key 是否正确，网络是否可访问 LLM API。

### Q: PDF 处理失败？
A: 确保文件格式正确，文件大小不超过微信限制。

## License

MIT License
