# Yuwen Scraper API 使用指南

## 概述

Yuwen Scraper API 是一个独立的 FastAPI 控制器，专门用于调用和测试 `yuwen_scraper` 包的功能。API 设计简洁，只需要传入业务参数（如 ASIN、country），配置参数使用默认值，大大简化了调用复杂度。

## 功能特性

- ✅ **商品详情抓取**: 获取 Amazon ASIN 商品的详细信息
- ✅ **评论数据抓取**: 获取商品的用户评论和评分数据
- ✅ **BSR排名抓取**: 获取 Best Sellers Rank 数据
- ✅ **搜索排名抓取**: 获取关键词搜索结果排名
- ✅ **批量处理**: 支持批量抓取多个商品
- ✅ **配置管理**: 自动处理代理、账号等配置参数
- ✅ **错误处理**: 完善的异常处理和响应格式
- ✅ **性能监控**: 记录执行时间和状态信息

## 快速开始

### 1. 启动服务

#### 方式一：使用启动脚本
```bash
python start_yuwen_scraper_api.py
```

#### 方式二：直接启动
```bash
python -m uvicorn controller.yuwen_scraper_fastapi:app --host 0.0.0.0 --port 8080 --reload
```

### 2. 访问API文档

启动服务后，访问以下地址查看自动生成的API文档：

- **Swagger UI**: http://localhost:8080/docs
- **ReDoc**: http://localhost:8080/redoc
- **API根路径**: http://localhost:8080/

### 3. 健康检查

```bash
curl http://localhost:8080/health
```

返回示例：
```json
{
  "status": "healthy",
  "timestamp": "2024-01-15T10:30:00.123456",
  "version": "1.0.0"
}
```

## API 接口详解

### 基础配置接口

#### 获取支持的国家列表
```http
GET /api/config/countries
```

响应示例：
```json
["US", "UK", "DE", "FR", "IT", "ES", "CA", "JP", "MX", "IN"]
```

#### 获取默认配置
```http
GET /api/config/default
```

响应示例：
```json
{
  "account_id": null,
  "proxy_config": null,
  "headless": true
}
```

### 商品详情抓取

#### 获取单个商品详情
```http
POST /api/scrape/listing
Content-Type: application/json

{
  "asin": "B08N5WRWNW",
  "country": "US"
}
```

响应示例：
```json
{
  "success": true,
  "data": {
    "asin": "B08N5WRWNW",
    "title": "Echo Dot (4th Gen) | Smart speaker with Alexa | Charcoal",
    "price": "$49.99",
    "availability": "In Stock",
    "images": ["https://..."],
    "features": ["Compact design", "Voice control"],
    "description": "Product description...",
    "ratings": {
      "average": 4.5,
      "total": 123456
    },
    "country": "US",
    "scraped_at": "2024-01-15T10:30:00"
  },
  "error": null,
  "scraped_at": "2024-01-15T10:30:00.123456",
  "execution_time": 15.67
}
```

#### 批量获取商品详情
```http
POST /api/scrape/batch/listings?country=US
Content-Type: application/json

["B08N5WRWNW", "B07Q7LYQZV"]
```

### 评论数据抓取

```http
POST /api/scrape/reviews
Content-Type: application/json

{
  "asin": "B08N5WRWNW",
  "country": "US",
  "max_pages": 5
}
```

响应示例：
```json
{
  "success": true,
  "data": {
    "asin": "B08N5WRWNW",
    "total_reviews": 123456,
    "average_rating": 4.5,
    "reviews": [
      {
        "review_id": "R123456789",
        "author": "John Doe",
        "rating": 5,
        "title": "Great product!",
        "content": "I love this device...",
        "date": "2024-01-10",
        "verified_purchase": true,
        "helpful_votes": 25
      }
    ],
    "pagination": {
      "current_page": 1,
      "total_pages": 5,
      "has_next": true
    },
    "country": "US",
    "scraped_at": "2024-01-15T10:30:00"
  },
  "execution_time": 45.23
}
```

### BSR排名抓取

```http
POST /api/scrape/bsr
Content-Type: application/json

{
  "category_id": "172282",
  "country": "US"
}
```

### 搜索排名抓取

```http
POST /api/scrape/search
Content-Type: application/json

{
  "keyword": "wireless earbuds",
  "country": "US",
  "max_pages": 3
}
```

## 使用示例

### Python 示例

```python
import requests

# API基础URL
BASE_URL = "http://localhost:8080"

# 1. 健康检查
response = requests.get(f"{BASE_URL}/health")
print(response.json())

# 2. 获取商品详情
data = {
    "asin": "B08N5WRWNW",
    "country": "US"
}
response = requests.post(f"{BASE_URL}/api/scrape/listing", json=data)
result = response.json()

if result["success"]:
    print(f"商品标题: {result['data']['title']}")
    print(f"价格: {result['data']['price']}")
else:
    print(f"抓取失败: {result['error']}")

# 3. 获取评论数据
data = {
    "asin": "B08N5WRWNW",
    "country": "US",
    "max_pages": 2
}
response = requests.post(f"{BASE_URL}/api/scrape/reviews", json=data)
result = response.json()

if result["success"]:
    reviews = result['data']['reviews']
    print(f"获取到 {len(reviews)} 条评论")
```

### cURL 示例

```bash
# 健康检查
curl -X GET http://localhost:8080/health

# 获取商品详情
curl -X POST http://localhost:8080/api/scrape/listing \
  -H "Content-Type: application/json" \
  -d '{"asin": "B08N5WRWNW", "country": "US"}'

# 获取评论数据
curl -X POST http://localhost:8080/api/scrape/reviews \
  -H "Content-Type: application/json" \
  -d '{"asin": "B08N5WRWNW", "country": "US", "max_pages": 2}'
```

## 测试工具

### 使用测试脚本

运行提供的测试脚本：

```bash
python examples/yuwen_scraper_api_usage.py
```

该脚本会自动测试所有API接口功能，包括：
- API健康检查
- 配置接口测试
- 各种抓取功能测试
- 批量处理测试

## 响应格式

所有API接口都使用统一的响应格式：

```json
{
  "success": true,           // 操作是否成功
  "data": {...},            // 成功时的数据内容
  "error": null,            // 失败时的错误信息
  "scraped_at": "...",      // 响应时间戳
  "execution_time": 15.67   // 执行时间（秒）
}
```

## 错误处理

### 常见错误类型

1. **参数验证错误**
   - 状态码: 422
   - 原因: 请求参数格式不正确

2. **业务逻辑错误**
   - 状态码: 200
   - `success`: false
   - 原因: 爬取过程中遇到的业务问题

3. **服务器错误**
   - 状态码: 500
   - 原因: 服务器内部错误

### 错误响应示例

```json
{
  "success": false,
  "data": null,
  "error": "抓取商品详情失败: 网络连接超时",
  "scraped_at": "2024-01-15T10:30:00.123456",
  "execution_time": 30.0
}
```

## 配置说明

### 默认配置

API 使用以下默认配置，简化了调用复杂度：

```python
DEFAULT_CONFIG = {
    'account_id': None,      # 使用默认账号
    'proxy_config': None,    # 使用默认代理配置
    'headless': True         # 默认无头模式运行
}
```

### 支持的国家代码

- `US`: 美国 (amazon.com)
- `UK`: 英国 (amazon.co.uk)
- `DE`: 德国 (amazon.de)
- `FR`: 法国 (amazon.fr)
- `IT`: 意大利 (amazon.it)
- `ES`: 西班牙 (amazon.es)
- `CA`: 加拿大 (amazon.ca)
- `JP`: 日本 (amazon.co.jp)
- `MX`: 墨西哥 (amazon.com.mx)
- `IN`: 印度 (amazon.in)

## 性能建议

1. **合理设置页数限制**: 避免一次抓取过多页面
2. **使用批量接口**: 多个商品时优先使用批量接口
3. **监控执行时间**: 关注 `execution_time` 字段优化性能
4. **错误重试**: 对失败的请求实现合理的重试机制

## 部署建议

### 生产环境部署

```bash
# 使用 gunicorn 部署
pip install gunicorn
gunicorn controller.yuwen_scraper_fastapi:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8080

# 或使用 uvicorn
uvicorn controller.yuwen_scraper_fastapi:app --host 0.0.0.0 --port 8080 --workers 4
```

### Docker 部署

```dockerfile
FROM python:3.9

WORKDIR /app
COPY requirements/ requirements/
RUN pip install -r requirements/requirements.txt

COPY . .
EXPOSE 8080

CMD ["uvicorn", "controller.yuwen_scraper_fastapi:app", "--host", "0.0.0.0", "--port", "8080"]
```

## 故障排除

### 常见问题

1. **服务无法启动**
   - 检查 `yuwen_scraper` 包是否正确安装
   - 确认端口 8080 是否被占用

2. **抓取失败**
   - 检查网络连接
   - 确认目标ASIN是否存在
   - 查看错误日志获取详细信息

3. **性能问题**
   - 适当调整抓取页数
   - 考虑使用代理配置
   - 监控系统资源使用情况

### 日志查看

API 会输出详细的日志信息，包括：
- 请求开始和结束时间
- 执行时间统计
- 错误详情和堆栈信息

## 开发和贡献

### 扩展API功能

在 `controller/yuwen_scraper_fastapi.py` 中添加新的接口：

```python
@app.post("/api/scrape/custom", response_model=ScrapingResponse)
async def custom_scraping(params: CustomParams):
    # 自定义抓取逻辑
    pass
```

### 修改默认配置

根据需要调整 `DEFAULT_CONFIG` 字典中的配置项。

## 许可证

本项目遵循项目根目录的许可证条款。 