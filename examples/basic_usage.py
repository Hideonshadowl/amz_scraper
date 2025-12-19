#!/usr/bin/env python
# -*- coding: utf-8 -*-

"""
yuwen_scraper 基本使用示例

演示如何使用yuwen_scraper包的4个主要功能
"""

import json
import time
import sys
import os

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

import yuwen_scraper
from yuwen_scraper.exceptions import ScraperError

# 全局配置：是否使用无头模式（不显示浏览器界面）
HEADLESS_MODE = False  # 设为 False 可以看到浏览器界面

# 结果文件保存目录
RESULT_DIR = os.path.join(project_root, 'result_docs')
os.makedirs(RESULT_DIR, exist_ok=True)  # 自动创建目录


def example_get_listing():
    """示例：获取商品详情"""
    print("=" * 60)
    print("示例 1: 获取商品详情")
    print("=" * 60)
    
    try:
        # 获取一个耳机产品的详情
        asin = "B081ZY1LHV"  # 示例ASIN
        print(f"正在获取ASIN {asin} 的商品详情...")
        
        listing_data = yuwen_scraper.get_listing(
            asin=asin,
            country="US",
            headless=HEADLESS_MODE
        )
        
        print(f"✅ 成功获取商品详情:")
        print(f"  标题: {listing_data.get('title', 'N/A')}")
        print(f"  品牌: {listing_data.get('brand', 'N/A')}")
        print(f"  当前价格: ${listing_data.get('current_price', 'N/A')}")
        print(f"  原价: ${listing_data.get('list_price', 'N/A')}")
        print(f"  评分: {listing_data.get('star_rating', 'N/A')}/5.0")
        print(f"  评论数: {listing_data.get('ratings_count', 'N/A')}")
        print(f"  库存状态: {listing_data.get('availability', 'N/A')}")
        
        # 保存结果
        result_file = os.path.join(RESULT_DIR, f"listing_{asin}.json")
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(listing_data, f, ensure_ascii=False, indent=2, default=str)
        print(f"📁 结果已保存到 {result_file}")
        
    except ScraperError as e:
        print(f"❌ 爬取错误: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")


def example_get_reviews():
    """示例：获取评论数据"""
    print("\n" + "=" * 60)
    print("示例 2: 获取评论数据")
    print("=" * 60)
    
    try:
        asin = "B0DS92YKZL"  # 示例ASIN（与商品详情使用相同的有效ASIN）
        print(f"正在获取ASIN {asin} 的评论数据...")
        
        reviews_data = yuwen_scraper.get_reviews(
            asin=asin,
            country="US",
            max_pages=3,  # 限制页数以节省时间
            headless=HEADLESS_MODE
        )
        
        print(f"✅ 成功获取评论数据:")
        print(f"  总评论数: {reviews_data.get('total_reviews', 'N/A')}")
        print(f"  平均评分: {reviews_data.get('average_rating', 'N/A')}/5.0")
        print(f"  本次爬取评论数: {len(reviews_data.get('reviews', []))}")
        print(f"  爬取页数: {reviews_data.get('pagination', {}).get('pages_scraped', 'N/A')}")
        
        # 显示前3条评论
        reviews = reviews_data.get('reviews', [])
        if reviews:
            print(f"\n📝 前3条评论:")
            for i, review in enumerate(reviews[:3], 1):
                print(f"    {i}. 评分: {review.get('rating', 'N/A')}/5")
                print(f"       标题: {review.get('title', 'N/A')[:50]}...")
                print(f"       作者: {review.get('author', 'N/A')}")
                print(f"       日期: {review.get('date', 'N/A')}")
                print()
        
        # 保存结果
        result_file = os.path.join(RESULT_DIR, f"reviews_{asin}.json")
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(reviews_data, f, ensure_ascii=False, indent=2, default=str)
        print(f"📁 结果已保存到 {result_file}")
        
    except ScraperError as e:
        print(f"❌ 爬取错误: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")


def example_get_bsr():
    """示例：获取BSR排名"""
    print("\n" + "=" * 60)
    print("示例 3: 获取BSR排名")
    print("=" * 60)
    
    try:
        category_id = "8627079011"  # 示例类目ID
        print(f"正在获取类目 {category_id} 的BSR排名...")
        
        bsr_data = yuwen_scraper.get_bsr(
            category_id=category_id,
            country="US",
            max_pages=1,  # 限制页数
            headless=HEADLESS_MODE
        )
        
        print(f"✅ 成功获取BSR数据:")
        print(f"  类目名称: {bsr_data.get('category_name', 'N/A')}")
        print(f"  类目ID: {bsr_data.get('category_id', 'N/A')}")
        print(f"  本次爬取产品数: {len(bsr_data.get('rankings', []))}")
        print(f"  爬取页数: {bsr_data.get('pagination', {}).get('pages_scraped', 'N/A')}")
        
        # 显示TOP 5产品
        rankings = bsr_data.get('rankings', [])
        if rankings:
            print(f"\n🏆 TOP 5 产品:")
            for i, product in enumerate(rankings[:5], 1):
                print(f"    {i}. 排名: #{product.get('rank', 'N/A')}")
                print(f"       ASIN: {product.get('asin', 'N/A')}")
                print(f"       标题: {product.get('title', 'N/A')[:50]}...")
                print(f"       价格: ${product.get('price', 'N/A')}")
                print(f"       评分: {product.get('rating', 'N/A')}")
                print()
        
        # 保存结果
        result_file = os.path.join(RESULT_DIR, f"bsr_{category_id}.json")
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(bsr_data, f, ensure_ascii=False, indent=2, default=str)
        print(f"📁 结果已保存到 {result_file}")
        
    except ScraperError as e:
        print(f"❌ 爬取错误: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")


def example_get_search_ranking():
    """示例：获取搜索排名"""
    print("\n" + "=" * 60)
    print("示例 4: 获取搜索排名")
    print("=" * 60)
    
    try:
        keyword = "wireless earbuds"
        print(f"正在搜索关键词 '{keyword}' 的排名...")
        
        search_data = yuwen_scraper.get_search_ranking(
            keyword=keyword,
            country="US",
            max_pages=2,  # 限制页数
            headless=HEADLESS_MODE
        )
        
        print(f"✅ 成功获取搜索排名:")
        print(f"  搜索关键词: {search_data.get('keyword', 'N/A')}")
        print(f"  总结果数: {search_data.get('total_results', 'N/A')}")
        print(f"  本次爬取产品数: {len(search_data.get('results', []))}")
        print(f"  爬取页数: {search_data.get('pagination', {}).get('pages_scraped', 'N/A')}")
        
        # 显示前5个搜索结果
        results = search_data.get('results', [])
        if results:
            print(f"\n🔍 前5个搜索结果:")
            for i, product in enumerate(results[:5], 1):
                print(f"    {i}. 排名: #{product.get('rank', 'N/A')}")
                print(f"       ASIN: {product.get('asin', 'N/A')}")
                print(f"       标题: {product.get('title', 'N/A')[:50]}...")
                print(f"       价格: ${product.get('price', 'N/A')}")
                print(f"       广告: {'是' if product.get('sponsored') else '否'}")
                print()
        
        # 保存结果
        keyword_safe = keyword.replace(' ', '_')
        result_file = os.path.join(RESULT_DIR, f"search_{keyword_safe}.json")
        with open(result_file, 'w', encoding='utf-8') as f:
            json.dump(search_data, f, ensure_ascii=False, indent=2, default=str)
        print(f"📁 结果已保存到 {result_file}")
        
    except ScraperError as e:
        print(f"❌ 爬取错误: {e}")
    except Exception as e:
        print(f"❌ 未知错误: {e}")


def main():
    """主函数"""
    print("🚀 yuwen_scraper 基本使用示例")
    print("本示例将演示4个主要功能的基本用法")
    print("注意: 实际运行需要配置好浏览器环境和代理（如果需要）\n")
    
    # 检查包是否正确导入
    try:
        print(f"📦 yuwen_scraper 版本: {yuwen_scraper.__version__}")
    except:
        print("📦 yuwen_scraper 包已导入")
    
    print("⚠️  警告: 以下示例使用真实的Amazon网站，请合理控制请求频率！\n")
    
    # 让用户选择要运行的示例
    while True:
        print("\n请选择要运行的示例:")
        print("1. 获取商品详情 (get_listing)")
        print("2. 获取评论数据 (get_reviews)")
        print("3. 获取BSR排名 (get_bsr)")
        print("4. 获取搜索排名 (get_search_ranking)")
        print("5. 运行所有示例")
        print("0. 退出")
        
        choice = input("\n请输入选择 (0-5): ").strip()
        
        if choice == '0':
            print("👋 再见!")
            break
        elif choice == '1':
            example_get_listing()
        elif choice == '2':
            example_get_reviews()
        elif choice == '3':
            example_get_bsr()
        elif choice == '4':
            example_get_search_ranking()
        elif choice == '5':
            print("🔄 运行所有示例...")
            example_get_listing()
            time.sleep(5)  # 等待间隔
            example_get_reviews()
            time.sleep(5)
            example_get_bsr()
            time.sleep(5)
            example_get_search_ranking()
            print("\n✅ 所有示例运行完成!")
        else:
            print("❌ 无效选择，请重试")


if __name__ == '__main__':
    main()   