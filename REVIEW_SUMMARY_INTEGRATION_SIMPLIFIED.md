# Review页面摘要爬取功能（简化版）

## 概述

此功能为 `REVIEW_SUMMARY_SERVER` 任务类型，用于爬取Amazon产品review页面的核心信息：

1. **Rating信息** - 总体评分和评分总数
2. **第一页Reviews** - 第一页所有review的详细信息

## 功能特点

- **本地处理**: 直接在本地执行，不通过RabbitMQ发送
- **多国家支持**: 自动按国家分组处理不同国家的ASIN
- **轻量级**: 只访问review页面第一页
- **简化数据**: 只返回必要的rating和review信息

## 状态流转

```
review_summary_pending → review_summary_completed
```

## 外部接收RabbitMQ消息格式

```json
{
  "argsrepr": ["scrape_review_page_summary"],
  "data": {
    "B0CCKBWKW4": "US",
    "B07Q32KX3J": "DE"
  },
  "callback_url": "http://your-server:5001/api/scraping/callback",
  "task_metadata": {
    "task_id": "uuid-task-id",
    "task_type": "REVIEW_SUMMARY_SERVER",
    "category": "category_id",
    "asins": ["B0CCKBWKW4", "B07Q32KX3J"],
    "country": "US"
  }
}
```

## 回调结果格式

### 成功回调

```json
{
  "status": "completed",
  "task_type": "scrape_review_page_summary",
  "total_requested": 2,
  "successful_scrapes": 2,
  "failed_scrapes": 0,
  "successes": [
    {
      "asin": "B0CCKBWKW4",
      "country": "US",
      "status": "success",
      "scraped_at": "2024-01-15T10:30:00.000Z",
      
      // Rating信息
      "overall_rating": 4.5,
      "total_ratings": 1234,
      "rating_text": "4.5 out of 5 stars",
      
      // 第一页reviews
      "first_page_reviews": [
        {
          "reviewer_name": "John D.",
          "review_title": "Great product!",
          "rating": 5.0,
          "rating_text": "5.0 out of 5 stars",
          "review_date": "United States on January 10, 2024",
          "review_text": "This product exceeded my expectations...",
          "review_text_full_length": 150
        }
      ],
      "first_page_review_count": 10
    }
  ],
  "errors": [],
  "started_at": "2024-01-15T10:29:30.000Z",
  "completed_at": "2024-01-15T10:31:00.000Z",
  "task_metadata": {
    "task_id": "uuid-task-id",
    "task_type": "REVIEW_SUMMARY_SERVER",
    "category": "category_id",
    "asins": ["B0CCKBWKW4", "B07Q32KX3J"],
    "country": "US"
  }
}
```

## 多国家处理

系统会自动检测ASINs中的不同国家，并分别处理：

```python
# 输入数据示例
{
  "B0CCKBWKW4": "US",  # 美国站点
  "B07Q32KX3J": "DE",  # 德国站点
  "B09C8DHMMX": "UK"   # 英国站点
}

# 系统会自动分组为：
# US组: ["B0CCKBWKW4"]
# DE组: ["B07Q32KX3J"] 
# UK组: ["B09C8DHMMX"]
```

## 返回数据结构

### Rating Summary（评分摘要）
- `overall_rating`: 总体评分（浮点数）
- `total_ratings`: 评分总数（整数）
- `rating_text`: 原始评分文本

### First Page Reviews（第一页评论）
每条评论包含：
- `reviewer_name`: 评论者名称
- `review_title`: 评论标题
- `rating`: 评论评分（浮点数）
- `review_date`: 评论日期
- `review_text`: 评论内容（截取前500字符）
- `review_text_full_length`: 评论全文长度

## 配置要求

在 `server_config.json` 中添加配置：

```json
{
  "SERVER_ROLES": ["REVIEW_SUMMARY_SERVER"],
  "rabbitmq": {
    "host": "your-rabbitmq-host",
    "port": 5672,
    "username": "your-username",
    "password": "your-password",
    "vhost": "your-vhost",
    "queue_name": "data_scraping_queue",
    "high_priority_queue_name": "high_priority_scraping_queue"
  }
}
```

**重要**: Review摘要任务会监听 `high_priority_scraping_queue` 队列。

## 使用示例

### 发送任务到RabbitMQ

```python
import pika
import json

# 建立连接
connection = pika.BlockingConnection(pika.ConnectionParameters('your-rabbitmq-host'))
channel = connection.channel()

# 声明高优先级队列
channel.queue_declare(queue='high_priority_scraping_queue', durable=True)

# 准备消息
message = {
    "argsrepr": ["scrape_review_page_summary"],
    "data": {
        "B0CCKBWKW4": "US",
        "B07Q32KX3J": "DE"
    },
    "callback_url": "http://your-api.com/webhook/review-summary"
}

# 发布到高优先级队列
channel.basic_publish(
    exchange='',
    routing_key='high_priority_scraping_queue',  # 使用高优先级队列
    body=json.dumps(message),
    properties=pika.BasicProperties(delivery_mode=2)  # 持久化消息
)

print("Review summary task sent to high_priority_scraping_queue!")
connection.close()
```

### 处理回调结果

```python
@app.route('/webhook/review-summary', methods=['POST'])
def handle_callback():
    data = request.get_json()
    
    for success in data.get('successes', []):
        asin = success.get('asin')
        rating = success.get('overall_rating')
        total_ratings = success.get('total_ratings')
        review_count = success.get('first_page_review_count')
        
        print(f"ASIN {asin}: {rating}/5 ({total_ratings} ratings), {review_count} reviews")
    
    return {"status": "success"}
```

## 错误处理

常见错误类型：
- **CAPTCHA_CHALLENGE**: 遇到验证码
- **LOGIN_REQUIRED**: 需要登录
- **SCRAPE_ERROR**: 一般爬取错误

## 性能指标

- **处理时间**: 单个ASIN约3-8秒
- **并发支持**: 支持多国家并行处理
- **成功率**: 正常情况下95%以上 