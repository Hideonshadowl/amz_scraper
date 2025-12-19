"""
yuwen_scraper - Amazon数据爬虫包

统一封装Amazon ASIN listing、review、BSR、搜索排名等爬虫功能。

主要功能:
- get_listing: 获取ASIN商品详情数据
- get_reviews: 获取ASIN评论数据  
- get_bsr: 获取BSR排名数据
- get_search_ranking: 获取关键词搜索排名数据
"""

__version__ = "1.0.0"
__author__ = "yuwen-scraper-team"

import logging
from typing import Optional, Dict, Any

# 配置日志
logger = logging.getLogger(__name__)

# 导入各模块（延迟导入避免循环依赖）
def get_listing(
    asin: str, 
    country: str = "US", 
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    获取Amazon ASIN商品详情数据
    
    Args:
        asin: Amazon商品ASIN码
        country: 国家代码 (US, UK, DE, FR, IT, ES, CA, JP, MX, IN)
        account_id: 可选的账号ID，用于多账号轮换
        proxy_config: 可选的代理配置
        headless: 是否无头模式，None时根据环境自动判断
        **kwargs: 其他可选参数
        
    Returns:
        dict: 包含商品详情的字典
        {
            'asin': str,
            'title': str,
            'price': str,
            'availability': str,
            'images': List[str],
            'features': List[str],
            'description': str,
            'variants': List[Dict],
            'seller_info': Dict,
            'ratings': Dict,
            'country': str,
            'scraped_at': str
        }
        
    Raises:
        ScraperError: 爬取过程中的错误
        ValueError: 参数验证错误
    """
    from .scraping.listing import scrape_listing
    return scrape_listing(asin, country, account_id, proxy_config, headless, **kwargs)


def get_reviews(
    asin: str,
    country: str = "US", 
    max_pages: int = 10,
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    获取Amazon ASIN评论数据
    
    Args:
        asin: Amazon商品ASIN码
        country: 国家代码
        max_pages: 最大抓取页数
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        dict: 包含评论数据的字典
        {
            'asin': str,
            'total_reviews': int,
            'average_rating': float,
            'reviews': List[Dict],
            'pagination': Dict,
            'country': str,
            'scraped_at': str
        }
        
    每个review包含:
        {
            'review_id': str,
            'author': str,
            'rating': int,
            'title': str,
            'content': str,
            'date': str,
            'verified_purchase': bool,
            'helpful_votes': int
        }
    """
    from .scraping.reviews import scrape_reviews
    return scrape_reviews(asin, country, max_pages, account_id, proxy_config, headless, **kwargs)


def get_bsr(
    category_id: str,
    country: str = "US",
    max_pages: int = 2,
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    获取Amazon BSR (Best Sellers Rank) 数据
    
    Args:
        category_id: Amazon类目ID
        country: 国家代码
        max_pages: 最大爬取页数，默认2页
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        dict: 包含BSR数据的字典
        {
            'category_id': str,
            'category_name': str,
            'rankings': List[Dict],
            'country': str,
            'scraped_at': str
        }
        
    每个ranking包含:
        {
            'rank': int,
            'asin': str,
            'title': str,
            'price': str,
            'rating': float,
            'review_count': int,
            'image_url': str
        }
    """
    from .scraping.bsr import scrape_bsr
    return scrape_bsr(category_id, country, max_pages, account_id, proxy_config, headless, **kwargs)


def get_search_ranking(
    keyword: str,
    country: str = "US",
    max_pages: int = 5,
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    获取关键词搜索排名数据
    
    Args:
        keyword: 搜索关键词
        country: 国家代码
        max_pages: 最大搜索页数
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        dict: 包含搜索排名数据的字典
        {
            'keyword': str,
            'total_results': int,
            'results': List[Dict],
            'country': str,
            'scraped_at': str
        }
        
    每个result包含:
        {
            'rank': int,
            'asin': str,
            'title': str,
            'price': str,
            'rating': float,
            'review_count': int,
            'image_url': str,
            'sponsored': bool,
            'page': int,
            'position': int
        }
    """
    from .scraping.search import scrape_search_ranking
    return scrape_search_ranking(keyword, country, max_pages, account_id, proxy_config, headless, **kwargs)


# 公开的API
__all__ = [
    'get_listing',
    'get_reviews', 
    'get_bsr',
    'get_search_ranking'
] 