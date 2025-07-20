# Yuwen Scraper - Amazon爬取工具

这是一个专门用于Amazon商品和评论爬取的独立项目，从`aigc-assistant`项目中分离出来，专注于网络爬取功能。

## 🚀 主要功能

### 1. Amazon商品信息爬取
- **ASIN详情爬取**: 商品标题、品牌、价格、图片等基本信息
- **产品详情抓取**: 商品规格、特性、描述等详细信息
- **价格监控**: 当前价格、折扣信息、优惠券等
- **库存状态**: 商品可用性和发货信息

### 2. Amazon评论爬取和分析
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
├── service/                    # 核心服务层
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
├── controller/                 # 控制器
└── docs/                       # 文档
```

## ⚙️ 安装和配置

### 1. 环境要求
- Python 3.8+
- Chrome/Chromium浏览器
- ChromeDriver
- RabbitMQ (可选，用于分布式处理)

### 2. 安装依赖
```bash
pip install -r requirements.txt
```

### 3. 配置文件
复制并编辑配置文件：
```bash
cp server_config_example.json server_config.json
```

主要配置项：
- `browser_profile_path`: Chrome配置文件路径
- `country_profiles`: 各国家Chrome配置文件
- `proxy_config`: 代理服务器配置
- `rabbitmq`: 消息队列配置

## 🚀 使用方法

### 1. 环境设置
```bash
python main.py --mode setup
```

### 2. 测试爬取功能
```bash
python main.py --mode test
```

### 3. 启动工作进程
```bash
# 启动RabbitMQ任务工作器
python main.py --mode worker

# 启动评论任务工作器
python main.py --mode review-worker

# 启动独立工作器
python main.py --mode standalone
```

### 4. 直接使用API

#### 爬取ASIN信息
```python
from service.amazon_asin_service import scrape_asin_async
import asyncio

async def scrape_example():
    result = await scrape_asin_async("B08N5WRWNW", country="US")
    print(result)

asyncio.run(scrape_example())
```

#### 爬取评论
```python
from service.review_analysis.scrape_reviews_service import scrape_reviews_only

asins = ["B08N5WRWNW"]
keywords = ["quality", "price"]
scrape_reviews_only(asins, keywords, "Electronics", max_count=100, country="US")
```

#### 搜索商品
```python
from service.amazon_search_service import search_amazon_products

results = search_amazon_products("bluetooth headphones", "US", num_pages=3)
```

## 🔧 高级配置

### 代理配置
```json
{
  "proxy_config": {
    "strategy": "random",
    "proxies": [
      {
        "name": "proxy1",
        "type": "http",
        "host": "proxy.example.com",
        "port": 8080,
        "username": "user",
        "password": "pass"
      }
    ]
  }
}
```

### Chrome配置文件
```json
{
  "browser_profile_path": "/path/to/chrome/profiles",
  "country_profiles": {
    "US": "profile_us",
    "UK": "profile_uk",
    "DE": "profile_de"
  }
}
```

### 访问控制
```json
{
  "scraper_throttle": {
    "base_delay": 2.0,
    "jitter": [0.5, 1.5]
  }
}
```

## 📊 监控和日志

### 日志配置
日志文件位于 `logs/` 目录下：
- `app.log`: 主应用日志
- `scraper.log`: 爬取操作日志
- `error.log`: 错误日志

### 性能监控
- 爬取成功率统计
- 响应时间监控
- 代理健康状态
- 任务队列状态

## 🛠 开发指南

### 添加新的爬取服务
1. 在 `service/` 目录下添加新的服务文件
2. 在 `service/task_registry.py` 中注册新任务
3. 更新配置文件添加相关配置
4. 添加对应的测试文件

### 扩展支持的国家
1. 在配置文件中添加新的域名映射
2. 在 `utils/webdriver_utils.py` 中添加国家支持
3. 配置对应的Chrome配置文件
4. 测试新国家的爬取功能

## 🔍 故障排除

### 常见问题
1. **Chrome启动失败**: 检查ChromeDriver版本和Chrome版本兼容性
2. **代理连接失败**: 验证代理服务器配置和网络连接
3. **CAPTCHA频繁出现**: 调整访问频率或更换IP地址
4. **数据库连接错误**: 检查数据库配置和网络连接

### 调试模式
启用详细日志：
```bash
export LOG_LEVEL=DEBUG
python main.py --mode test
```

## 📄 许可证

本项目采用 MIT 许可证。

## 🤝 贡献

欢迎提交Issue和Pull Request来改进这个项目！

## 📞 支持

如有问题或建议，请通过以下方式联系：
- 创建GitHub Issue
- 发送邮件至项目维护者

---

**注意**: 使用本工具时请遵守目标网站的robots.txt和服务条款，合理控制爬取频率，避免对服务器造成过大负担。 