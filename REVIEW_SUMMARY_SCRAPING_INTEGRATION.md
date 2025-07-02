# Review页面摘要爬取功能集成说明

## 概述

本功能新增了一个专门的任务类型 `REVIEW_SUMMARY_SERVER`，用于爬取Amazon产品的review页面摘要信息。该功能只会打开产品的review页面，然后爬取以下信息：

1. **Rating数量和星级** - 总体评分和评分总数
2. **第一页的reviews** - 第一页所有review的详细信息

## 功能特点

- **轻量级爬取**: 只访问单个review页面，不进行多页遍历
- **快速响应**: 相比完整review爬取，速度更快
- **结构化数据**: 返回标准化的JSON格式数据
- **多国家支持**: 支持US、UK、DE、FR、IT、ES等多个Amazon站点，按国家分组处理
- **本地处理**: 直接在本地处理，不通过RabbitMQ发送

## 新增任务类型

### REVIEW_SUMMARY_SERVER

- **状态流转**: `review_summary_pending` → `review_summary_completed`
- **处理方式**: 本地直接处理，支持多国家ASIN分组

## 外部RabbitMQ消息格式

注意：此项目不主动发送RabbitMQ消息，而是接收来自其他服务器的RabbitMQ任务。

### 发送到RabbitMQ的消息格式

```json
{
  "argsrepr": ["scrape_review_page_summary"],
  "data": {
    "B0CCKBWKW4": "US",
    "B07Q32KX3J": "US"
  },
  "callback_url": "http://localhost:5001/api/scraping/callback",
  "task_metadata": {
    "task_id": "uuid-task-id",
    "task_type": "REVIEW_SUMMARY_SERVER", 
    "category": "category_id",
    "asins": ["B0CCKBWKW4", "B07Q32KX3J"],
    "country": "US"
  }
}
```

### 字段说明

| 字段 | 类型 | 描述 |
|------|------|------|
| `argsrepr` | Array | 固定值 `["scrape_review_page_summary"]` |
| `data` | Object | ASIN到国家的映射 |
| `callback_url` | String | 回调URL地址 |
| `task_metadata` | Object | 任务元数据信息 |
| `task_metadata.task_id` | String | 唯一任务ID |
| `task_metadata.task_type` | String | 固定值 `"REVIEW_SUMMARY_SERVER"` |
| `task_metadata.category` | String/Number | 产品分类ID |
| `task_metadata.asins` | Array | ASIN列表 |
| `task_metadata.country` | String | 目标国家代码 |

## Callback Payload格式

### 成功回调格式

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
      
             // Rating摘要信息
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
  
  // 任务元数据（从原始请求传递）
  "task_metadata": {
    "task_id": "uuid-task-id",
    "task_type": "REVIEW_SUMMARY_SERVER",
    "category": "category_id",
    "asins": ["B0CCKBWKW4", "B07Q32KX3J"],
    "country": "US"
  }
}
```

### 错误回调格式

```json
{
  "status": "completed",
  "task_type": "scrape_review_page_summary",
  "total_requested": 1,
  "successful_scrapes": 0,
  "failed_scrapes": 1,
  "successes": [],
  "errors": [
    {
      "asin": "B0CCKBWKW4",
      "country": "US",
      "error_message": "CAPTCHA detected",
      "error_code": "CAPTCHA_CHALLENGE",
      "failed_at": "2024-01-15T10:30:00.000Z"
    }
  ],
     "started_at": "2024-01-15T10:29:30.000Z",
   "completed_at": "2024-01-15T10:30:30.000Z",
  "task_metadata": {
    "task_id": "uuid-task-id",
    "task_type": "REVIEW_SUMMARY_SERVER",
    "category": "category_id", 
    "asins": ["B0CCKBWKW4"],
    "country": "US"
  }
}
```

## 使用示例

### 1. 通过Python发送RabbitMQ消息

```python
import pika
import json

# 建立连接
connection = pika.BlockingConnection(pika.ConnectionParameters('localhost'))
channel = connection.channel()

# 声明队列
channel.queue_declare(queue='data_scraping_queue', durable=True)

# 准备任务消息
message = {
    "argsrepr": ["scrape_review_page_summary"],
    "data": {
        "B0CCKBWKW4": "US",
        "B07Q32KX3J": "US"
    },
    "callback_url": "https://your-api.com/webhook/review-summary",
    "task_metadata": {
        "task_id": "review-summary-001",
        "task_type": "REVIEW_SUMMARY_SERVER",
        "category": "electronics",
        "asins": ["B0CCKBWKW4", "B07Q32KX3J"],
        "country": "US"
    }
}

# 发布消息
channel.basic_publish(
    exchange='',
    routing_key='data_scraping_queue',
    body=json.dumps(message),
    properties=pika.BasicProperties(delivery_mode=2)  # 持久化消息
)

print("Review summary task published!")
connection.close()
```

### 2. 接收Callback的示例代码

```python
from flask import Flask, request, jsonify

app = Flask(__name__)

@app.route('/webhook/review-summary', methods=['POST'])
def handle_review_summary_callback():
    try:
        data = request.get_json()
        
        print(f"Received review summary callback:")
        print(f"Task ID: {data.get('task_metadata', {}).get('task_id')}")
        print(f"Status: {data.get('status')}")
        print(f"Successful scrapes: {data.get('successful_scrapes')}")
        print(f"Failed scrapes: {data.get('failed_scrapes')}")
        
        # 处理成功的结果
        for success in data.get('successes', []):
            asin = success.get('asin')
            overall_rating = success.get('overall_rating')
            total_ratings = success.get('total_ratings')
            review_count = success.get('first_page_review_count')
            
            print(f"ASIN {asin}: {overall_rating}/5 stars ({total_ratings} ratings), {review_count} reviews scraped")
            
            
        
        # 处理错误
        for error in data.get('errors', []):
            asin = error.get('asin')
            error_msg = error.get('error_message')
            print(f"Error for ASIN {asin}: {error_msg}")
        
        return jsonify({"status": "success", "message": "Callback processed"})
    
    except Exception as e:
        print(f"Error processing callback: {e}")
        return jsonify({"status": "error", "message": str(e)}), 500

if __name__ == '__main__':
    app.run(port=5001)
```

## 爬取的数据结构详解

### Rating Summary（评分摘要）
- `overall_rating`: 总体评分（浮点数）
- `total_ratings`: 评分总数（整数）
- `rating_text`: 原始评分文本



### First Page Reviews（第一页评论）
每条评论包含：
- `reviewer_name`: 评论者名称
- `review_title`: 评论标题
- `rating`: 评论评分（浮点数）
- `rating_text`: 评分原始文本
- `review_date`: 评论日期
- `review_text`: 评论内容（截取前500字符）
- `review_text_full_length`: 评论全文长度

## 错误处理

### 常见错误类型

1. **CAPTCHA_CHALLENGE**: 遇到验证码
2. **LOGIN_REQUIRED**: 需要登录
3. **SCRAPE_ERROR**: 一般爬取错误
4. **NO_RESULT**: 无结果返回

### 错误恢复

- 系统会自动重试失败的任务
- 支持多个浏览器配置文件避免检测
- 智能延迟避免被封禁

## 性能指标

- **单个ASIN处理时间**: 约3-8秒
- **并发处理能力**: 支持多个worker并行处理
- **成功率**: 在正常情况下达到95%以上

## 注意事项

1. **URL格式**: 使用的review页面URL格式为：
   ```
   https://domain/product-reviews/{asin}/ref=cm_cr_arp_d_viewopt_rvwer?ie=UTF8&filterByStar=all_stars&reviewerType=avp_only_reviews&pageNumber=1&sortBy=recent#reviews-filter-bar
   ```

2. **国家域名映射**:
   - US: www.amazon.com
   - UK: www.amazon.co.uk  
   - DE: www.amazon.de
   - FR: www.amazon.fr
   - IT: www.amazon.it
   - ES: www.amazon.es

3. **数据限制**:
   - 评论文本截取前500字符
   - 只抓取第一页的评论（通常10-15条）

4. **浏览器配置**:
   - 支持headless模式
   - 可配置不同国家的浏览器配置文件
   - 自动处理User-Agent和其他反检测措施

## 扩展功能

未来可以考虑的扩展：

1. **多页面支持**: 支持爬取多页review
2. **过滤条件**: 支持按星级、时间等过滤
3. **图片抓取**: 抓取review中的图片
4. **情感分析**: 对review文本进行情感分析
5. **缓存机制**: 避免重复爬取相同的数据 