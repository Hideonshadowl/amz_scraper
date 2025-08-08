# yuwen_scraper - Amazon数据爬虫包

一个专业的Amazon数据爬取工具包，提供ASIN商品详情、评论、BSR排名、关键词搜索排名等数据的统一爬取接口。

## 特性

- 🚀 **简单易用** - 4个清晰的API函数，开箱即用
- 🔧 **功能完整** - 包含浏览器管理、代理配置、账号轮换等全套功能
- 🌍 **多国支持** - 支持US、UK、DE、FR、IT、ES、CA、JP、MX、IN等10+国家站点
- 🛡️ **隐身模式** - 内置反检测机制，降低被封风险
- 📦 **返回统一** - 所有函数返回结构化dict数据，易于处理
- ⚙️ **配置灵活** - 支持多账号、多代理、环境自适应

## 快速开始

### 安装

```bash
# 在项目根目录执行
pip install -e .
```

### 基本使用

```python
import yuwen_scraper

# 1. 获取商品详情
listing_data = yuwen_scraper.get_listing(
    asin="B08N5WRWNW",
    country="US"
)
print(f"商品标题: {listing_data['title']}")
print(f"当前价格: ${listing_data['current_price']}")

# 2. 获取评论数据
reviews_data = yuwen_scraper.get_reviews(
    asin="B08N5WRWNW", 
    country="US",
    max_pages=5
)
print(f"总评论数: {reviews_data['total_reviews']}")
print(f"平均评分: {reviews_data['average_rating']}")

# 3. 获取BSR排名
bsr_data = yuwen_scraper.get_bsr(
    category_id="8627079011",
    country="US",
    max_pages=2
)
print(f"类目: {bsr_data['category_name']}")
print(f"TOP产品: {bsr_data['rankings'][0]['title']}")

# 4. 获取搜索排名
search_data = yuwen_scraper.get_search_ranking(
    keyword="wireless earbuds",
    country="US", 
    max_pages=3
)
print(f"搜索结果: {len(search_data['results'])}个产品")
print(f"排名第1: {search_data['results'][0]['title']}")
```

## API参考

### get_listing(asin, country="US", **kwargs)

获取Amazon商品详情数据。

**参数:**
- `asin` (str): Amazon商品ASIN码
- `country` (str): 国家代码，默认"US"
- `account_id` (str, optional): 指定账号ID用于多账号轮换
- `proxy_config` (dict, optional): 代理配置（暂不支持直接传入）
- `headless` (bool, optional): 是否无头模式，None时根据环境自动判断

**返回:**
```python
{
    'asin': str,                    # ASIN码
    'title': str,                   # 商品标题
    'brand': str,                   # 品牌
    'current_price': float,         # 当前价格
    'list_price': float,            # 原价
    'discount_amount': float,       # 折扣金额
    'discount_percentage': float,   # 折扣百分比
    'availability': str,            # 库存状态
    'star_rating': float,           # 星级评分
    'ratings_count': int,           # 评分数量
    'bullet_points': list,          # 特性要点
    'main_image_url': str,          # 主图URL
    'image_urls': list,             # 所有图片URL
    'variants': dict,               # 变体信息
    'seller_info': dict,            # 卖家信息
    'categories': list,             # 分类面包屑
    'description': str,             # 产品描述
    'country': str,                 # 抓取国家
    'scraped_at': str              # 抓取时间
}
```

### get_reviews(asin, country="US", max_pages=10, **kwargs)

获取Amazon商品评论数据。

**参数:**
- `asin` (str): Amazon商品ASIN码
- `country` (str): 国家代码，默认"US"
- `max_pages` (int): 最大抓取页数，默认10
- `account_id` (str, optional): 指定账号ID
- `proxy_config` (dict, optional): 代理配置
- `headless` (bool, optional): 是否无头模式

**返回:**
```python
{
    'asin': str,                    # ASIN码
    'total_reviews': int,           # 总评论数
    'average_rating': float,        # 平均评分
    'rating_distribution': dict,    # 评分分布
    'reviews': [                    # 评论列表
        {
            'review_id': str,       # 评论ID
            'author': str,          # 评论者
            'rating': int,          # 评分(1-5)
            'title': str,           # 评论标题
            'content': str,         # 评论内容
            'date': str,            # 评论日期
            'verified_purchase': bool, # 是否验证购买
            'helpful_votes': int,   # 有用投票数
            'variant': str,         # 商品变体
            'media_links': list     # 媒体链接
        }
    ],
    'pagination': dict,             # 分页信息
    'country': str,                 # 抓取国家
    'scraped_at': str              # 抓取时间
}
```

### get_bsr(category_id, country="US", max_pages=2, **kwargs)

获取Amazon BSR (Best Sellers Rank) 排名数据。

**参数:**
- `category_id` (str): Amazon类目ID
- `country` (str): 国家代码，默认"US" 
- `max_pages` (int): 最大抓取页数，默认2
- `account_id` (str, optional): 指定账号ID
- `proxy_config` (dict, optional): 代理配置
- `headless` (bool, optional): 是否无头模式

**返回:**
```python
{
    'category_id': str,             # 类目ID
    'category_name': str,           # 类目名称
    'category_path': list,          # 类目路径
    'rankings': [                   # 排名产品列表
        {
            'rank': int,            # BSR排名
            'asin': str,            # ASIN码
            'title': str,           # 商品标题
            'price': float,         # 价格
            'rating': float,        # 评分
            'review_count': int,    # 评论数
            'image_url': str,       # 图片URL
            'amazon_choice': bool,  # 是否Amazon's Choice
            'sponsored': bool       # 是否Sponsored
        }
    ],
    'statistics': dict,             # 统计信息
    'pagination': dict,             # 分页信息
    'country': str,                 # 抓取国家
    'scraped_at': str              # 抓取时间
}
```

### get_search_ranking(keyword, country="US", max_pages=5, **kwargs)

获取关键词搜索排名数据。

**参数:**
- `keyword` (str): 搜索关键词
- `country` (str): 国家代码，默认"US"
- `max_pages` (int): 最大搜索页数，默认5
- `account_id` (str, optional): 指定账号ID
- `proxy_config` (dict, optional): 代理配置
- `headless` (bool, optional): 是否无头模式

**返回:**
```python
{
    'keyword': str,                 # 搜索关键词
    'total_results': int,           # 总结果数
    'results': [                    # 搜索结果列表
        {
            'rank': int,            # 全局排名
            'page': int,            # 页码
            'position': int,        # 页面位置
            'asin': str,            # ASIN码
            'title': str,           # 商品标题
            'price': float,         # 当前价格
            'list_price': float,    # 原价
            'discount': float,      # 折扣比例
            'rating': float,        # 评分
            'review_count': int,    # 评论数
            'image_url': str,       # 图片URL
            'sponsored': bool,      # 是否广告
            'coupon': str,          # 优惠券信息
            'delivery': str         # 配送信息
        }
    ],
    'statistics': dict,             # 统计信息
    'pagination': dict,             # 分页信息
    'country': str,                 # 抓取国家
    'scraped_at': str              # 抓取时间
}
```

## 配置说明

### 支持的国家代码

| 代码 | 国家/地区 | Amazon站点 |
|------|-----------|------------|
| US   | 美国      | amazon.com |
| UK   | 英国      | amazon.co.uk |
| DE   | 德国      | amazon.de |
| FR   | 法国      | amazon.fr |
| IT   | 意大利    | amazon.it |
| ES   | 西班牙    | amazon.es |
| CA   | 加拿大    | amazon.ca |
| JP   | 日本      | amazon.co.jp |
| MX   | 墨西哥    | amazon.com.mx |
| IN   | 印度      | amazon.in |

### 环境配置

程序会自动检测运行环境：
- **本地环境**: 读取 `server_config.json`
- **Docker环境**: 读取 `server_config.docker.json`

配置文件示例：
```json
{
    "browser_profile_path": "/path/to/profiles",
    "country_profiles": {
        "US": "chrome_profile_us",
        "UK": "chrome_profile_uk"
    },
    "default_country": "US",
    "proxy_settings": {},
    "account_settings": {}
}
```

### 多账号配置

支持多账号轮换以提高成功率和避免限制：

```python
# 指定特定账号
data = yuwen_scraper.get_listing(
    asin="B08N5WRWNW",
    account_id="account_001"
)

# 自动选择账号（推荐）
data = yuwen_scraper.get_listing(
    asin="B08N5WRWNW"  # 系统自动选择可用账号
)
```

## 异常处理

```python
from yuwen_scraper.exceptions import ScraperError, BrowserError, ProxyError

try:
    data = yuwen_scraper.get_listing("B08N5WRWNW")
except BrowserError as e:
    print(f"浏览器错误: {e}")
except ProxyError as e:
    print(f"代理错误: {e}")
except ScraperError as e:
    print(f"爬取错误: {e}")
    print(f"错误码: {e.error_code}")
    print(f"详细信息: {e.details}")
```

## 最佳实践

### 1. 合理设置抓取频率
```python
import time

asins = ["B08N5WRWNW", "B07ZPKN6YR", "B08HZ6PS61"]
for asin in asins:
    data = yuwen_scraper.get_listing(asin)
    # 处理数据...
    time.sleep(5)  # 避免频率过高
```

### 2. 批量处理错误处理
```python
results = {}
failed = []

for asin in asin_list:
    try:
        data = yuwen_scraper.get_listing(asin)
        results[asin] = data
    except Exception as e:
        failed.append({'asin': asin, 'error': str(e)})
        
print(f"成功: {len(results)}, 失败: {len(failed)}")
```

### 3. 数据持久化
```python
import json

# 保存为JSON
data = yuwen_scraper.get_listing("B08N5WRWNW")
with open(f"{data['asin']}.json", 'w', encoding='utf-8') as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

# 保存为CSV
import pandas as pd
reviews = yuwen_scraper.get_reviews("B08N5WRWNW", max_pages=3)
df = pd.DataFrame(reviews['reviews'])
df.to_csv(f"{reviews['asin']}_reviews.csv", index=False)
```

## 常见问题

### Q: 如何处理验证码问题？
A: 程序内置验证码检测，遇到验证码会自动抛出异常。建议：
- 使用多个账号轮换
- 降低抓取频率
- 配置高质量代理

### Q: 支持异步调用吗？
A: 当前版本为同步调用，推荐在异步环境中使用线程池：
```python
import asyncio
import concurrent.futures

async def scrape_async(asin):
    loop = asyncio.get_event_loop()
    with concurrent.futures.ThreadPoolExecutor() as executor:
        result = await loop.run_in_executor(
            executor, yuwen_scraper.get_listing, asin
        )
    return result
```

### Q: 如何提高成功率？
A: 建议：
1. 配置多个账号和代理
2. 合理设置抓取间隔
3. 选择合适的抓取时间（非高峰期）
4. 监控日志及时处理异常

## 技术支持

如有问题或建议，请联系开发团队或查看项目文档。 