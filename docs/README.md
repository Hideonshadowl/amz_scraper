# Yuwen Scraper

专业的Amazon商品和评论爬取系统，支持多国站点和分布式任务处理。

## 项目概述

Yuwen Scraper是一个功能强大的Amazon数据爬取和分析系统，提供以下核心功能：

- 🌍 **多国Amazon站点爬取**: 支持US、UK、DE、FR、IT、ES等多个国家
- 📦 **商品信息爬取**: ASIN商品详情、价格、库存等信息
- ⭐ **评论爬取与分析**: 用户评论数据收集和智能分析
- 🔍 **搜索结果爬取**: Amazon搜索页面数据抓取
- 📊 **BSR排名数据**: Best Sellers Rank数据监控
- ⚡ **分布式任务处理**: RabbitMQ消息队列支持
- 🔄 **智能代理管理**: 自动IP轮换和反检测
- 💾 **数据备份存储**: 本地和云端HTML备份

## 项目结构

```
yuwen-scrawler/
├── config/              # 📁 配置文件目录
│   ├── server_config.json         # 主配置文件
│   ├── server_config.example.json # 配置文件模板
│   ├── local_tasks.json          # 本地任务配置
│   └── recrawl_config.json       # 重爬配置
├── data/                # 📁 数据存储目录
│   ├── backup/         # HTML备份文件
│   ├── logs/           # 系统日志
│   └── login_states/   # 登录状态存储
├── docs/                # 📁 项目文档
├── scripts/             # 📁 部署和维护脚本
├── requirements/        # 📁 依赖文件
├── tests/              # 📁 测试文件
├── controller/         # 📁 API控制器层
├── service/            # 📁 业务服务层
├── utils/              # 📁 工具类库
├── workers/            # 📁 任务工作进程
├── tools/              # 📁 外部工具和脚本
├── app.py              # FastAPI主应用
└── main.py             # 命令行入口
```

## 快速开始

### 1. 环境要求

- Python 3.8+
- Google Chrome浏览器
- MySQL数据库 (可选)
- RabbitMQ (分布式部署时需要)

### 2. 安装依赖

```bash
# 安装Python依赖
pip install -r requirements/requirements.txt

# Windows用户使用
pip install -r requirements/requirements_win.txt
```

### 3. 配置设置

```bash
# 复制配置文件模板
cp config/server_config.example.json config/server_config.json

# 编辑配置文件，设置你的Amazon账号和代理信息
nano config/server_config.json
```

### 4. 运行应用

```bash
# 方式一：直接运行FastAPI应用
python app.py

# 方式二：使用命令行工具
python main.py --mode setup    # 初始化环境
python main.py --mode test     # 测试爬取功能

# 方式三：使用uvicorn运行
uvicorn app:app --host 0.0.0.0 --port 5001
```

### 5. 验证安装

访问 `http://localhost:5001/docs` 查看API文档，或调用健康检查接口：

```bash
curl http://localhost:5001/status/health
```

## 核心功能

### Amazon商品爬取

```bash
# API调用示例
curl -X POST "http://localhost:5001/api/scrape_listing" \
  -H "Content-Type: application/json" \
  -d '{
    "asin": "B08N5WRWNW",
    "country": "US"
  }'
```

### 评论分析

```bash
# 添加评论分析任务
curl -X POST "http://localhost:5001/api/add_full_task" \
  -H "Content-Type: application/json" \
  -d '{
    "asin": "B08N5WRWNW",
    "country": "US",
    "max_reviews": 100
  }'
```

### 多账号登录管理

```bash
# 打开Amazon登录页面
curl -X POST "http://localhost:5001/api/open_amazon_login" \
  -H "Content-Type: application/json" \
  -d '{
    "country": "US",
    "account_name": "account_1"
  }'
```

## 配置说明

### 主要配置项

```json
{
  "SERVER_ROLES": ["SCRAPE_SERVER", "REVIEW_SUMMARY_SERVER"],
  "default_country": "US",
  "amazon_accounts": {
    "account_1": {
      "enabled": true,
      "login": {
        "email": "your-email@example.com",
        "password": "your-password"
      },
      "country_profiles": {
        "US": "/path/to/chrome/profile/us"
      }
    }
  }
}
```

### 代理配置

```json
{
  "proxies": {
    "proxy_name": {
      "host": "proxy.example.com",
      "port": 8080,
      "username": "user",
      "password": "pass"
    }
  }
}
```

## 部署指南

### 本地开发

```bash
# 开发模式运行
python app.py
```

### 生产环境

```bash
# 使用部署脚本
./scripts/deploy.sh

# 或手动部署
uvicorn app:app --host 0.0.0.0 --port 5001 --workers 4
```

### Docker部署

```bash
# 构建镜像
docker build -t yuwen-scraper .

# 运行容器
docker-compose up -d
```

## API文档

启动应用后，访问以下地址查看完整的API文档：

- **Swagger UI**: `http://localhost:5001/docs`
- **ReDoc**: `http://localhost:5001/redoc`

### 主要API端点

| 端点 | 方法 | 描述 |
|------|------|------|
| `/api/scrape_listing` | POST | 爬取Amazon商品信息 |
| `/api/add_full_task` | POST | 添加完整分析任务 |
| `/api/open_amazon_login` | POST | 打开Amazon登录页面 |
| `/status/health` | GET | 健康检查 |
| `/status/workers` | GET | 工作进程状态 |
| `/status/system` | GET | 系统状态 |

## 监控与管理

### 系统监控

```bash
# 查看系统状态
curl http://localhost:5001/status/system

# 查看工作进程状态
curl http://localhost:5001/status/workers

# 查看任务队列状态
curl http://localhost:5001/api/tasks/queue
```

### 日志查看

```bash
# 查看应用日志
tail -f data/logs/app.log

# 查看错误日志
grep ERROR data/logs/app.log
```

## 故障排除

### 常见问题

1. **Chrome驱动问题**
   ```bash
   # 检查Chrome是否正确安装
   python tests/test_chrome_driver.py
   ```

2. **代理连接问题**
   ```bash
   # 测试代理连接
   python tests/test_proxy_system.py
   ```

3. **配置文件错误**
   ```bash
   # 验证配置文件
   python -c "import json; json.load(open('config/server_config.json'))"
   ```

### 重启服务

```bash
# 重启RabbitMQ工作进程
curl -X POST http://localhost:5001/api/workers/rabbitmq/restart
```

## 服务架构详解

### 核心服务模块 (service/)

#### 1. Amazon ASIN服务 (`amazon_asin_service.py`)
- **功能**: 爬取Amazon商品详情页面信息
- **核心方法**:
  - `scrape_asin()`: 单个ASIN商品信息爬取
  - `scrape_asin_async()`: 异步ASIN爬取
  - `scrape_multiple_asins()`: 批量ASIN爬取
- **数据提取**: 商品标题、价格、库存、图片、描述、变体等
- **特性**: 支持多国站点、反检测机制、HTML备份

#### 2. BSR排名服务 (`amazon_bsr_service.py`)
- **功能**: 爬取Amazon Best Sellers Rank排名数据
- **核心方法**:
  - `scrape_bsr_category()`: 按分类爬取BSR排名
  - `extract_bsr_products()`: 提取排名商品信息
- **数据提取**: 排名位置、商品ASIN、销量趋势、类目信息
- **特性**: 支持多级分类、实时排名监控

#### 3. 搜索服务 (`amazon_search_service.py`)
- **功能**: 爬取Amazon搜索结果页面
- **核心方法**:
  - `search_amazon_products()`: 关键词搜索爬取
  - `extract_product_details()`: 搜索结果数据提取
- **数据提取**: 搜索排名、商品列表、价格信息、评分等
- **特性**: 支持多页爬取、过滤器应用、排序方式

#### 4. 评论分析服务 (`review_analysis/scrape_reviews_service.py`)
- **功能**: 商品评论数据爬取和分析
- **核心方法**:
  - `scrape_reviews_only()`: 纯评论数据爬取
  - `scrape_review_page_summary()`: 评论页面汇总分析
- **数据提取**: 评论内容、评分、用户信息、有用性投票
- **特性**: 多页评论爬取、情感分析、评论统计

#### 5. 任务注册中心 (`task_registry.py`)
- **功能**: 统一任务类型管理和调度
- **核心方法**:
  - `register_function()`: 注册新任务类型
  - `execute_task()`: 执行指定任务
  - `get_available_tasks()`: 获取可用任务列表
- **支持的任务类型**:
  - ASIN信息爬取任务
  - 评论分析任务
  - 搜索爬取任务
  - BSR排名任务
  - 批量处理任务

## 开发指南

### 项目架构

- **controller/**: FastAPI路由和请求处理
- **service/**: 核心业务逻辑
  - `amazon_asin_service.py`: Amazon商品ASIN信息爬取服务，处理商品详情页面数据提取
  - `amazon_bsr_service.py`: Amazon Best Sellers Rank (BSR) 排名数据爬取服务
  - `amazon_search_service.py`: Amazon搜索结果页面爬取服务，处理关键词搜索数据
  - `review_analysis/scrape_reviews_service.py`: 商品评论爬取和分析服务，支持评论数据提取和汇总
  - `task_registry.py`: 任务注册中心，统一管理和调度各种爬取任务类型
- **utils/**: 通用工具类
- **workers/**: 后台任务处理
- **tests/**: 单元测试和集成测试

### 添加新功能

1. 在`service/`中实现业务逻辑
2. 在`controller/`中添加API端点
3. 在`tests/`中编写测试用例
4. 更新相关文档

### 测试

```bash
# 运行所有测试
python -m pytest tests/

# 运行特定测试
python tests/test_webdriver_utils.py
```

## 技术栈

- **后端框架**: FastAPI
- **异步服务器**: Uvicorn
- **Web爬取**: Selenium + undetected-chromedriver
- **数据处理**: Pandas, BeautifulSoup
- **消息队列**: RabbitMQ (pika)
- **数据库**: MySQL (可选)
- **缓存**: Redis (可选)
- **容器化**: Docker

## 许可证

本项目为私有项目，仅供内部使用。

## 联系方式

如有问题或建议，请联系开发团队。

---

**快速链接**
- [部署指南](./DEPLOYMENT_SUMMARY.md)
- [Windows部署](./WINDOWS_DEPLOYMENT_GUIDE.md)
- [API迁移说明](./FASTAPI_MIGRATION.md)
- [故障排除](./WEBDRIVER_TIMEOUT_ROOT_CAUSE_FIX.md)