# Yuwen Scraper 项目结构说明

本文档详细说明了从 `aigc-assistant` 项目中分离出来的爬取功能模块的完整结构。

## 📁 项目目录结构

```
yuwen-scrawler/
├── 📄 main.py                           # 主程序入口文件
├── 📄 setup.sh                          # 项目安装和设置脚本
├── 📄 start_scraper.sh                  # 快速启动脚本（由setup.sh生成）
│
├── 📁 service/                          # 核心爬取服务层
│   ├── 📄 amazon_asin_service.py           # Amazon商品ASIN信息爬取服务
│   ├── 📄 amazon_search_service.py         # Amazon搜索结果爬取服务
│   ├── 📄 amazon_bsr_service.py            # Amazon畅销榜(BSR)爬取服务
│   ├── 📄 task_registry.py                 # 任务类型注册和分发管理
│   └── 📁 review_analysis/                 # 评论爬取相关服务
│       └── 📄 scrape_reviews_service.py       # 评论内容爬取服务
│       # ❌ 已移除: analyze_reviews_service.py (评论分析)
│       # ❌ 已移除: classify_count_service.py (评论分类统计)  
│       # ❌ 已移除: generate_asin_report_unit_service.py (报告生成)
│
├── 📁 utils/                           # 工具库和辅助功能
│   ├── 📄 webdriver_utils.py              # WebDriver管理和配置
│   ├── 📄 proxy_utils.py                  # 代理IP管理和轮换
│   ├── 📄 throttle_utils.py               # 访问频率控制和延迟
│   ├── 📄 html_backup_utils.py            # HTML页面备份和存储
│   ├── 📄 screenshot_utils.py             # 页面截图功能
│   ├── 📄 logging_utils.py                # 日志管理和配置
│   ├── 📄 notification_utils.py           # 通知服务(飞书等)
│   ├── 📄 rabbitmq_utils.py               # RabbitMQ消息队列工具
│   ├── 📄 task_queue.py                   # 本地任务队列管理
│   ├── 📄 local_task_queue.py             # 本地任务队列实现
│   ├── 📁 db/                              # 数据库相关工具
│   │   └── 📄 db_utils.py                    # 数据库连接和操作
│   └── 📁 data/                            # 数据处理工具
│       ├── 📄 data_utils.py                  # 通用数据处理
│       ├── 📄 category_handler.py           # 商品分类处理
│       └── 📄 similarity_utils.py           # 文本相似度计算
│
├── 📁 workers/                         # 分布式工作进程
│   ├── 📄 rabbitmq_task_worker.py         # RabbitMQ任务处理工作器
│   └── 📄 review_task_worker.py           # 评论任务专用工作器
│
├── 📁 tools/                           # 辅助工具和脚本
│   ├── 📄 recrawl_amazon_listings.py      # 重新爬取Amazon商品工具
│   ├── 📁 country/, csv/, result/          # 各国数据和结果文件
│   # ❌ 已移除: finance_report.py (财务报告生成)
│   # ❌ 已移除: finance_report_gpt.py (GPT辅助财务报告)
│
├── 📁 controller/                      # 控制器层
│   └── 📄 tools_controller.py             # 工具接口控制器
│
├── 📁 test/                            # 测试文件
│   ├── 📄 test_amazon_login.py            # Amazon登录测试
│   ├── 📄 test_chrome_driver.py           # Chrome驱动测试
│   ├── 📄 test_proxy_system.py            # 代理系统测试
│   ├── 📄 test_review_scraping.py         # 评论爬取测试
│   ├── 📄 test_scraper_health.py          # 爬取器健康检查测试
│   └── 📄 test_webdriver_utils.py         # WebDriver工具测试
│
├── 📁 logs/                            # 日志文件目录(运行时生成)
├── 📁 backup/                          # HTML备份目录(运行时生成)
│   ├── 📁 asin/                           # ASIN页面备份
│   ├── 📁 search/                         # 搜索页面备份
│   └── 📁 bsr/                            # BSR页面备份
│
├── 📁 venv/                            # Python虚拟环境(setup.sh生成)
├── 📁 __pycache__/                     # Python缓存文件
│
├── 📄 standalone_worker.py             # 独立工作进程
├── 📄 proxy_quick_start.py             # 代理快速配置工具
├── 📄 cleanup_chrome.py                # Chrome进程清理工具
│
├── 📄 server_config.json               # 主配置文件
├── 📄 server_config.docker.json        # Docker环境配置
├── 📄 server_config_proxy_example.json # 代理配置示例
├── 📄 recrawl_config.json              # 重新爬取配置
│
├── 📄 requirements.txt                 # 原始项目依赖文件
├── 📄 requirements_scraper.txt         # 爬取专用依赖文件
│
├── 📄 docker-compose.yml               # Docker Compose配置
├── 📄 Dockerfile                       # Docker镜像构建文件
│
├── 📄 README.md                        # 原始项目说明
├── 📄 README_SCRAPER.md                # 爬取项目专用说明
├── 📄 PROJECT_STRUCTURE.md             # 本文档 - 项目结构说明
│
└── 📁 docs/                            # 详细文档目录
    ├── 📄 RABBITMQ_INTEGRATION.md         # RabbitMQ集成文档
    ├── 📄 RABBITMQ_FIX_GUIDE.md           # RabbitMQ故障排除
    ├── 📄 REVIEW_SUMMARY_INTEGRATION_SIMPLIFIED.md # 评论摘要集成简化版
    ├── 📄 REVIEW_SUMMARY_QUEUE_SETUP.md   # 评论摘要队列设置
    ├── 📄 REVIEW_SUMMARY_SCRAPING_INTEGRATION.md # 评论摘要爬取集成
    └── 📄 SCRAPING_RABBITMQ_INTEGRATION.md # 爬取系统RabbitMQ集成
```

## 🔧 核心模块说明

### 1. 服务层 (service/)
- **amazon_asin_service.py**: 商品ASIN详情爬取，包括商品信息、价格、库存等
- **amazon_search_service.py**: 基于关键词的商品搜索结果爬取
- **amazon_bsr_service.py**: Amazon畅销榜单数据爬取
- **task_registry.py**: 统一的任务类型管理和分发系统
- **review_analysis/**: 评论爬取功能模块（分析和报告功能已移除）

### 2. 工具层 (utils/)
- **webdriver_utils.py**: 核心工具，管理Chrome浏览器和WebDriver
- **proxy_utils.py**: 代理IP管理，支持多种代理类型和轮换策略
- **throttle_utils.py**: 访问频率控制，防止被反爬虫系统检测
- **html_backup_utils.py**: HTML页面自动备份和存储管理

### 3. 工作进程 (workers/)
- **rabbitmq_task_worker.py**: 分布式任务处理器，从RabbitMQ队列获取任务
- **review_task_worker.py**: 专门处理评论相关任务的工作器

### 4. 配置文件
- **server_config.json**: 主配置文件，包含所有运行参数
- **recrawl_config.json**: 重新爬取功能的专用配置
- **requirements_scraper.txt**: 爬取功能专用的Python依赖

## 🚀 启动方式

### 方式1: 使用主程序
```bash
python main.py --mode [setup|worker|review-worker|standalone|test]
```

### 方式2: 使用启动脚本 (推荐)
```bash
./start_scraper.sh [worker|review-worker|standalone|test]
```

### 方式3: 直接运行工作器
```bash
python workers/rabbitmq_task_worker.py
python workers/review_task_worker.py
```

## 🔄 数据流向

```
用户请求/RabbitMQ任务
        ↓
   task_registry.py (任务分发)
        ↓
具体服务 (amazon_*_service.py)
        ↓
webdriver_utils.py (浏览器管理)
        ↓
proxy_utils.py (代理管理)
        ↓
throttle_utils.py (频率控制)
        ↓
目标网站爬取
        ↓
html_backup_utils.py (页面备份)
        ↓
db_utils.py (数据存储)
        ↓
返回结果/发送回调
```

## 🌐 支持的爬取功能

1. **商品信息爬取**: 标题、品牌、价格、图片、描述等
2. **评论数据爬取**: 评论文本、评分、时间、用户信息等
3. **搜索结果爬取**: 关键词搜索的商品列表
4. **畅销榜爬取**: 各类别的BSR排名数据
5. **多国站点支持**: 美国、英国、德国、法国等8个国家

## 📊 监控和维护

- **日志系统**: 所有操作都有详细日志记录在 `logs/` 目录
- **健康检查**: 包含多个测试脚本验证系统功能
- **备份机制**: 自动备份HTML页面到 `backup/` 目录
- **错误恢复**: 任务失败自动重试机制

## 🔒 安全和合规

- **访问频率控制**: 智能延迟避免被检测
- **代理IP轮换**: 分散请求来源
- **浏览器配置**: 模拟真实用户行为
- **合规提醒**: 遵守robots.txt和服务条款

---

**注意**: 本项目专注于Amazon数据爬取，已从原始的aigc-assistant项目中完全独立，可以单独部署和运行。 