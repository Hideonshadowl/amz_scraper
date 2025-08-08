#!/usr/bin/env python3
"""
Yuwen Scraper API 使用示例

展示如何通过HTTP请求调用 Yuwen Scraper API 接口。
"""

import requests
import json
from typing import Dict, Any

# API基础URL
BASE_URL = "http://localhost:8080"

def test_api_health():
    """测试API健康状况"""
    print("=== 测试API健康状况 ===")
    try:
        response = requests.get(f"{BASE_URL}/health")
        if response.status_code == 200:
            data = response.json()
            print(f"✅ API状态: {data['status']}")
            print(f"📅 时间戳: {data['timestamp']}")
            print(f"🔢 版本: {data['version']}")
        else:
            print(f"❌ API健康检查失败: {response.status_code}")
    except Exception as e:
        print(f"❌ 连接API失败: {e}")
    print()

def test_listing_scraping():
    """测试商品详情抓取"""
    print("=== 测试商品详情抓取 ===")
    try:
        # 准备请求数据
        data = {
            "asin": "B08N5WRWNW",  # 示例ASIN
            "country": "US"
        }
        
        response = requests.post(f"{BASE_URL}/api/scrape/listing", json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result["success"]:
                print(f"✅ 抓取成功")
                print(f"⏱️ 执行时间: {result['execution_time']:.2f}秒")
                print(f"🛍️ 商品标题: {result['data'].get('title', '未获取到')[:50]}...")
                print(f"💰 价格: {result['data'].get('price', '未获取到')}")
                print(f"⭐ 评分: {result['data'].get('ratings', {}).get('average', '未获取到')}")
            else:
                print(f"❌ 抓取失败: {result['error']}")
        else:
            print(f"❌ 请求失败: {response.status_code}")
    except Exception as e:
        print(f"❌ 测试商品详情抓取失败: {e}")
    print()

def test_reviews_scraping():
    """测试评论抓取"""
    print("=== 测试评论抓取 ===")
    try:
        # 准备请求数据
        data = {
            "asin": "B08N5WRWNW",  # 示例ASIN
            "country": "US",
            "max_pages": 2
        }
        
        response = requests.post(f"{BASE_URL}/api/scrape/reviews", json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result["success"]:
                print(f"✅ 抓取成功")
                print(f"⏱️ 执行时间: {result['execution_time']:.2f}秒")
                print(f"📊 总评论数: {result['data'].get('total_reviews', '未获取到')}")
                print(f"⭐ 平均评分: {result['data'].get('average_rating', '未获取到')}")
                reviews = result['data'].get('reviews', [])
                print(f"📝 本次抓取评论数: {len(reviews)}")
                if reviews:
                    print(f"🔍 第一条评论标题: {reviews[0].get('title', '无标题')[:30]}...")
            else:
                print(f"❌ 抓取失败: {result['error']}")
        else:
            print(f"❌ 请求失败: {response.status_code}")
    except Exception as e:
        print(f"❌ 测试评论抓取失败: {e}")
    print()

def test_search_ranking():
    """测试搜索排名抓取"""
    print("=== 测试搜索排名抓取 ===")
    try:
        # 准备请求数据
        data = {
            "keyword": "wireless earbuds",
            "country": "US",
            "max_pages": 2
        }
        
        response = requests.post(f"{BASE_URL}/api/scrape/search", json=data)
        
        if response.status_code == 200:
            result = response.json()
            if result["success"]:
                print(f"✅ 抓取成功")
                print(f"⏱️ 执行时间: {result['execution_time']:.2f}秒")
                print(f"🔍 关键词: {result['data'].get('keyword', '未获取到')}")
                print(f"📊 总结果数: {result['data'].get('total_results', '未获取到')}")
                results = result['data'].get('results', [])
                print(f"📝 本次抓取结果数: {len(results)}")
                if results:
                    print(f"🥇 排名第一的商品: {results[0].get('title', '无标题')[:30]}...")
                    print(f"💰 价格: {results[0].get('price', '未获取到')}")
            else:
                print(f"❌ 抓取失败: {result['error']}")
        else:
            print(f"❌ 请求失败: {response.status_code}")
    except Exception as e:
        print(f"❌ 测试搜索排名抓取失败: {e}")
    print()

def test_batch_listings():
    """测试批量商品详情抓取"""
    print("=== 测试批量商品详情抓取 ===")
    try:
        # 准备请求数据
        asin_list = ["B08N5WRWNW", "B07Q7LYQZV"]  # 示例ASIN列表
        params = {
            "asin_list": asin_list,
            "country": "US"
        }
        
        response = requests.post(f"{BASE_URL}/api/scrape/batch/listings", params=params)
        
        if response.status_code == 200:
            results = response.json()
            print(f"✅ 批量抓取完成")
            print(f"📊 处理商品数: {len(results)}")
            
            success_count = sum(1 for r in results if r["success"])
            print(f"✅ 成功: {success_count}")
            print(f"❌ 失败: {len(results) - success_count}")
            
            for i, result in enumerate(results):
                if result["success"]:
                    title = result['data'].get('title', '无标题')[:30]
                    print(f"  {i+1}. ✅ {asin_list[i]}: {title}...")
                else:
                    print(f"  {i+1}. ❌ {asin_list[i]}: {result['error']}")
        else:
            print(f"❌ 请求失败: {response.status_code}")
    except Exception as e:
        print(f"❌ 测试批量抓取失败: {e}")
    print()

def test_config_endpoints():
    """测试配置接口"""
    print("=== 测试配置接口 ===")
    try:
        # 获取支持的国家列表
        response = requests.get(f"{BASE_URL}/api/config/countries")
        if response.status_code == 200:
            countries = response.json()
            print(f"🌍 支持的国家: {', '.join(countries)}")
        
        # 获取默认配置
        response = requests.get(f"{BASE_URL}/api/config/default")
        if response.status_code == 200:
            config = response.json()
            print(f"⚙️ 默认配置:")
            for key, value in config.items():
                print(f"  - {key}: {value}")
        
    except Exception as e:
        print(f"❌ 测试配置接口失败: {e}")
    print()

def main():
    """运行所有测试"""
    print("🚀 开始测试 Yuwen Scraper API")
    print("=" * 50)
    
    # 测试API健康状况
    test_api_health()
    
    # 测试配置接口
    test_config_endpoints()
    
    # 询问用户是否继续进行实际抓取测试
    print("⚠️  接下来的测试将进行实际的网页抓取，可能需要较长时间。")
    user_input = input("是否继续进行抓取测试？(y/N): ").strip().lower()
    
    if user_input in ['y', 'yes']:
        print("\n📊 开始抓取测试...")
        
        # 测试商品详情抓取
        test_listing_scraping()
        
        # 测试评论抓取
        test_reviews_scraping()
        
        # 测试搜索排名抓取
        test_search_ranking()
        
        # 测试批量抓取
        test_batch_listings()
        
    print("✅ 所有测试完成！")

if __name__ == "__main__":
    main() 