# Review摘要功能队列配置完成

## ✅ 配置状态

Review页面摘要爬取功能已成功配置为监听 **`high_priority_scraping_queue`** 队列。

## 📋 已完成的配置

### 1. 服务器角色配置
```json
{
  "SERVER_ROLES": [
    "SCRAPE_SERVER", 
     
    "LISTING_SCRAPE_SERVER", 
    "REVIEW_SUMMARY_SERVER"  // ✅ 已添加
  ]
}
```

### 2. RabbitMQ队列配置
```json
{
  "rabbitmq": {
    "queue_name": "data_scraping_queue",
    "high_priority_queue_name": "high_priority_scraping_queue"  // ✅ 已配置
  }
}
```

### 3. 队列优先级处理
- **`high_priority_scraping_queue`**: 优先级 1 (最高)
- **`data_scraping_queue`**: 优先级 2 (普通)

## 🚀 使用方法

### 发送消息到高优先级队列

```python
import pika
import json

# 建立连接
connection = pika.BlockingConnection(pika.ConnectionParameters(
    host='your-rabbitmq-host',
    port=5672,
    virtual_host='your-vhost',
    credentials=pika.PlainCredentials('username', 'password')
))
channel = connection.channel()

# 发送到高优先级队列
message = {
    "argsrepr": ["scrape_review_page_summary"],
    "data": {
        "B0CCKBWKW4": "US",
        "B07Q32KX3J": "DE"
    },
    "callback_url": "http://your-api.com/webhook/review-summary"
}

channel.basic_publish(
    exchange='',
    routing_key='high_priority_scraping_queue',  # 高优先级队列
    body=json.dumps(message),
    properties=pika.BasicProperties(delivery_mode=2)
)

connection.close()
```

## 📊 监听状态

系统会自动监听以下队列（按优先级顺序）：

1. 🔴 **`high_priority_scraping_queue`** - Review摘要任务在此队列处理
2. 🔵 **`data_scraping_queue`** - 其他常规任务

## ⚡ 处理流程

```
发送到 high_priority_scraping_queue 
    ↓
RabbitMQ Worker 接收 (高优先级)
    ↓
本地 scrape_review_summary_local() 处理
    ↓
按国家分组处理ASINs
    ↓
返回简化的rating和review数据
    ↓
发送回调到指定URL
```

## 🏁 总结

- ✅ **队列监听**: `high_priority_scraping_queue`
- ✅ **本地处理**: 不通过RabbitMQ发送，直接本地执行
- ✅ **多国家支持**: 自动按国家分组处理
- ✅ **简化数据**: 只返回rating和review核心信息
- ✅ **高优先级**: 优先处理review摘要任务

您的review摘要功能现在已完全配置好，可以开始接收和处理来自 `high_priority_scraping_queue` 的任务了！ 