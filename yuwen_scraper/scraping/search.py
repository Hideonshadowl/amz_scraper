"""
yuwen_scraper.scraping.search - 关键词搜索排名爬取模块

从service/amazon_search_service.py重构而来，专注于Amazon关键词搜索排名数据抓取。
"""

import os
import sys
import re
import time
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List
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
from utils.html_backup_utils import save_search_html_backup

# 导入包内模块
from ..browser import create_driver, cleanup_driver
from ..config import get_country_domain, validate_country
from ..exceptions import ScraperError, ParseError, BrowserError

logger = logging.getLogger(__name__)


def extract_product_details(product_element, page_number: int, position: int, country: str) -> Dict[str, Any]:
    """
    从搜索结果产品元素中提取详细信息
    
    Args:
        product_element: BeautifulSoup产品元素
        page_number: 页码（从1开始）
        position: 在页面中的位置（从1开始）
        country: 国家代码
        
    Returns:
        dict: 产品详细信息
    """
    product_data = {}
    
    try:
        # 计算全局排名
        # Amazon搜索结果每页通常显示16个产品
        global_rank = (page_number - 1) * 16 + position
        product_data['rank'] = global_rank
        product_data['page'] = page_number
        product_data['position'] = position
        
        # 提取ASIN
        asin = None
        asin_element = product_element.find('div', {'data-asin': True})
        if asin_element:
            asin = asin_element.get('data-asin')
        
        if not asin:
            # 从链接中提取ASIN
            links = product_element.find_all('a', href=True)
            for link in links:
                href = link.get('href', '')
                asin_match = re.search(r'/dp/([A-Z0-9]{10})/', href)
                if asin_match:
                    asin = asin_match.group(1)
                    break
        
        product_data['asin'] = asin
        
        # 提取标题
        title = None
        title_selectors = [
            'h2 a span',
            'h2 span',
            '.s-size-mini .s-color-base',
            'a[title]'
        ]
        
        for selector in title_selectors:
            title_element = product_element.select_one(selector)
            if title_element:
                title = title_element.get_text(strip=True)
                if title:
                    break
        
        # 从title属性获取（备用）
        if not title:
            title_links = product_element.find_all('a', title=True)
            for link in title_links:
                title_attr = link.get('title', '').strip()
                if title_attr and len(title_attr) > 10:
                    title = title_attr
                    break
        
        product_data['title'] = title
        
        # 提取价格信息
        # 当前价格
        current_price = None
        price_selectors = [
            '.a-price .a-offscreen',
            '.a-price-whole',
            '.sx-price .sx-price-whole'
        ]
        
        for selector in price_selectors:
            price_element = product_element.select_one(selector)
            if price_element:
                price_text = price_element.get_text(strip=True)
                price_match = re.search(r'[\$£€¥]?([\d,]+\.?\d*)', price_text)
                if price_match:
                    try:
                        current_price = float(price_match.group(1).replace(',', ''))
                        break
                    except ValueError:
                        continue
        
        product_data['price'] = current_price
        
        # 原价（划线价格）
        list_price = None
        list_price_element = product_element.find('span', class_='a-text-price', attrs={'data-a-strike': 'true'})
        if list_price_element:
            list_price_span = list_price_element.find('span', class_='a-offscreen')
            if list_price_span:
                list_price_text = list_price_span.text
                list_price_match = re.search(r'[\$£€¥]?([\d,]+\.?\d*)', list_price_text)
                if list_price_match:
                    try:
                        list_price = float(list_price_match.group(1).replace(',', ''))
                    except ValueError:
                        pass
        
        product_data['list_price'] = list_price
        
        # 计算折扣
        if current_price and list_price and list_price > current_price:
            discount = round(1 - (current_price / list_price), 4)
            product_data['discount'] = discount
        else:
            product_data['discount'] = None
        
        # 提取评分
        rating = None
        review_count = None
        
        # 查找评分元素
        rating_elements = product_element.find_all(attrs={'aria-label': True})
        for element in rating_elements:
            aria_label = element.get('aria-label', '').lower()
            if 'out of 5 stars' in aria_label:
                rating_match = re.search(r'(\d+(?:\.\d+)?)', aria_label)
                if rating_match:
                    try:
                        rating = float(rating_match.group(1))
                        break
                    except ValueError:
                        continue
        
        product_data['rating'] = rating
        
        # 查找评论数量
        review_elements = product_element.find_all('a', href=True)
        for element in review_elements:
            text = element.get_text(strip=True)
            # 查找类似 "1,234" 的评论数量
            if re.match(r'^[\d,]+$', text):
                try:
                    review_count = int(text.replace(',', ''))
                    break
                except ValueError:
                    continue
        
        product_data['review_count'] = review_count
        
        # 提取图片URL
        image_url = None
        img_elements = product_element.find_all('img', src=True)
        for img in img_elements:
            src = img.get('src', '')
            if 'images-amazon.com' in src and 'amazon-logo' not in src:
                image_url = src
                break
        
        product_data['image_url'] = image_url
        
        # 检查是否为sponsored
        sponsored = False
        sponsored_element = product_element.find('span', class_='puis-label-popover-default')
        if sponsored_element and 'sponsored' in sponsored_element.get_text(strip=True).lower():
            sponsored = True
        
        product_data['sponsored'] = sponsored
        
        # 提取优惠券信息
        coupon_details = None
        coupon_elements = product_element.find_all('span', class_='s-coupon-unclipped')
        for coupon_elem in coupon_elements:
            coupon_text = coupon_elem.get_text(strip=True)
            if coupon_text:
                coupon_details = coupon_text
                break
        
        product_data['coupon'] = coupon_details
        
        # 配送信息
        delivery_info = None
        delivery_elements = product_element.find_all(text=re.compile(r'FREE.*delivery|Get it.*', re.IGNORECASE))
        if delivery_elements:
            delivery_info = delivery_elements[0].strip()
        
        product_data['delivery'] = delivery_info
        
    except Exception as e:
        logger.warning(f"提取搜索产品信息时出错: {e}")
        
    return product_data


def click_next_page_button(driver: webdriver.Chrome, page: int) -> tuple[bool, int]:
    """
    点击搜索结果下一页按钮
    
    Args:
        driver: WebDriver实例
        page: 当前页码
        
    Returns:
        tuple: (成功标志, 新页码)
    """
    try:
        # 搜索下一页按钮的多种选择器
        next_selectors = [
            'a.s-pagination-item.s-pagination-next',
            'li.a-last a',
            '//a[contains(text(), "Next")]',
            '//span[contains(text(),"Next")]/parent::a'
        ]
        
        next_button = None
        for selector in next_selectors:
            try:
                if selector.startswith('//'):
                    next_button = driver.find_element(By.XPATH, selector)
                else:
                    next_button = driver.find_element(By.CSS_SELECTOR, selector)
                    
                if next_button and next_button.is_displayed() and next_button.is_enabled():
                    break
                next_button = None
            except NoSuchElementException:
                continue
        
        if next_button:
            # 滚动到按钮位置
            driver.execute_script("arguments[0].scrollIntoView(true);", next_button)
            humanized_sleep(base=0.5)
            
            # 点击按钮
            driver.execute_script("arguments[0].click();", next_button)
            logger.debug(f"成功点击下一页按钮，从第{page}页到第{page+1}页")
            
            # 等待页面加载
            humanized_sleep(base=5)
            return True, page + 1
        else:
            logger.debug(f"第{page}页：未找到可用的下一页按钮")
            return False, page
            
    except Exception as e:
        logger.warning(f"点击下一页按钮时出错: {e}")
        return False, page


def extract_search_metadata(driver: webdriver.Chrome, keyword: str) -> Dict[str, Any]:
    """
    提取搜索元数据信息
    
    Args:
        driver: WebDriver实例
        keyword: 搜索关键词
        
    Returns:
        dict: 搜索元数据
    """
    metadata = {
        'keyword': keyword,
        'total_results': 0,
        'search_suggestions': []
    }
    
    try:
        # 提取总结果数
        try:
            result_stats = driver.find_elements(By.XPATH, "//span[contains(text(), 'results for')]")
            for element in result_stats:
                text = element.text
                # 提取数字，如 "1-16 of over 3,000 results for"
                results_match = re.search(r'of (?:over )?[\d,]+', text)
                if results_match:
                    number_str = results_match.group().replace('of over', '').replace('of', '').strip()
                    try:
                        metadata['total_results'] = int(number_str.replace(',', ''))
                        break
                    except ValueError:
                        continue
        except:
            pass
        
        # 提取搜索建议
        try:
            suggestion_elements = driver.find_elements(By.CSS_SELECTOR, '[data-component-type="s-search-result"] h2 a')
            suggestions = []
            for elem in suggestion_elements[:5]:  # 只取前5个
                text = elem.get_attribute('title') or elem.text
                if text and text not in suggestions:
                    suggestions.append(text.strip())
            metadata['search_suggestions'] = suggestions
        except:
            pass
            
    except Exception as e:
        logger.warning(f"提取搜索元数据时出错: {e}")
        
    return metadata


def scrape_search_ranking(
    keyword: str,
    country: str = "US",
    max_pages: int = 5,
    account_id: Optional[str] = None,
    proxy_config: Optional[Dict] = None,
    headless: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    爬取关键词搜索排名数据
    
    Args:
        keyword: 搜索关键词
        country: 国家代码
        max_pages: 最大爬取页数
        account_id: 可选的账号ID
        proxy_config: 可选的代理配置
        headless: 是否无头模式
        **kwargs: 其他可选参数
        
    Returns:
        dict: 搜索排名数据
        
    Raises:
        ScraperError: 爬取过程中的错误
        ParseError: 数据解析错误
        BrowserError: 浏览器错误
    """
    if not keyword:
        raise ValueError("keyword不能为空")
    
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
    
    search_data = {
        'keyword': keyword,
        'country': country,
        'scraped_at': datetime.now().isoformat(),
        'results': [],
        'pagination': {
            'max_pages': max_pages,
            'pages_scraped': 0,
            'total_results_found': 0
        }
    }
    
    try:
        # 构建搜索URL
        domain = get_country_domain(country)
        search_url = f"https://{domain}/s?k={keyword.replace(' ', '+')}"
        
        logger.info(f"开始爬取关键词 '{keyword}' 的搜索排名，URL: {search_url}")
        
        # 导航到搜索页面
        driver.get(search_url)
        humanized_sleep(base=3)
        
        # 提取搜索元数据
        metadata = extract_search_metadata(driver, keyword)
        search_data.update(metadata)
        
        # 开始爬取搜索结果
        page = 1
        products_collected = []
        
        while page <= max_pages:
            try:
                logger.info(f"爬取第{page}页搜索结果")
                
                # 等待搜索结果加载
                try:
                    WebDriverWait(driver, 20).until(
                        EC.presence_of_element_located((By.CSS_SELECTOR, 'div[data-component-type="s-search-result"]'))
                    )
                except TimeoutException:
                    logger.warning(f"第{page}页：等待搜索结果加载超时")
                    break
                
                # 获取页面HTML并解析
                page_source = driver.page_source
                
                # 保存HTML备份
                try:
                    save_search_html_backup(page_source, keyword, country, page)
                except Exception as e:
                    logger.debug(f"保存HTML备份失败: {e}")
                
                soup = BeautifulSoup(page_source, 'html.parser')
                
                # 查找产品元素
                product_elements = soup.find_all('div', {'data-component-type': 's-search-result'})
                
                if not product_elements:
                    logger.warning(f"第{page}页：未找到搜索结果产品")
                    break
                
                logger.info(f"第{page}页找到{len(product_elements)}个产品")
                
                # 提取产品信息
                page_products = []
                for idx, product_element in enumerate(product_elements, 1):
                    try:
                        product_info = extract_product_details(product_element, page, idx, country)
                        if product_info.get('asin'):  # 只保留有ASIN的产品
                            page_products.append(product_info)
                    except Exception as e:
                        logger.warning(f"提取第{idx}个产品信息时出错: {e}")
                        continue
                
                products_collected.extend(page_products)
                logger.info(f"第{page}页成功爬取{len(page_products)}个产品")
                
                # 更新分页信息
                search_data['pagination']['pages_scraped'] = page
                search_data['pagination']['total_results_found'] = len(products_collected)
                
                # 如果已达到最大页数，停止
                if page >= max_pages:
                    logger.info(f"已达到最大页数限制: {max_pages}")
                    break
                
                # 尝试点击下一页
                success, next_page = click_next_page_button(driver, page)
                if not success:
                    logger.info(f"第{page}页：无法找到下一页按钮，停止爬取")
                    break
                
                page = next_page
                
            except Exception as e:
                logger.error(f"爬取第{page}页时出错: {e}")
                break
        
        # 整理最终数据
        search_data['results'] = products_collected
        search_data['pagination']['total_results_scraped'] = len(products_collected)
        
        # 添加统计信息
        sponsored_count = sum(1 for p in products_collected if p.get('sponsored'))
        products_with_price = sum(1 for p in products_collected if p.get('price'))
        products_with_rating = sum(1 for p in products_collected if p.get('rating'))
        
        search_data['statistics'] = {
            'total_products': len(products_collected),
            'sponsored_products': sponsored_count,
            'products_with_price': products_with_price,
            'products_with_rating': products_with_rating,
            'pages_scraped': page - 1
        }
        
        logger.info(f"完成关键词 '{keyword}' 搜索爬取，共爬取{len(products_collected)}个产品，{page-1}页")
        
        return search_data
        
    except ScraperError:
        # 重新抛出ScraperError
        raise
    except Exception as e:
        error_msg = f"爬取关键词 '{keyword}' 搜索排名时发生错误: {str(e)}"
        logger.error(error_msg, exc_info=True)
        raise ScraperError(error_msg, error_code="SCRAPING_ERROR", details={'keyword': keyword, 'country': country})
        
    finally:
        # 清理浏览器驱动
        try:
            cleanup_driver(driver)
        except Exception as e:
            logger.warning(f"清理浏览器驱动时出错: {e}") 