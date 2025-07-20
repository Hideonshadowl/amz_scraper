#!/usr/bin/env python3
"""
测试修复后的review爬取功能
"""

import json
from service.review_analysis.scrape_reviews_service import scrape_review_page_summary
from utils.logging_utils import get_logger

logger = get_logger(__name__)

def test_review_scraping():
    """测试review爬取功能"""
    logger.info("🚀 开始测试review爬取功能")
    
    # 测试ASINs - 包括您提到的德国ASIN
    test_asins = [
        "B0F4K6BVHT",  # 德国ASIN
        "B0CCKBWKW4"   # 美国ASIN
    ]
    
    # 测试德国站点
    logger.info("测试德国站点...")
    de_results = scrape_review_page_summary(["B0F4K6BVHT"], "DE")
    
    logger.info("德国站点结果:")
    for asin, result in de_results.items():
        if result.get('status') == 'success':
            rating_summary = result.get('rating_summary', {})
            reviews = result.get('first_page_reviews', [])
            
            logger.info(f"ASIN: {asin}")
            logger.info(f"评分: {rating_summary.get('overall_rating')}/5")
            logger.info(f"总评价数: {rating_summary.get('total_ratings')}")
            logger.info(f"首页评论数: {len(reviews)}")
            
            # 显示前3条评论
            for i, review in enumerate(reviews[:3], 1):
                is_foreign = review.get('is_foreign_review', False)
                foreign_flag = " (Foreign)" if is_foreign else ""
                logger.info(f"  评论{i}{foreign_flag}: {review.get('reviewer_name')} - {review.get('rating')}星")
                logger.info(f"    标题: {review.get('review_title')}")
                logger.info(f"    内容: {review.get('review_text')[:100]}...")
        else:
            logger.error(f"ASIN {asin} 爬取失败: {result.get('error_message')}")
    
    # 测试美国站点
    logger.info("\n测试美国站点...")
    us_results = scrape_review_page_summary(["B0CCKBWKW4"], "US")
    
    logger.info("美国站点结果:")
    for asin, result in us_results.items():
        if result.get('status') == 'success':
            rating_summary = result.get('rating_summary', {})
            reviews = result.get('first_page_reviews', [])
            
            logger.info(f"ASIN: {asin}")
            logger.info(f"评分: {rating_summary.get('overall_rating')}/5")
            logger.info(f"总评价数: {rating_summary.get('total_ratings')}")
            logger.info(f"首页评论数: {len(reviews)}")
            
            # 显示前3条评论
            for i, review in enumerate(reviews[:3], 1):
                is_foreign = review.get('is_foreign_review', False)
                foreign_flag = " (Foreign)" if is_foreign else ""
                logger.info(f"  评论{i}{foreign_flag}: {review.get('reviewer_name')} - {review.get('rating')}星")
                logger.info(f"    标题: {review.get('review_title')}")
                logger.info(f"    内容: {review.get('review_text')[:100]}...")
        else:
            logger.error(f"ASIN {asin} 爬取失败: {result.get('error_message')}")

if __name__ == "__main__":
    test_review_scraping() 