# Yuwen Scraper - 纯爬虫版本

这是一个专门用于Amazon商品和评论爬取的独立项目，专注于网络爬取功能。

## 🚀 核心爬虫功能

### 1. Amazon商品信息爬取
- **ASIN详情爬取**: 商品标题、品牌、价格、图片等基本信息
- **产品详情抓取**: 商品规格、特性、描述等详细信息
- **价格监控**: 当前价格、折扣信息、优惠券等
- **库存状态**: 商品可用性和发货信息

### 2. Amazon评论爬取
- **评论内容爬取**: 完整评论文本、评分、时间等
- **评论者信息**: 用户名、购买验证状态等
- **评论媒体**: 图片和视频链接提取
- **有用性统计**: 点赞数量等互动数据
- **评论摘要生成**: 首页评论快速概览

### 3. Amazon搜索结果爬取
- **关键词搜索**: 基于关键词的商品搜索结果
- **多页爬取**: 支持爬取多页搜索结果
- **搜索排名**: 商品在搜索结果中的位置信息
- **分类筛选**: 支持按类别筛选搜索结果

### 4. Amazon BSR (Best Sellers Rank) 爬取
- **畅销榜单**: 各类别畅销商品排行
- **排名变化**: 商品排名历史追踪
- **分类支持**: 多个商品类别的BSR数据
- **区域支持**: 不同国家/地区的BSR榜单

### 5. 分布式任务处理
- **RabbitMQ集成**: 基于消息队列的任务分发
- **多Worker支持**: 支持多个工作进程并行处理
- **任务优先级**: 高优先级和普通优先级队列
- **故障恢复**: 任务失败重试机制

### 6. 代理IP管理
- **多代理支持**: HTTP、HTTPS、SOCKS4、SOCKS5代理
- **代理轮换**: 智能代理切换策略
- **健康检查**: 代理可用性监控
- **地区映射**: 基于目标国家的代理选择

### 7. 反检测机制
- **浏览器配置**: 多国家Chrome配置文件管理
- **用户代理轮换**: 动态User-Agent设置
- **访问频率控制**: 智能延迟和节流机制
- **CAPTCHA处理**: 验证码检测和处理

## 🌍 支持的国家/地区

- 🇺🇸 **美国** (US): www.amazon.com
- 🇬🇧 **英国** (UK): www.amazon.co.uk
- 🇩🇪 **德国** (DE): www.amazon.de
- 🇫🇷 **法国** (FR): www.amazon.fr
- 🇮🇹 **意大利** (IT): www.amazon.it
- 🇪🇸 **西班牙** (ES): www.amazon.es
- 🇨🇦 **加拿大** (CA): www.amazon.ca
- 🇯🇵 **日本** (JP): www.amazon.co.jp

## 📦 项目结构

```
yuwen-scrawler/
├── main.py                     # 主程序入口
├── service/                    # 核心爬取服务层
│   ├── amazon_asin_service.py     # ASIN信息爬取服务
│   ├── amazon_search_service.py   # 搜索结果爬取服务
│   ├── amazon_bsr_service.py      # BSR榜单爬取服务
│   ├── task_registry.py           # 任务注册表
│   └── review_analysis/           # 评论爬取服务
│       └── scrape_reviews_service.py
├── utils/                      # 工具库
│   ├── webdriver_utils.py         # WebDriver管理
│   ├── proxy_utils.py             # 代理管理
│   ├── throttle_utils.py          # 访问控制
│   ├── html_backup_utils.py       # HTML备份
│   ├── logging_utils.py           # 日志工具
│   ├── rabbitmq_utils.py          # 消息队列工具
│   └── db/                        # 数据库工具
├── workers/                    # 工作进程
│   ├── rabbitmq_task_worker.py    # RabbitMQ任务工作器
│   └── review_task_worker.py      # 评论任务工作器
├── tools/                      # 辅助工具
│   └── recrawl_amazon_listings.py # 重新爬取工具
├── test/                       # 测试文件
└── controller/                 # 控制器
    └── tools_controller.py        # API接口控制器
```

## 🚀 快速开始

### 1. 环境准备
```bash
# 安装依赖
pip install -r requirements_scraper.txt

# 配置Chrome浏览器路径
cp server_config_proxy_example.json server_config.json
# 编辑 server_config.json 配置文件
```

### 2. 启动方式

#### 方式1: 使用主程序
```bash
python main.py --mode worker
```

#### 方式2: 直接运行工作器
```bash
python workers/review_task_worker.py
```

### 3. API使用

#### 爬取商品列表
```bash
POST /scrape_listing
{
    "asins": ["B08N5WRWNW", "B09XYZ123"]
}
```

#### 添加任务
```bash
POST /add_full_task
{
    "Category": "electronics",
    "Asins": ["B08N5WRWNW"],
    "Country": "US",
    "complete_task_link": "https://your-callback-url.com"
}
```

#### 打开Amazon登录页面
```bash
GET /open_amazon_login?country=US
```

## ⚙️ 配置说明

### server_config.json 主要配置项

```json
{
  "SERVER_ROLES": ["SCRAPE_SERVER", "LISTING_SCRAPE_SERVER", "REVIEW_SUMMARY_SERVER"],
  "default_country": "US",
  "country_profiles": {
    "US": "/path/to/chrome-profile/us",
    "UK": "/path/to/chrome-profile/uk"
  },
  "html_backup": {
    "enabled": true,
    "local_backup_path": "./backup"
  },
  "rabbitmq": {
    "host": "localhost",
    "port": 5672,
    "queue_name": "data_scraping_queue"
  }
}
```

## 🔄 数据流向

```
API请求/RabbitMQ任务
        ↓
   task_registry.py
        ↓
具体爬取服务 (amazon_*_service.py)
        ↓
webdriver_utils.py (浏览器管理)
        ↓
proxy_utils.py (代理管理)
        ↓
throttle_utils.py (访问控制)
        ↓
目标网站爬取
        ↓
html_backup_utils.py (页面备份)
        ↓
db_utils.py (数据存储)
        ↓
返回结果/发送回调
```

## 🔧 运行模式

- **worker**: RabbitMQ工作器模式，处理队列任务
- **review-worker**: 评论专用工作器
- **standalone**: 独立运行模式
- **test**: 测试模式

## 📊 监控和维护

- **日志系统**: 详细的操作日志记录
- **健康检查**: 系统功能验证脚本
- **HTML备份**: 自动保存爬取页面
- **错误恢复**: 自动重试失败任务

## 🔒 合规说明

- **访问频率控制**: 避免对目标网站造成压力
- **代理IP轮换**: 分散请求来源
- **用户行为模拟**: 模拟真实用户访问模式
- **遵守robots.txt**: 尊重网站访问规则

---

**注意**: 本项目专注于Amazon数据爬取功能，请合理使用并遵守相关法律法规和网站服务条款。 