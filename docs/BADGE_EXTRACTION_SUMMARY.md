# Amazon Badge信息提取功能文档

## 概述

本文档描述了为Amazon ASIN listing爬虫新增的badge信息提取功能。该功能可以识别和提取Amazon产品页面上的各种badge标识，如"Amazon's Choice"、"Best Seller"等。

## 新增的JSON字段

### 1. 主要badge信息字段

```json
{
  "badge_info": {
    "badges": [
      {
        "type": "amazon_choice",
        "text": "Amazon's Choice",
        "category": null
      },
      {
        "type": "best_seller",
        "text": "#1 Best Seller",
        "category": "Electronics"
      }
    ],
    "amazon_choice": true,
    "best_seller": true,
    "amazon_recommended": false
  }
}
```

### 2. 便捷访问字段

```json
{
  "badges": [
    {
      "type": "amazon_choice",
      "text": "Amazon's Choice",
      "category": null
    }
  ],
  "amazon_choice": true,
  "best_seller": false,
  "amazon_recommended": false
}
```

## 字段详细说明

### badge_info 对象

| 字段名 | 类型 | 描述 |
|--------|------|------|
| `badges` | Array | 所有发现的badge信息数组 |
| `amazon_choice` | Boolean | 是否有Amazon's Choice标识 |
| `best_seller` | Boolean | 是否有Best Seller标识 |
| `amazon_recommended` | Boolean | 是否有Amazon Recommended标识 |

### badges 数组中的对象

| 字段名 | 类型 | 描述 |
|--------|------|------|
| `type` | String | Badge类型标识符 |
| `text` | String | 页面上显示的原始badge文本 |
| `category` | String/null | Badge所属类别（如果可获取） |

### 支持的Badge类型

| 类型标识符 | 描述 | 示例文本 |
|------------|------|----------|
| `amazon_choice` | Amazon's Choice标识 | "Amazon's Choice" |
| `best_seller` | Best Seller标识 | "#1 Best Seller", "Amazon Best Seller" |
| `amazon_recommended` | Amazon Recommended标识 | "Amazon Recommended" |
| `new_release` | 新品发布标识 | "New Release" |
| `limited_time` | 限时标识 | "Limited Time" |
| `deal` | 特价标识 | "Deal", "Special Deal" |
| `other` | 其他未分类的badge | 各种其他文本 |

## 完整数据结构示例

```json
{
  "asin": "B0BWDVQBW2",
  "title": "Sample Product Title",
  "brand": "Sample Brand",
  "current_price": 29.99,
  "list_price": 39.99,
  "star": 4.5,
  "ratings_count": 1234,
  
  // 新增的badge信息
  "badge_info": {
    "badges": [
      {
        "type": "amazon_choice",
        "text": "Amazon's Choice",
        "category": null
      },
      {
        "type": "best_seller",
        "text": "#1 Best Seller",
        "category": "Electronics"
      }
    ],
    "amazon_choice": true,
    "best_seller": true,
    "amazon_recommended": false
  },
  
  // 便捷访问字段
  "badges": [
    {
      "type": "amazon_choice",
      "text": "Amazon's Choice",
      "category": null
    },
    {
      "type": "best_seller",
      "text": "#1 Best Seller",
      "category": "Electronics"
    }
  ],
  "amazon_choice": true,
  "best_seller": true,
  "amazon_recommended": false,
  
  "scraped_at": "2024-01-15T10:30:00"
}
```

## 提取逻辑说明

### 1. Amazon's Choice Badge提取

- 目标HTML结构：`<div id="acBadge_feature_div" class="celwidget">`
- 提取逻辑：查找包含"choice"关键词的span标签文本
- 脚本数据：同时检查script标签中的`acState`数据

### 2. Best Seller Badge提取

- 目标选择器：
  - `span[id*="bestseller"]`
  - `span.a-badge-label[data-a-badge-color="sx-orange"]`
  - 包含"Best Seller"文本的span元素
- 提取逻辑：查找包含"best seller"关键词的文本

### 3. 其他Badge提取

- 通用选择器：
  - `span.a-badge-label`
  - `div[data-feature-name*="badge"]`
  - `div.a-badge-group span`
  - `span[class*="badge"]`
- 自动分类：根据文本内容自动判断badge类型

## 使用方法

### 1. 通过API调用

```python
# 使用现有的scrape_asin函数
from service.amazon_asin_service import scrape_asin

result = scrape_asin("B0BWDVQBW2", "US")
badge_info = result.get('badge_info', {})

# 检查是否有Amazon's Choice
if badge_info.get('amazon_choice', False):
    print("这个产品有Amazon's Choice标识")

# 获取所有badges
badges = badge_info.get('badges', [])
for badge in badges:
    print(f"Badge类型: {badge['type']}, 文本: {badge['text']}")
```

### 2. 通过REST API

```bash
# POST请求到/scrape_listing端点
curl -X POST "http://localhost:8000/scrape_listing" \
  -H "Content-Type: application/json" \
  -d '{"asins": ["B0BWDVQBW2"]}'
```

### 3. 通过任务队列

```python
from service.task_registry import execute_task

# 执行ASIN信息抓取任务
result = execute_task(
    "scrape_asin_info",
    {"B0BWDVQBW2": "US"}
)

# 从结果中获取badge信息
for product in result['scrapedProducts']:
    if product['amazon_choice']:
        print(f"ASIN {product['asin']} 有Amazon's Choice标识")
```

## 测试和验证

### 运行测试脚本

```bash
python test/test_badge_extraction.py
```

测试脚本会：
1. 显示badge数据格式文档
2. 提供实际ASIN测试选项
3. 展示完整的数据结构

### 验证要点

1. **badge_info对象完整性**：确保所有字段都存在
2. **类型识别准确性**：验证badge类型分类是否正确
3. **文本提取完整性**：确保原始文本被正确提取
4. **去重逻辑**：确保没有重复的badge

## 注意事项

1. **页面结构变化**：Amazon可能会更改页面结构，需要定期检查和更新提取逻辑
2. **性能影响**：badge提取会增加少量处理时间，但影响很小
3. **错误处理**：即使badge提取失败，也不会影响其他数据的提取
4. **国际化**：不同国家的Amazon网站可能有不同的badge文本

## 更新记录

- **2024-01-15**: 初始版本，支持Amazon's Choice和Best Seller badge提取
- **2024-01-15**: 添加其他常见badge类型支持
- **2024-01-15**: 完善错误处理和日志记录

## 联系信息

如有问题或建议，请联系开发团队。 