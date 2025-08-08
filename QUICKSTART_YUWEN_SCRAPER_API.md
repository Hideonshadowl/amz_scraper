# Yuwen Scraper API 快速开始指南

## 🎯 概述

这是一个为 `yuwen_scraper` 包创建的独立 FastAPI 控制器，让你可以通过简单的 HTTP API 调用来使用所有 Amazon 数据爬虫功能。

**主要优势**：
- ✅ **极简设计**：只需传入 ASIN、country 等业务参数
- ✅ **自动配置**：account_id、proxy_config、headless 等复杂配置自动处理
- ✅ **统一响应**：所有接口使用相同的响应格式
- ✅ **完整文档**：自动生成的 Swagger API 文档

## 🚀 快速启动

### 1. 环境准备

确保你在项目的虚拟环境中：

```bash
# 激活虚拟环境
source venv/bin/activate

# 确认 yuwen_scraper 包已安装
python3 -c "import yuwen_scraper; print(f'✅ yuwen_scraper version: {yuwen_scraper.__version__}')"
```

如果包未安装，运行：
```bash
pip install -e .
```

### 2. 启动API服务

**方式一：使用启动脚本（推荐）**
```bash
python3 start_yuwen_scraper_api.py
```

**方式二：直接启动**
```bash
python3 -m uvicorn controller.yuwen_scraper_fastapi:app --host 0.0.0.0 --port 8080 --reload
```

启动成功后，你会看到类似输出：
```
INFO:     Uvicorn running on http://0.0.0.0:8080 (Press CTRL+C to quit)
INFO:     Started reloader process [12345] using statreload
INFO:     Started server process [12346]
INFO:     Waiting for application startup.
INFO:     Application startup complete.
```

### 3. 验证服务

打开新的终端，测试API是否正常：

```bash
# 健康检查
curl http://localhost:8080/health

# 应该返回：
# {"status":"healthy","timestamp":"2024-01-15T10:30:00.123456","version":"1.0.0"}

# 获取支持的国家列表
curl http://localhost:8080/api/config/countries

# 应该返回：
# ["US","UK","DE","FR","IT","ES","CA","JP","MX","IN"]
```

### 4. 访问API文档

服务启动后，访问以下地址：

- **Swagger UI**: http://localhost:8080/docs
- **ReDoc**: http://localhost:8080/redoc
- **API根路径**: http://localhost:8080/

## 📋 API 接口使用

### 基础接口

#### 获取服务状态
```bash
curl http://localhost:8080/health
```

#### 获取支持的国家代码
```bash
curl http://localhost:8080/api/config/countries
```

#### 获取默认配置
```bash
curl http://localhost:8080/api/config/default
```

### 爬虫功能接口

#### 1. 商品详情抓取

```bash
curl -X POST http://localhost:8080/api/scrape/listing \
  -H "Content-Type: application/json" \
  -d '{
    "asin": "B08N5WRWNW",
    "country": "US"
  }'
```

**Python 调用示例**：
```python
import requests

response = requests.post("http://localhost:8080/api/scrape/listing", json={
    "asin": "B07ZRC6717",
    "country": "US"
})

result = response.json()
if result["success"]:
    print(f"商品标题: {result['data']['title']}")
    print(f"价格: {result['data']['price']}")
    print(f"评分: {result['data']['ratings']['average']}")
else:
    print(f"抓取失败: {result['error']}")
```

#### 2. 评论数据抓取

```bash
curl -X POST http://localhost:8080/api/scrape/reviews \
  -H "Content-Type: application/json" \
  -d '{
    "asin": "B07ZRC6717",
    "country": "US",
    "max_pages": 5
  }'
```

#### 3. BSR排名抓取

```bash
curl -X POST http://localhost:8080/api/scrape/bsr \
  -H "Content-Type: application/json" \
  -d '{
    "category_id": "6810564011",
    "country": "US"
  }'
```

#### 4. 搜索排名抓取

```bash
curl -X POST http://localhost:8080/api/scrape/search \
  -H "Content-Type: application/json" \
  -d '{
    "keyword": "wireless earbuds",
    "country": "US",
    "max_pages": 3
  }'
```

#### 5. 批量商品抓取

```bash
curl -X POST "http://localhost:8080/api/scrape/batch/listings?country=US" \
  -H "Content-Type: application/json" \
  -d '["B08N5WRWNW", "B07Q7LYQZV"]'
```

## 🧪 运行测试

项目提供了完整的测试脚本：

```bash
python3 examples/yuwen_scraper_api_usage.py
```

这个脚本会：
1. 测试API健康状况
2. 测试配置接口
3. 询问是否进行实际抓取测试
4. 测试所有爬虫功能

## 📊 响应格式

所有API接口都使用统一的响应格式：

```json
{
  "success": true,           // 操作是否成功
  "data": {...},            // 成功时的数据内容
  "error": null,            // 失败时的错误信息
  "scraped_at": "2024-01-15T10:30:00.123456",  // 响应时间戳
  "execution_time": 15.67   // 执行时间（秒）
}
```

**成功响应示例**：
```json
{
  "success": true,
  "data": {
    "asin": "B08N5WRWNW",
    "title": "Echo Dot (4th Gen) | Smart speaker with Alexa | Charcoal",
    "price": "$49.99",
    "availability": "In Stock",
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

**失败响应示例**：
```json
{
  "success": false,
  "data": null,
  "error": "抓取商品详情失败: 网络连接超时",
  "scraped_at": "2024-01-15T10:30:00.123456",
  "execution_time": 30.0
}
```

## ⚙️ 配置说明

### 默认配置

API 自动使用以下默认配置，你无需手动设置：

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

## 💡 使用技巧

### 1. 批量处理
当需要抓取多个商品时，优先使用批量接口：
```python
import requests

# 批量抓取
asin_list = ["B08N5WRWNW", "B07Q7LYQZV", "B08P6NHZ7Y"]
response = requests.post(
    "http://localhost:8080/api/scrape/batch/listings",
    params={"country": "US"},
    json=asin_list
)
```

### 2. 错误处理
始终检查响应的 `success` 字段：
```python
result = response.json()
if result["success"]:
    # 处理成功的数据
    data = result["data"]
else:
    # 处理错误
    print(f"错误: {result['error']}")
```

### 3. 性能监控
使用 `execution_time` 字段监控性能：
```python
if result["execution_time"] > 60:
    print(f"⚠️ 抓取时间较长: {result['execution_time']:.2f}秒")
```

### 4. 合理设置页数
避免一次抓取过多页面：
```python
# 评论抓取建议不超过10页
{"asin": "B08N5WRWNW", "country": "US", "max_pages": 10}

# 搜索排名建议不超过5页
{"keyword": "wireless earbuds", "country": "US", "max_pages": 5}
```

## 🔧 故障排除

### 常见问题

1. **服务无法启动**
   ```bash
   # 检查端口是否被占用
   lsof -i :8080
   
   # 检查 yuwen_scraper 包是否安装
   python3 -c "import yuwen_scraper; print('OK')"
   ```

2. **抓取失败**
   - 检查网络连接
   - 确认ASIN是否存在
   - 查看API响应的错误信息

3. **性能问题**
   - 适当调整抓取页数
   - 避免频繁请求
   - 监控系统资源

### 查看日志
API会输出详细日志，包括：
- 请求开始和结束时间
- 执行时间统计
- 错误详情

```bash
# 启动时显示详细日志
python3 start_yuwen_scraper_api.py
```

## 🚀 高级用法

### 1. 集成到你的项目

```python
import requests
import asyncio

class YuwenScraperClient:
    def __init__(self, base_url="http://localhost:8080"):
        self.base_url = base_url
    
    def get_listing(self, asin, country="US"):
        response = requests.post(f"{self.base_url}/api/scrape/listing", json={
            "asin": asin,
            "country": country
        })
        return response.json()
    
    def get_reviews(self, asin, country="US", max_pages=5):
        response = requests.post(f"{self.base_url}/api/scrape/reviews", json={
            "asin": asin,
            "country": country,
            "max_pages": max_pages
        })
        return response.json()

# 使用示例
client = YuwenScraperClient()
result = client.get_listing("B08N5WRWNW")
```

### 2. 异步处理

```python
import asyncio
import aiohttp

async def fetch_listing(session, asin, country="US"):
    async with session.post(
        "http://localhost:8080/api/scrape/listing",
        json={"asin": asin, "country": country}
    ) as response:
        return await response.json()

async def batch_fetch(asin_list):
    async with aiohttp.ClientSession() as session:
        tasks = [fetch_listing(session, asin) for asin in asin_list]
        results = await asyncio.gather(*tasks)
        return results

# 使用
asyncio.run(batch_fetch(["B08N5WRWNW", "B07Q7LYQZV"]))
```

## 📚 更多资源

- **完整API文档**: [docs/YUWEN_SCRAPER_API.md](docs/YUWEN_SCRAPER_API.md)
- **API接口文档**: http://localhost:8080/docs (服务启动后)
- **项目文档**: [docs/README.md](docs/README.md)

## 🎉 总结

通过这个 FastAPI 控制器，你现在可以：

1. ✅ **简单调用**：只需传入 ASIN、country 等业务参数
2. ✅ **无需配置**：复杂的代理、账号配置自动处理
3. ✅ **标准接口**：RESTful API 设计，易于集成
4. ✅ **完整文档**：自动生成的 Swagger 文档
5. ✅ **错误处理**：统一的错误响应格式
6. ✅ **性能监控**：每个请求的执行时间记录

现在就开始使用吧！🚀 