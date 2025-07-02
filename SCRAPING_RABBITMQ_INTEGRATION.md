# 爬取任务 RabbitMQ 集成说明

## 概述

本次修改将爬取任务（`LISTING_SCRAPE_SERVER` 和 `SCRAPE_SERVER`）从直接调用改为通过 RabbitMQ 推送的方式，通过 callback 机制衔接回原有逻辑。

## 主要修改

### 1. 任务处理流程变更

**原流程：**
```
任务获取 → 直接调用爬取函数 → 更新任务状态 → 发送回调
```

**新流程：**
```
任务获取 → 发送 RabbitMQ 消息 → 更新状态为 'scraping_in_progress' 
         ↓
RabbitMQ Worker 处理 → 完成后回调 → 更新最终状态 → 发送原始回调
```

### 2. 修改的文件

#### `workers/review_task_worker.py`
- 添加了 `send_scraping_task_to_rabbitmq()` 函数，负责将爬取任务发送到 RabbitMQ
- 添加了 `handle_scraping_callback()` 函数，处理 RabbitMQ 返回的回调
- 修改了角色映射，将爬取任务的处理函数指向 RabbitMQ 发送函数
- 添加了 `pending_callbacks` 字典，跟踪待处理的回调任务

#### `app.py`
- 添加了 `/api/scraping/callback` API 端点，接收 RabbitMQ 工作者的回调

#### `workers/rabbitmq_task_worker.py`
- 修改了回调发送逻辑，支持传递 `task_metadata`
- 确保回调中包含任务元数据，便于回调处理

#### `utils/local_task_queue.py`
- 添加了 `get_task_by_id()` 方法，支持根据任务 ID 获取任务详情

### 3. 消息格式

发送到 RabbitMQ 的消息格式：

```json
{
  "argsrepr": ["batch_scrape_asins"],  // 或 ["scrape_asin_info"] 或 ["scrape_asin_reviews"]
  "data": {
    "B07Q32KX3J": "US",
    "B09C8DHMMX": "US"
  },
  "callback_url": "http://localhost:5001/api/scraping/callback",
  "task_metadata": {
    "task_id": "d4d56210-b428-496c-b804-1f016cee5fda",
    "task_type": "SCRAPE_SERVER",
    "category": "test_category", 
    "asins": ["B07Q32KX3J", "B09C8DHMMX"],
    "country": "US",
    "step": "asin_info"  // 或 "reviews" 或 "single"（LISTING_SCRAPE_SERVER）
  }
}
```

RabbitMQ 工作者返回的回调格式：

```json
{
  "status": "success",
  "task_type": "batch_scrape_asins",
  "data": {
    "B07Q32KX3J": "US",
    "B09C8DHMMX": "US"
  },
  "result": {
    // 爬取结果
  },
  "task_metadata": {
    // 原始任务元数据
  },
  "timestamp": 1749660703.42
}
```

### 4. 状态流转

#### LISTING_SCRAPE_SERVER 任务：
```
listing_scrape_pending → scraping_in_progress → local_task_completed
```

#### SCRAPE_SERVER 任务（两步处理）：
```
pending → scraping_in_progress → [step 1: asin_info] → [step 2: reviews] → asin_info_scraped
```

### 5. 回调处理

- 爬取任务完成后，RabbitMQ 工作者会调用 `/api/scraping/callback`
- 回调处理器根据 `task_metadata` 中的 `task_type` 和 `step` 决定后续处理：
  - `LISTING_SCRAPE_SERVER`：更新状态为 `local_task_completed`，发送结果到原始回调 URL
  - `SCRAPE_SERVER`：
    - `step: asin_info`：第一步完成，发送 `scrape_asin_reviews` 任务
    - `step: reviews`：第二步完成，更新状态为 `asin_info_scraped`，继续后续处理链

### 6. 兼容性保证

- 非爬取任务已移除（原 `ANALYZE_SERVER`、`CLASSIFY_SERVER`、`REPORT_SERVER` 已清理）
- 原有的数据更新逻辑保持不变，只是爬取请求路径改为 RabbitMQ
- 错误处理机制保持一致

### 7. SCRAPE_SERVER 两步处理详解

`SCRAPE_SERVER` 任务现在包含两个连续的步骤：

#### 步骤 1：scrape_asin_info
- 发送 `scrape_asin_info` 任务到 RabbitMQ
- 获取 ASIN 的基本信息（标题、价格、评分等）
- 完成后触发步骤 2

#### 步骤 2：scrape_asin_reviews  
- 自动发送 `scrape_asin_reviews` 任务到 RabbitMQ
- 对每个 ASIN 爬取评论数据
- 完成后标记整个任务为 `asin_info_scraped`

#### 步骤跟踪
- 使用 `task_metadata.step` 字段跟踪当前步骤
- `pending_callbacks` 字典管理步骤状态
- 确保两个步骤都完成后才进入下一处理阶段

## 优势

1. **异步处理**：爬取任务不再阻塞主任务处理器
2. **可扩展性**：可以部署多个 RabbitMQ 工作者并行处理爬取任务
3. **故障恢复**：RabbitMQ 的消息持久化和重试机制提供更好的容错性
4. **监控**：可以通过 RabbitMQ 管理界面监控爬取任务队列状态
5. **负载均衡**：多个工作者自动负载均衡处理爬取任务
6. **步骤化处理**：SCRAPE_SERVER 任务分步执行，便于调试和监控

## 使用方法

1. 确保 RabbitMQ 服务正在运行
2. 启动主应用程序（包含任务处理器和回调端点）
3. 启动 RabbitMQ 工作者处理爬取任务
4. 添加爬取任务到队列，系统会自动通过 RabbitMQ 处理

系统会自动处理任务流转，无需手动干预。 