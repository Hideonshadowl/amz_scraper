"""
yuwen_scraper.scraping.listing - ASIN商品详情爬取模块

从service/amazon_asin_service.py重构而来，专注于单一ASIN的商品详情抓取。
"""

import os
import sys
import re
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional
from selenium import webdriver
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException
from bs4 import BeautifulSoup

# 添加项目根目录到Python路径
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

# 导入项目模块
from utils.throttle_utils import humanized_sleep
from utils.amazon_issue_utils import check_login_captcha_issues
from utils.html_backup_utils import save_asin_html_backup
from utils.task_monitor import record_task_screenshot_if_enabled

# 导入包内模块
from ..browser import create_driver, cleanup_driver
from ..config import get_country_domain, validate_country
from ..exceptions import ScraperError, ParseError, BrowserError

logger = logging.getLogger(__name__)


def extract_price_and_discount_info(driver: webdriver.Chrome, asin: str) -> Dict[str, Any]:
    """
    提取商品价格和折扣信息
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        
    Returns:
        dict: 价格和折扣信息
    """
    price_info = {}
    
    try:
        # 当前价格
        current_price = None
        price_selectors = [
            'span.a-price.priceToPay span.a-price-whole',
            'span.a-price-whole',
            '#priceblock_dealprice',
            '#priceblock_ourprice',
            '.a-price.a-text-price.a-size-medium.apexPriceToPay span.a-price-whole'
        ]
        
        for selector in price_selectors:
            try:
                price_element = driver.find_element(By.CSS_SELECTOR, selector)
                if price_element:
                    price_text = price_element.text.strip()
                    price_match = re.search(r'([\d,]+(?:\.\d{2})?)', price_text)
                    if price_match:
                        current_price = float(price_match.group(1).replace(',', ''))
                        logger.debug(f"ASIN {asin}: 找到当前价格 ${current_price}，使用选择器: {selector}")
                        break
            except:
                continue
                
        price_info['current_price'] = current_price
        
        # 原价（划线价格）
        list_price = None
        try:
            list_price_element = driver.find_element(By.CSS_SELECTOR, 'span.a-price.a-text-price span.a-price-whole')
            if list_price_element:
                price_text = list_price_element.text.strip()
                price_match = re.search(r'([\d,]+(?:\.\d{2})?)', price_text)
                if price_match:
                    list_price = float(price_match.group(1).replace(',', ''))
                    logger.debug(f"ASIN {asin}: 找到原价 ${list_price}")
        except:
            pass
            
        price_info['list_price'] = list_price
        
        # 计算折扣
        if current_price and list_price and list_price > current_price:
            discount_amount = list_price - current_price
            discount_percentage = (discount_amount / list_price) * 100
            price_info['discount_amount'] = discount_amount
            price_info['discount_percentage'] = round(discount_percentage, 2)
        else:
            price_info['discount_amount'] = None
            price_info['discount_percentage'] = None
            
        # 可用性状态
        try:
            availability_element = driver.find_element(By.ID, "availability")
            availability_text = availability_element.text.strip()
            price_info['availability'] = availability_text
        except:
            price_info['availability'] = None
            
    except Exception as e:
        logger.warning(f"ASIN {asin}: 提取价格信息时出错: {e}")
        
    return price_info


def extract_basic_product_info(driver: webdriver.Chrome, asin: str) -> Dict[str, Any]:
    """
    提取基本商品信息
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        
    Returns:
        dict: 基本商品信息
    """
    product_data = {'asin': asin}
    
    # 标题
    try:
        title_element = driver.find_element(By.ID, "productTitle")
        product_data['title'] = title_element.text.strip()
    except:
        logger.warning(f"ASIN {asin}: 无法提取标题")
        product_data['title'] = None
    
    # 品牌
    try:
        brand_element = driver.find_element(By.ID, "bylineInfo")
        brand_text = brand_element.text.strip()
        brand_text = brand_text.replace('Brand:', '').strip()
        brand_text = re.sub(r'Visit the (.+?) Store', r'\1', brand_text)
        product_data['brand'] = brand_text
    except:
        logger.warning(f"ASIN {asin}: 无法提取品牌")
        product_data['brand'] = None
    
    # 主图片URL
    try:
        main_image_element = driver.find_element(By.ID, "landingImage")
        product_data['main_image_url'] = main_image_element.get_attribute("src")
    except:
        logger.warning(f"ASIN {asin}: 无法提取主图片URL")
        product_data['main_image_url'] = None
    
    # 特性要点
    try:
        bullet_elements = driver.find_elements(By.XPATH, "//div[@id='feature-bullets']/ul/li/span")
        bullet_points = [bp.text.strip() for bp in bullet_elements if bp.text.strip()]
        product_data['bullet_points'] = bullet_points
    except:
        logger.warning(f"ASIN {asin}: 无法提取特性要点")
        product_data['bullet_points'] = []
    
    # 评分数量
    try:
        ratings_element = driver.find_element(By.ID, "acrCustomerReviewText")
        ratings_text = ratings_element.text.split()[0].replace(',', '')
        product_data['ratings_count'] = int(ratings_text)
    except:
        logger.warning(f"ASIN {asin}: 无法提取评分数量")
        product_data['ratings_count'] = None
    
    # 星级评分
    try:
        rating_element = driver.find_element(By.XPATH, "//*[contains(@data-hook, 'rating-out-of-text')]")
        rating_text = rating_element.text.replace(",", ".")
        star_match = re.search(r'\d+(\.\d+)?', rating_text)
        if star_match:
            product_data['star_rating'] = float(star_match.group())
    except:
        logger.warning(f"ASIN {asin}: 无法提取星级评分")
        product_data['star_rating'] = None
    
    return product_data


def extract_variant_info(driver: webdriver.Chrome, asin: str) -> Dict[str, Any]:
    """
    提取商品变体信息
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        
    Returns:
        dict: 变体信息
    """
    variant_info = {
        'has_variants': False,
        'variant_types': [],
        'variants': []
    }
    
    try:
        # 查找变体选择器
        variant_selectors = driver.find_elements(By.CSS_SELECTOR, '[id*="variation_"] .a-dropdown-prompt')
        
        if variant_selectors:
            variant_info['has_variants'] = True
            
            for selector in variant_selectors:
                try:
                    # 获取变体类型（如颜色、尺寸等）
                    variant_container = selector.find_element(By.XPATH, "../..")
                    variant_label = variant_container.find_element(By.CSS_SELECTOR, '.a-form-label')
                    variant_type = variant_label.text.strip().replace(':', '')
                    
                    if variant_type not in variant_info['variant_types']:
                        variant_info['variant_types'].append(variant_type)
                        
                except Exception as e:
                    logger.debug(f"提取变体类型时出错: {e}")
                    
        # 获取颜色/样式变体（如果有）
        try:
            color_elements = driver.find_elements(By.CSS_SELECTOR, '#variation_color_name img')
            if color_elements:
                colors = []
                for color_elem in color_elements:
                    alt_text = color_elem.get_attribute('alt')
                    if alt_text:
                        colors.append(alt_text)
                if colors:
                    variant_info['colors'] = colors
                    if 'Color' not in variant_info['variant_types']:
                        variant_info['variant_types'].append('Color')
        except:
            pass
            
    except Exception as e:
        logger.warning(f"ASIN {asin}: 提取变体信息时出错: {e}")
        
    return variant_info


def extract_seller_info(driver: webdriver.Chrome, asin: str) -> Dict[str, Any]:
    """
    提取卖家信息
    
    Args:
        driver: WebDriver实例
        asin: ASIN码
        
    Returns:
        dict: 卖家信息
    """
    seller_info = {}
    
    try:
        # 卖家名称
        seller_element = driver.find_element(By.ID, "sellerProfileTriggerId")
        seller_info['name'] = seller_element.text.strip()
    except:
        # 尝试其他选择器
        try:
            seller_element = driver.find_element(By.XPATH, "//a[contains(@href, '/sp?')]")
            seller_info['name'] = seller_element.text.strip()
        except:
            seller_info['name'] = None
    
    # 发货信息
    try:
        shipping_element = driver.find_element(By.ID, "merchant-info")
        shipping_text = shipping_element.text.strip()
        seller_info['shipping_info'] = shipping_text
    except:
        seller_info['shipping_info'] = None
    
    # 是否由Amazon发货
    try:
        fulfillment_text = driver.page_source
        if "Fulfilled by Amazon" in fulfillment_text or "Ships from Amazon" in fulfillment_text:
            seller_info['fulfilled_by_amazon'] = True
        else:
            seller_info['fulfilled_by_amazon'] = False
    except:
        seller_info['fulfilled_by_amazon'] = None
    
    return seller_info


def scrape_listing(
    asin: str,
    country: str = "US",
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    爬取单个ASIN的商品详情数据
    
    Args:
        asin: Amazon商品ASIN码
        country: 国家代码
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        dict: 商品详情数据
        
    Raises:
        ScraperError: 爬取过程中的错误
        ParseError: 数据解析错误
        BrowserError: 浏览器错误
    """
    if not asin:
        raise ValueError("ASIN不能为空")
    
    # 验证国家代码
    country = validate_country(country)
    
    # 创建浏览器驱动
    try:
        driver = create_driver(
            country=country,
            account_id=account_id,
            proxy_config=proxy_config,
            headless=headless
        )
    except Exception as e:
        raise BrowserError(f"创建浏览器驱动失败: {e}", error_code="DRIVER_CREATION_FAILED")
    
    product_data = {
        'asin': asin,
        'country': country,
        'scraped_at': datetime.now().isoformat()
    }
    
    try:
        # 构建商品页面URL
        domain = get_country_domain(country)
        url = f"https://{domain}/dp/{asin}"
        
        logger.info(f"开始爬取ASIN {asin}，URL: {url}")
        
        # 导航到商品页面
        driver.get(url)
        humanized_sleep(base=3)
        
        # 检查登录/验证码问题
        try:
            has_issue, issue_type, issue_message = check_login_captcha_issues(driver, country, asin)
            if has_issue:
                logger.warning(f"检测到问题: {issue_message}")
                raise ScraperError(f"页面存在问题: {issue_message}", error_code=issue_type)
        except Exception as e:
            logger.warning(f"检查页面问题时出错: {e}")
        
        # 保存HTML备份
        try:
            page_source = driver.page_source
            save_asin_html_backup(page_source, asin, country)
        except Exception as e:
            logger.debug(f"保存HTML备份失败: {e}")
        
        # 提取基本商品信息
        basic_info = extract_basic_product_info(driver, asin)
        product_data.update(basic_info)
        
        # 提取价格和折扣信息
        price_info = extract_price_and_discount_info(driver, asin)
        product_data.update(price_info)
        
        # 提取变体信息
        variant_info = extract_variant_info(driver, asin)
        product_data['variants'] = variant_info
        
        # 提取卖家信息
        seller_info = extract_seller_info(driver, asin)
        product_data['seller_info'] = seller_info
        
        # 提取其他图片URL
        try:
            image_elements = driver.find_elements(By.CSS_SELECTOR, "#altImages img")
            image_urls = []
            for img in image_elements:
                src = img.get_attribute('src')
                if src and 'data:image' not in src:  # 过滤掉占位符图片
                    image_urls.append(src)
            product_data['image_urls'] = image_urls
        except:
            product_data['image_urls'] = []
        
        # 产品描述
        try:
            # 尝试多个描述选择器
            description_selectors = [
                "#feature-bullets ul",
                "#productDescription p",
                ".a-spacing-small .a-spacing-mini"
            ]
            
            description = None
            for selector in description_selectors:
                try:
                    desc_element = driver.find_element(By.CSS_SELECTOR, selector)
                    description = desc_element.text.strip()
                    if description:
                        break
                except:
                    continue
                    
            product_data['description'] = description
        except:
            product_data['description'] = None
        
        # 分类信息
        try:
            breadcrumb_elements = driver.find_elements(By.CSS_SELECTOR, "#wayfinding-breadcrumbs_feature_div a")
            categories = [elem.text.strip() for elem in breadcrumb_elements if elem.text.strip()]
            product_data['categories'] = categories
        except:
            product_data['categories'] = []
        
        logger.info(f"成功爬取ASIN {asin}的商品详情")
        
        return product_data
        
    except ScraperError:
        # 重新抛出ScraperError
        raise
    except Exception as e:
        error_msg = f"爬取ASIN {asin}时发生错误: {str(e)}"
        logger.error(error_msg, exc_info=True)
        raise ScraperError(error_msg, error_code="SCRAPING_ERROR", details={'asin': asin, 'country': country})
        
    finally:
        # 清理浏览器驱动
        try:
            cleanup_driver(driver)
        except Exception as e:
            logger.warning(f"清理浏览器驱动时出错: {e}") 